#!/usr/bin/env python3
"""Thin restart-safe dispatcher for speedy's task plan."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import yaml

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "tasks" / "plan.yaml"
MODELS = ROOT / "tasks" / "models.yaml"
GPU_LOCK = "/srv/llm-cache/speedy/gpu.lock"


def load_plan():
    return yaml.safe_load(PLAN.read_text(encoding="utf-8") or "{}")


def save_plan(plan):
    PLAN.write_text(yaml.safe_dump(plan, sort_keys=False, allow_unicode=True), encoding="utf-8")


def set_status(ticket_id: str, status: str):
    plan = load_plan()
    for ticket in plan["tasks"]:
        if ticket["id"] == ticket_id:
            ticket["status"] = status
            save_plan(plan)
            return
    raise KeyError(ticket_id)


def ready_tasks(plan):
    tickets = {t["id"]: t for t in plan["tasks"]}
    ready = []
    for ticket in plan["tasks"]:
        if ticket.get("status", "todo") != "todo":
            continue
        if all(tickets.get(dep, {}).get("status") == "done" for dep in ticket.get("depends", [])):
            ready.append(ticket)
    return ready


def model_for(role: str, data: dict):
    role = role if role in data["roles"] else "executor"
    entry = data["roles"][role]
    if isinstance(entry, str):
        return entry
    model = entry["model"]
    if role == "executor" and entry.get("variant"):
        return f"{model}#{entry['variant']}"
    return model


def next_log(ticket_id: str):
    logdir = ROOT / "tasks" / "logs"
    logdir.mkdir(parents=True, exist_ok=True)
    n = 1
    nums = []
    pat = re.compile(rf"{re.escape(ticket_id)}-(\d+)\.jsonl$")
    for path in logdir.glob("*.jsonl"):
        m = pat.match(path.name)
        if m:
            nums.append(int(m.group(1)))
    n = max(nums, default=0) + 1
    return logdir / f"{ticket_id}-{n}.jsonl"


def ticket_model(ticket: dict, data: dict):
    raw = ticket.get("model")
    if isinstance(raw, str) and raw:
        model = raw.split("(", 1)[0].strip()
        if "reasoning:" in raw and "max" in raw:
            return f"{model}#max"
        return model
    return model_for("executor", data)


def build_command(ticket: dict, model: str, dry_run: bool = False):
    task_num = int(ticket["id"][1:])
    task_file = ROOT / "tasks" / f"task_{task_num:03d}.md"
    report = ROOT / "tasks" / "reports" / f"task_{task_num:03d}.md"
    prompt = (
        f"Execute {task_file} exactly. Working directory: {ROOT}. "
        f"Write the final report to {report}. Do not dispatch real tickets."
    )
    cmd = ["opencode", "run", "--model", model, "--format", "json", prompt]
    if ticket.get("gpu") == "yes":
        # flock encloses invocation; keep lock tied to the full run lifetime.
        cmd = ["flock", GPU_LOCK, *cmd]
    return cmd


def render():
    subprocess.run([sys.executable, str(ROOT / "tools" / "gen_tasks.py")], cwd=ROOT, check=True)


def report_status(ticket_id: str):
    num = int(ticket_id[1:])
    report = ROOT / "tasks" / "reports" / f"task_{num:03d}.md"
    if not report.exists():
        return "blocked"
    text = report.read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^TASK:\s*\S+\s+STATUS:\s*(DONE|BLOCKED|PARTIAL|HOLD-REWORK)", text, re.M)
    return m.group(1).lower() if m else "blocked"


def run_ticket(ticket: dict, dry_run: bool = False, model_override: str | None = None):
    data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
    model = model_override or ticket_model(ticket, data)
    cmd = build_command(ticket, model, dry_run)
    if dry_run:
        print(" ".join(shlex.quote(x) for x in cmd))
        return 0
    set_status(ticket["id"], "work")
    render()
    log = next_log(ticket["id"])
    proc = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log.write_text(proc.stdout.decode("utf-8", errors="replace"), encoding="utf-8")
    status = report_status(ticket["id"])
    set_status(ticket["id"], "done" if status == "done" else "blocked")
    render()
    return proc.returncode


def escalation_model(ticket: dict, escalation_index: int):
    data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
    chain = data["escalation"]
    role = chain[min(escalation_index, len(chain) - 1)]
    return model_for(role, data)


def run_reviewer(ticket: dict):
    data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
    reviewer = ticket.get("reviewer", "none")
    if reviewer == "none":
        return
    num = int(ticket["id"][1:])
    review_report = ROOT / "tasks" / "reports" / f"task_{num:03d}.review.md"
    model = model_for("cheap" if reviewer == "cheap" else reviewer, data)
    prompt = (
        f"Review {ticket['id']} in {ROOT}. Read its rendered ticket and implementation diff. "
        f"Write concise review findings to {review_report}."
    )
    cmd = ["opencode", "run", "--model", model, "--format", "json", prompt]
    subprocess.run(cmd, cwd=ROOT)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    sub.add_parser("next")
    run = sub.add_parser("run")
    run.add_argument("id")
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("--escalation-index", type=int, default=0)
    loop = sub.add_parser("loop")
    loop.add_argument("--max-parallel", type=int, default=2)
    args = parser.parse_args()

    plan = load_plan()
    if args.command == "status":
        for ticket in plan["tasks"]:
            print(f"{ticket['id']} {ticket.get('status', 'todo')}")
        return
    if args.command == "next":
        for ticket in ready_tasks(plan):
            print(ticket["id"])
        return
    if args.command == "run":
        matches = [t for t in plan["tasks"] if t["id"] == args.id]
        if not matches:
            parser.error(f"unknown ticket {args.id}")
        ticket = matches[0]
        data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
        model = (escalation_model(ticket, args.escalation_index)
                 if args.escalation_index > 0 else ticket_model(ticket, data))
        rc = run_ticket(ticket, args.dry_run, model)
        if not args.dry_run and rc == 0 and report_status(ticket["id"]) == "done":
            run_reviewer(ticket)
        return
    if args.command == "loop":
        if args.max_parallel < 1:
            parser.error("--max-parallel must be >= 1")
        ready = ready_tasks(plan)
        cpu = [t for t in ready if t.get("gpu") != "yes"][:args.max_parallel]
        gpu = [t for t in ready if t.get("gpu") == "yes"][:1]
        selected = cpu + gpu
        max_workers = min(len(selected), args.max_parallel)
        if not selected:
            print("no ready tickets")
        with ThreadPoolExecutor(max_workers=max_workers or 1) as pool:
            for _ in pool.map(lambda t: run_ticket(t), selected):
                pass


if __name__ == "__main__":
    main()
