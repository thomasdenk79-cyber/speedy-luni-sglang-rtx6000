#!/usr/bin/env python3
"""Thin restart-safe dispatcher for speedy's task plan."""
from __future__ import annotations

import argparse
import fcntl
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

import yaml

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "tasks" / "plan.yaml"
MODELS = ROOT / "tasks" / "models.yaml"
PLAN_LOCK = ROOT / "tasks" / ".plan.lock"
GPU_LOCK = "/srv/llm-cache/speedy/gpu.lock"


def load_plan():
    return yaml.safe_load(PLAN.read_text(encoding="utf-8") or "{}")


def update_ticket(ticket_id: str, modify):
    """Exclusive flock, reload, modify target, and atomically rename plan.yaml."""
    PLAN_LOCK.parent.mkdir(parents=True, exist_ok=True)
    with PLAN_LOCK.open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        plan = yaml.safe_load(PLAN.read_text(encoding="utf-8") or "{}")
        ticket = next((t for t in plan["tasks"] if t["id"] == ticket_id), None)
        if ticket is None:
            raise KeyError(ticket_id)
        modify(ticket, plan)
        tmp = PLAN.with_suffix(".yaml.tmp")
        tmp.write_text(yaml.safe_dump(plan, sort_keys=False, allow_unicode=True), encoding="utf-8")
        os.replace(tmp, PLAN)
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def set_status(ticket_id: str, status: str):
    update_ticket(ticket_id, lambda ticket, _plan: ticket.update(status=status))


def claim_ticket(ticket_id: str):
    """Atomically claim only if the ticket is still todo."""
    claimed = False
    def modify(ticket, _plan):
        nonlocal claimed
        if ticket.get("status", "todo") == "todo":
            ticket["status"] = "work"
            claimed = True
    update_ticket(ticket_id, modify)
    return claimed


def is_gpu_ticket(ticket: dict):
    return ticket.get("gpu") is True or ticket.get("gpu") == "yes"


def startable_tickets(plan, cpu_running: int, gpu_running: int, max_parallel: int):
    selected = []
    cpu = cpu_running
    gpu = gpu_running
    for ticket in ready_tasks(plan):
        is_gpu = is_gpu_ticket(ticket)
        if is_gpu:
            if gpu >= 1:
                continue
            gpu += 1
        else:
            if cpu >= max_parallel:
                continue
            cpu += 1
        selected.append(ticket)
    return selected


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
    entry = data["roles"][role]
    if isinstance(entry, dict):
        if role == "cheap":
            return entry["variants"][0]
        model = entry["model"]
        if role == "executor" and entry.get("variant"):
            return f"{model}#{entry['variant']}"
        return model
    return entry


def escalation_model(ticket: dict, escalation_index: int):
    data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
    chain = data["escalation"]
    role = chain[min(escalation_index, len(chain) - 1)]
    return model_for(role, data)


def escalation_name(index: int):
    data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
    chain = data["escalation"]
    return chain[min(index, len(chain) - 1)]


def ticket_model(ticket: dict, data: dict):
    raw = ticket.get("model")
    if isinstance(raw, str) and raw:
        model = raw.split("(", 1)[0].strip()
        if "reasoning:" in raw and "max" in raw:
            return f"{model}#max"
        return model
    return model_for("executor", data)


def next_log(ticket_id: str):
    logdir = ROOT / "tasks" / "logs"
    logdir.mkdir(parents=True, exist_ok=True)
    nums = []
    pat = re.compile(rf"{re.escape(ticket_id)}-(\d+)\.jsonl$")
    for path in logdir.glob("*.jsonl"):
        m = pat.match(path.name)
        if m:
            nums.append(int(m.group(1)))
    n = max(nums, default=0) + 1
    return logdir / f"{ticket_id}-{n}.jsonl"


def build_command(ticket: dict, model: str, dry_run: bool = False):
    task_num = int(ticket["id"][1:])
    task_file = ROOT / "tasks" / f"task_{task_num:03d}.md"
    report = ROOT / "tasks" / "reports" / f"task_{task_num:03d}.md"
    prompt = (f"Execute {task_file} exactly. Working directory: {ROOT}. "
              f"Write the final report to {report}. Do not dispatch real tickets.")
    cmd = ["opencode", "run", "--model", model, "--format", "json", prompt]
    if is_gpu_ticket(ticket):
        cmd = ["flock", "-o", GPU_LOCK, *cmd]  # -o: children (servers) must not inherit the lock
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


def run_reviewer(ticket: dict):
    data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
    reviewer = ticket.get("reviewer", "none")
    if reviewer == "none":
        return
    num = int(ticket["id"][1:])
    review_report = ROOT / "tasks" / "reports" / f"task_{num:03d}.review.md"
    model = model_for("cheap" if reviewer == "cheap" else reviewer, data)
    prompt = (f"Review {ticket['id']} in {ROOT}. Read its rendered ticket and implementation diff. "
              f"Write concise review findings to {review_report}.")
    subprocess.run(["opencode", "run", "--model", model, "--format", "json", prompt], cwd=ROOT)


