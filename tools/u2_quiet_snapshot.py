#!/usr/bin/env python3
"""Capture and fail-closed pre-switch quiet evidence for U2 GPU windows."""
import argparse
import json
import os
import socket
import subprocess
from datetime import UTC, datetime
from pathlib import Path

LOCK = Path("/srv/llm-cache/speedy/gpu.lock")
PLANNED_ARMS = {"A1", "B1", "B2", "A2", "A3", "B3", "B4", "A4", "B-final"}


def command(*argv: str) -> str:
    completed = subprocess.run(argv, text=True, capture_output=True, check=True)
    return completed.stdout


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", required=True)
    parser.add_argument("--lock-holder-pid", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.arm not in PLANNED_ARMS:
        raise SystemExit(f"unplanned G2 arm: {args.arm}")

    proc = Path(f"/proc/{args.lock_holder_pid}")
    if not proc.is_dir():
        raise SystemExit("GPU lock-holder PID is not alive")
    lock_real = str(LOCK.resolve())
    lock_fds = []
    for fd in (proc / "fd").iterdir():
        try:
            target = os.readlink(fd)
        except OSError:
            continue
        if target == lock_real:
            lock_fds.append(fd.name)
    if not lock_fds:
        raise SystemExit(f"PID {args.lock_holder_pid} does not hold {LOCK}")
    lock_rows = []
    lock_fds_stats = {fd: os.stat(proc / "fd" / fd) for fd in lock_fds}
    for line in Path("/proc/locks").read_text().splitlines():
        fields = line.split()
        if len(fields) < 8 or fields[1] != "FLOCK" or fields[3] != "WRITE":
            continue
        device_inode = fields[5].split(":", 2)
        if len(device_inode) != 3:
            continue
        major, minor, inode = device_inode
        for fd, stat_result in lock_fds_stats.items():
            device = f"{os.major(stat_result.st_dev):x}:{os.minor(stat_result.st_dev):02x}"
            if f"{major}:{minor}" == device and int(inode) == stat_result.st_ino:
                lock_rows.append({"fd": fd, "line": line})
    if not lock_rows:
        raise SystemExit(f"PID {args.lock_holder_pid} has no kernel FLOCK on {LOCK}")

    containers = command("podman", "ps", "-a", "--format", "json")
    live = [row for row in json.loads(containers) if row.get("Names") == ["speedy-prod"]]
    if live and str(live[0].get("State", "")).lower() == "running":
        raise SystemExit("speedy-prod must be stopped before quiet snapshot")

    endpoint = None
    try:
        with socket.create_connection(("127.0.0.1", 30000), timeout=2) as sock:
            endpoint = {"reachable": True, "peer": sock.getpeername()}
    except OSError as exc:
        endpoint = {"reachable": False, "error": str(exc)}
    if endpoint["reachable"]:
        raise SystemExit("port 30000 is reachable before quiet switch")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "u2-quiet-v1",
        "arm": args.arm,
        "timestamp": datetime.now(UTC).isoformat(),
        "lock": {
            "path": str(LOCK),
            "holder_pid": args.lock_holder_pid,
            "holder_fds": lock_fds,
            "kernel_locks": lock_rows,
            "holder_cmdline": (proc / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace").strip(),
        },
        "port_30000": endpoint,
        "containers": json.loads(containers),
        "processes": command("ps", "-eo", "pid,ppid,stat,etime,pcpu,pmem,comm,args").splitlines(),
        "nvidia_smi": command("nvidia-smi", "--query-gpu=index,name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw", "--format=csv,noheader").splitlines(),
        "disk": command("df", "-h", "/srv/llm-cache/speedy"),
        "agent_traffic": "stopped by orchestrator; no speedy-prod and port 30000 closed before snapshot",
    }
    args.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
