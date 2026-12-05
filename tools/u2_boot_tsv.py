#!/usr/bin/env python3
"""Extract U2 boot phases from timestamped server logs and container state."""

from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

FRONT_RE = re.compile(
    r"\[sglang-front\]\s+pid=(?P<pid>\d+)\s+seconds=(?P<seconds>[0-9.]+)\s+"
    r"phase=(?P<phase>[A-Za-z0-9_-]+)(?:\s+child_pid=(?P<child>\d+))?"
)
ISO_RE = re.compile(r"^(?P<stamp>\d{4}-\d{2}-\d{2}T\S+)\s+")
ANCHORS = (
    ("weight-load", "Load weight begin."),
    ("kv-alloc", "max_total_num_tokens="),
    ("graph-capture", "Capture cuda graph begin"),
    ("http-ready", "The server is fired up and ready to roll!"),
    ("first-inference", "[u2-first-inference]"),
)
ALIASES = {
    "server_args_done": "server-args",
    "launcher_imports_done": "launcher-imports",
    "model_registry_done": "target-load",
}
FIELDS = (
    "phase",
    "elapsed_s",
    "wall_time",
    "pid",
    "child_pid",
    "source",
    "raw_seconds",
    "exit_code",
    "oom_killed",
)


def parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def load_inspect(path: Path | None) -> dict[str, Any]:
    if path is None:
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data[0] if isinstance(data, list) and data else data


def extract_rows(log_text: str, launch: datetime, inspect: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    first_anchor: dict[str, bool] = {}
    state = inspect.get("State", {}) if inspect else {}
    exit_code = state.get("ExitCode", "")
    oom = state.get("OOMKilled", False)

    for raw in log_text.splitlines():
        timestamp = None
        stamp_match = ISO_RE.match(raw)
        body = raw
        if stamp_match:
            try:
                timestamp = parse_time(stamp_match.group("stamp"))
                body = raw[stamp_match.end() :]
            except ValueError:
                pass

        match = FRONT_RE.search(body)
        if match:
            wall = timestamp or launch
            rows.append(
                {
                    "phase": ALIASES.get(match.group("phase"), match.group("phase")),
                    "elapsed_s": f"{max(0.0, (wall - launch).total_seconds()):.6f}",
                    "wall_time": wall.isoformat().replace("+00:00", "Z"),
                    "pid": match.group("pid"),
                    "child_pid": match.group("child") or "",
                    "source": "front_phase",
                    "raw_seconds": match.group("seconds"),
                    "exit_code": exit_code,
                    "oom_killed": str(bool(oom)).lower(),
                }
            )
            continue

        for phase, anchor in ANCHORS:
            if phase == "weight-load" and anchor in body:
                occurrence = sum(first_anchor.get(name, False) for name in ("target-load", "draft-load"))
                phase = "target-load" if occurrence == 0 else "draft-load"
                if occurrence >= 2:
                    break
            if anchor in body and not first_anchor.get(phase):
                first_anchor[phase] = True
                wall = timestamp or launch
                rows.append(
                    {
                        "phase": phase,
                        "elapsed_s": f"{max(0.0, (wall - launch).total_seconds()):.6f}",
                        "wall_time": wall.isoformat().replace("+00:00", "Z"),
                        "pid": "",
                        "child_pid": "",
                        "source": "log-anchor",
                        "raw_seconds": "",
                        "exit_code": exit_code,
                        "oom_killed": str(bool(oom)).lower(),
                    }
                )
                break

    if not any(row["phase"] == "launch" for row in rows):
        rows.insert(
            0,
            {
                "phase": "launch",
                "elapsed_s": "0.000000",
                "wall_time": launch.isoformat().replace("+00:00", "Z"),
                "pid": "",
                "child_pid": "",
                "source": "launcher",
                "raw_seconds": "",
                "exit_code": exit_code,
                "oom_killed": str(bool(oom)).lower(),
            },
        )
    return sorted(rows, key=lambda row: (float(row["elapsed_s"]), row["phase"]))


def write_tsv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--launch-time", required=True)
    parser.add_argument("--inspect-json", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    rows = extract_rows(
        args.log.read_text(encoding="utf-8"),
        parse_time(args.launch_time),
        load_inspect(args.inspect_json),
    )
    write_tsv(args.output, rows)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
