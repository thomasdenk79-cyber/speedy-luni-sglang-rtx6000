#!/usr/bin/env python3
"""Snapshot the relevant native modules loaded by a Podman process tree."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

_RELEVANT_PARTS = (
    "/opt/sglang/",
    "/srv/llm-cache/speedy/",
)
_RELEVANT_NAMES = ("sglang", "flashinfer", "sm120", "lowm", "cake", "triton")


def parse_mapped_files(text: str) -> list[str]:
    """Return unique absolute shared-object paths from /proc/<pid>/maps."""
    paths: set[str] = set()
    for line in text.splitlines():
        fields = line.split(None, 5)
        if len(fields) != 6 or not fields[5].startswith("/"):
            continue
        path = fields[5].rstrip()
        if path.endswith(" (deleted)"):
            path = path[: -len(" (deleted)")]
        name = path.lower()
        is_shared_object = ".so" in Path(name).name
        is_relevant = any(part in name for part in _RELEVANT_PARTS) or any(
            token in name for token in _RELEVANT_NAMES
        )
        if is_shared_object and is_relevant:
            paths.add(path)
    return sorted(paths)


def descendants(root_pid: int) -> list[int]:
    """Return live PIDs rooted at root_pid without relying on ps formatting."""
    found: list[int] = []
    pending = [root_pid]
    seen: set[int] = set()
    while pending:
        pid = pending.pop(0)
        if pid in seen:
            continue
        seen.add(pid)
        try:
            raw = Path(f"/proc/{pid}/task/{pid}/children").read_text().split()
        except (OSError, UnicodeError):
            continue
        children = [int(value) for value in raw]
        found.append(pid)
        pending.extend(children)
    return found


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def process_root_path(pid: int, mapped_path: str) -> Path:
    """Resolve a container-absolute mapping through the process root."""
    return Path(f"/proc/{pid}/root") / mapped_path.lstrip("/")


def snapshot(root_pid: int, configured_lowm_so: str = "") -> dict:
    modules: dict[str, dict] = {}
    processes: list[dict] = []
    errors: list[str] = []
    configured = configured_lowm_so.strip() or None

    for pid in descendants(root_pid):
        try:
            process = {
                "pid": pid,
                "comm": Path(f"/proc/{pid}/comm").read_text().strip(),
            }
            maps = Path(f"/proc/{pid}/maps").read_text(encoding="utf-8")
        except OSError as exc:
            errors.append(f"pid {pid}: {exc}")
            continue
        paths = parse_mapped_files(maps)
        process["module_count"] = len(paths)
        processes.append(process)
        for mapped_path in paths:
            if mapped_path in modules:
                continue
            resolved = process_root_path(pid, mapped_path)
            try:
                modules[mapped_path] = {
                    "path": mapped_path,
                    "sha256": sha256_file(resolved),
                    "size": resolved.stat().st_size,
                    "pid": pid,
                }
            except OSError as exc:
                errors.append(f"{mapped_path}: {exc}")

    loaded_paths = sorted(modules)
    configured_loaded = bool(configured and configured in loaded_paths)
    if configured and not configured_loaded:
        errors.append(f"configured LOWM module is not loaded: {configured}")
    return {
        "schema": "speedy.bench.loaded-modules.v1",
        "root_pid": root_pid,
        "configured_lowm_so": configured,
        "configured_lowm_so_loaded": configured_loaded,
        "processes": processes,
        "modules": [modules[path] for path in loaded_paths],
        "errors": errors,
    }


def main(argv: list[str]) -> int:
    if len(argv) != 4:
        print("usage: prov_modules.py ROOT_PID CONFIGURED_LOWM_SO OUTPUT", file=sys.stderr)
        return 2
    result = snapshot(int(argv[1]), argv[2])
    Path(argv[3]).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    if result["errors"]:
        for error in result["errors"]:
            print(f"loaded-module provenance gate: {error}", file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "root_pid": result["root_pid"],
                "processes": len(result["processes"]),
                "modules": len(result["modules"]),
                "configured_lowm_so_loaded": result["configured_lowm_so_loaded"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