def execute_attempt(ticket: dict, model: str):
    cmd = build_command(ticket, model)
    log = next_log(ticket["id"])
    proc = subprocess.run(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    log.write_text(proc.stdout.decode("utf-8", errors="replace"), encoding="utf-8")
    return proc.returncode, report_status(ticket["id"])


def handle_result(ticket: dict, model: str):
    rc, status = execute_attempt(ticket, model)
    if status == "done":
        set_status(ticket["id"], "done")
        run_reviewer(ticket)
        render()
        return "done"
    if status == "partial":
        rc, status = execute_attempt(ticket, model)
        if status == "done":
            set_status(ticket["id"], "done")
            run_reviewer(ticket)
            render()
            return "done"
    # BLOCKED, HOLD-REWORK, or PARTIAL after retry: advance one escalation step.
    plan = load_plan()
    current = next((t for t in plan["tasks"] if t["id"] == ticket["id"]), {})
    index = int(current.get("_escalation_index", 0))
    chain = yaml.safe_load(MODELS.read_text(encoding="utf-8"))["escalation"]
    if index + 1 < len(chain):
        def advance(t, _plan):
            t["status"] = "todo"
            t["_escalation_index"] = index + 1
        update_ticket(ticket["id"], advance)
    else:
        set_status(ticket["id"], "blocked")
    render()
    return "blocked"


def run_claimed_ticket(ticket: dict, model_override: str | None = None):
    render()
    data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
    plan = load_plan()
    current = next((t for t in plan["tasks"] if t["id"] == ticket["id"]), ticket)
    index = int(current.get("_escalation_index", 0))
    model = model_override or (ticket_model(current, data) if index == 0 else escalation_model(current, index))
    return handle_result(current, model)


def run_ticket(ticket: dict, model_override: str | None = None):
    if not claim_ticket(ticket["id"]):
        return "claimed"
    return run_claimed_ticket(ticket, model_override)


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status")
    sub.add_parser("next")
    run = sub.add_parser("run")
    run.add_argument("id")
    run.add_argument("--dry-run", action="store_true")
    run.add_argument("--escalation-index", type=int, default=None)
    loop = sub.add_parser("loop")
    loop.add_argument("--max-parallel", type=int, default=2)
    loop.add_argument("--once", action="store_true")
    args = parser.parse_args()

    if args.command == "status":
        for ticket in load_plan()["tasks"]:
            print(f"{ticket['id']} {ticket.get('status', 'todo')}")
        return
    if args.command == "next":
        for ticket in ready_tasks(load_plan()):
            print(ticket["id"])
        return
    if args.command == "run":
        matches = [t for t in load_plan()["tasks"] if t["id"] == args.id]
        if not matches:
            parser.error(f"unknown ticket {args.id}")
        ticket = matches[0]
        data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
        if args.escalation_index is None:
            index = int(ticket.get("_escalation_index", 0))
            model = ticket_model(ticket, data) if index == 0 else escalation_model(ticket, index)
        else:
            model = escalation_model(ticket, args.escalation_index)
        if args.dry_run:
            print(" ".join(shlex.quote(x) for x in build_command(ticket, model)))
            return
        run_ticket(ticket, model)
        return
    if args.command == "loop":
        if args.max_parallel < 1:
            parser.error("--max-parallel must be >= 1")
        stopping = False
        def stop(_signum, _frame):
            nonlocal stopping
            stopping = True
        signal.signal(signal.SIGTERM, stop)
        signal.signal(signal.SIGINT, stop)
        running = set()
        cpu_slots = gpu_slots = 0
        with ThreadPoolExecutor(max_workers=max(args.max_parallel + 1, 1)) as pool:
            while not stopping:
                # Rebuild counts from live futures.
                done = {future for future in running if future.done()}
                running -= done
                cpu_slots = sum(1 for future in running if getattr(future, "_gpu", False) is False)
                gpu_slots = sum(1 for future in running if getattr(future, "_gpu", False) is True)
                plan = load_plan()
                ready = ready_tasks(plan)
                started = False
                for ticket in ready:
                    gpu = is_gpu_ticket(ticket)
                    if gpu:
                        if gpu_slots >= 1:
                            continue
                    elif cpu_slots >= args.max_parallel:
                        continue
                    if not claim_ticket(ticket["id"]):
                        continue
                    future = pool.submit(run_claimed_ticket, ticket)
                    future._gpu = gpu
                    running.add(future)
                    started = True
                    if gpu:
                        gpu_slots += 1
                    else:
                        cpu_slots += 1
                if args.once:
                    if not running:
                        break
                if running:
                    wait(running, timeout=1, return_when=FIRST_COMPLETED)
                elif not started:
                    if args.once:
                        break
                    time.sleep(60)


if __name__ == "__main__":
    main()
