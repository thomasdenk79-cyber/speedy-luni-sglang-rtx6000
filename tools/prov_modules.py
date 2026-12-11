#!/usr/bin/env python3
"""Snapshot the relevant native modules loaded by a Podman process tree."""
from __future__ import annotations

import hashlib
import json
import os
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
    """Return live PIDs rooted at root_pid using the process table, not ps formatting."""
    if not Path(f"/proc/{root_pid}").exists():
        return []
    parents: dict[int, int] = {}
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = (entry / "stat").read_text(encoding="utf-8")
            suffix = stat.rsplit(")", 1)[1].strip().split()
            parents[int(entry.name)] = int(suffix[1])
        except (OSError, UnicodeError, IndexError, ValueError):
            continue

    children: dict[int, list[int]] = {}
    for pid, parent in parents.items():
        children.setdefault(parent, []).append(pid)
    found = [root_pid]
    pending = list(children.get(root_pid, ()))
    seen = {root_pid}
    while pending:
        pid = pending.pop(0)
        if pid in seen:
            continue
        seen.add(pid)
        found.append(pid)
        pending.extend(children.get(pid, ()))
    return found


def file_snapshot(path: Path) -> dict:
    """Hash and identify one open file, rejecting replacement during the read."""
    digest = hashlib.sha256()
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        for chunk in iter(lambda: source.read(1 << 20), b""):
            digest.update(chunk)
        after = os.fstat(source.fileno())
        path_stat = path.lstat()
        identity_before = (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
        identity_after = (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns)
        identity_path = (path_stat.st_dev, path_stat.st_ino, path_stat.st_size, path_stat.st_mtime_ns)
        if identity_before != identity_after or identity_after != identity_path:
            raise OSError(f"file changed while hashing: {path}")
    return {
        "sha256": digest.hexdigest(),
        "size": before.st_size,
        "device": before.st_dev,
        "inode": before.st_ino,
    }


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
                file_state = file_snapshot(resolved)
                modules[mapped_path] = {
                    "path": mapped_path,
                    **file_state,
                    "pid": pid,
                }
            except OSError as exc:
                errors.append(f"{mapped_path}: {exc}")

    loaded_paths = sorted(modules)
    configured_loaded = False
    configured_identity = None
    if configured:
        configured_path = process_root_path(root_pid, configured)
        try:
            configured_stat = configured_path.stat()
            configured_identity = (configured_stat.st_dev, configured_stat.st_ino)
            configured_loaded = any(
                (item.get("device"), item.get("inode")) == configured_identity
                for item in modules.values()
            )
        except OSError as exc:
            errors.append(f"configured LOWM module cannot be resolved: {configured}: {exc}")
    if configured and not configured_loaded and configured_identity is not None:
        errors.append(f"configured LOWM module is not loaded: {configured}")
    if not processes:
        errors.append(f"no live process tree found for root PID {root_pid}")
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
