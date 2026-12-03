#!/usr/bin/env python3
"""Thin restart-safe dispatcher for speedy's task plan."""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from datetime import UTC, datetime, timedelta
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "tasks" / "plan.yaml"
MODELS = ROOT / "tasks" / "models.yaml"
PLAN_LOCK = ROOT / "tasks" / ".plan.lock"
GPU_LOCK = "/srv/llm-cache/speedy/gpu.lock"

INFRA_BACKOFF_SECONDS = (60, 120, 300, 600, 1200)
INFRA_WINDOW_SECONDS = 2 * 60 * 60
_ATTEMPT_DETAILS = {}

INFRA_PATTERN = re.compile(
    r"(?:"
    r"HTTP(?:/\d(?:\.\d)? )?(?:status(?: code)?[:= ]*)?(?:429|5\d{2})"
    r"|\b(?:429|5\d{2}|5xx)\b"
    r"|\bENOTFOUND\b"
    r"|\beNotFound\b"
    r"|\bECONNRESET\b"
    r"|\bETIMEDOUT\b"
    r"|fetch failed"
    r"|connection reset"
    r"|gateway timeout"
    r"|bad gateway"
    r"|service unavailable"
    r"|too many requests"
    r"|network(?: is)? (?:unreachable|error)"
    r"|socket hang up"
    r"|timeout(?:s)?"
    r"|time[- ]out"
    r"|timed out"
    r")",
    re.IGNORECASE,
)


def utc_now():
    return datetime.now(UTC)


def utc_timestamp(value: datetime | None = None):
    value = value or utc_now()
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_utc(value):
    if isinstance(value, datetime):
        result = value
    elif isinstance(value, str) and value:
        try:
            result = datetime.fromisoformat(value)
        except ValueError:
            return None
    else:
        return None
    if result.tzinfo is None:
        result = result.replace(tzinfo=UTC)
    return result.astimezone(UTC)


def log_event(
    event: str, ticket_id: str | None = None, now: datetime | None = None, **details
):
    """Append an observable, secret-free dispatcher event."""
    record = {"ts": utc_timestamp(now), "event": event}
    if ticket_id:
        record["ticket"] = ticket_id
    record.update(details)
    log = ROOT / "tasks" / "logs" / "dispatcher.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, sort_keys=True) + "\n")


def report_snapshot(ticket_id: str):
    num = int(ticket_id[1:])
    report = ROOT / "tasks" / "reports" / f"task_{num:03d}.md"
    if not report.exists():
        return {"exists": False, "mtime_ns": 0, "sha256": ""}
    data = report.read_bytes()
    stat = report.stat()
    return {
        "exists": True,
        "mtime_ns": stat.st_mtime_ns,
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def report_status(ticket_id: str):
    num = int(ticket_id[1:])
    report = ROOT / "tasks" / "reports" / f"task_{num:03d}.md"
    if not report.exists():
        return "none"
    text = report.read_text(encoding="utf-8", errors="replace")
    match = re.search(
        r"^TASK:\s*(\S+)\s+STATUS:\s*(DONE|BLOCKED|PARTIAL|HOLD-REWORK)",
        text,
        re.MULTILINE,
    )
    if not match or match.group(1).upper() != ticket_id.upper():
        return "none"
    return match.group(2).lower()


def review_snapshot(ticket_id: str):
    num = int(ticket_id[1:])
    report = ROOT / "tasks" / "reports" / f"task_{num:03d}.review.md"
    if not report.exists():
        return {"exists": False, "mtime_ns": 0, "sha256": ""}
    data = report.read_bytes()
    return {
        "exists": True,
        "mtime_ns": report.stat().st_mtime_ns,
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def review_status(ticket_id: str):
    num = int(ticket_id[1:])
    report = ROOT / "tasks" / "reports" / f"task_{num:03d}.review.md"
    if not report.exists():
        return "none"
    text = report.read_text(encoding="utf-8", errors="replace")
    match = re.search(
        r"^TASK:\s*\S+\s+REVIEW:\s*(PASS|FAIL|HOLD-REWORK)", text, re.MULTILINE
    )
    return match.group(1).lower() if match else "none"


def next_review_log(ticket_id: str):
    logdir = ROOT / "tasks" / "logs"
    logdir.mkdir(parents=True, exist_ok=True)
    nums = []
    pat = re.compile(rf"{re.escape(ticket_id)}-review-(\d+)\.jsonl$")
    for path in logdir.glob("*.jsonl"):
        match = pat.match(path.name)
        if match:
            nums.append(int(match.group(1)))
    number = max(nums, default=0) + 1
    return logdir / f"{ticket_id}-review-{number}.jsonl"


def infra_error_text(log_text: str):
    return bool(INFRA_PATTERN.search(log_text or ""))


def is_infra_failure(
    log_text: str = "",
    returncode: int | None = None,
    report_written: bool = False,
    report_status_value: str | None = None,
):
    """Provider/network failures do not count as task failures."""
    if report_status_value in ("done", "blocked", "partial", "hold-rework"):
        return False
    if report_written:
        return False
    if isinstance(returncode, int) and (returncode == 429 or 500 <= returncode <= 599):
        return True
    return infra_error_text(log_text)


def infra_backoff_seconds(index: int):
    index = max(0, int(index))
    return INFRA_BACKOFF_SECONDS[min(index, len(INFRA_BACKOFF_SECONDS) - 1)]


def loop_is_paused(plan: dict, now: datetime | None = None):
    now = now or utc_now()
    state = plan.get("_infra_state") if isinstance(plan, dict) else None
    if isinstance(state, dict):
        paused = state.get("paused") is True
        until = parse_utc(state.get("pause_until"))
        if paused and (until is None or until > now):
            return True
    if plan.get("_infra_paused") is True:
        until = parse_utc(plan.get("_infra_pause_until"))
        if until is None or until > now:
            return True
    return False


def retry_is_due(ticket: dict, now: datetime | None = None):
    now = now or utc_now()
    retry_at = ticket.get("_infra_retry_at") or ticket.get("_retry_at")
    when = parse_utc(retry_at)
    return when is None or when <= now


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
        tmp.write_text(
            yaml.safe_dump(plan, sort_keys=False, allow_unicode=True), encoding="utf-8"
        )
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


def is_proposed_ticket(ticket: dict):
    return (
        ticket.get("proposed") is True
        or ticket.get("candidate_status") == "proposed"
        or ticket.get("watch_key") is not None
    )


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
    if loop_is_paused(plan):
        return []
    ready = []
    now = utc_now()
    for ticket in plan["tasks"]:
        if is_proposed_ticket(ticket):
            continue
        if ticket.get("status", "todo") != "todo":
            continue
        if not retry_is_due(ticket, now):
            continue
        if all(
            tickets.get(dep, {}).get("status") == "done"
            for dep in ticket.get("depends", [])
        ):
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
    prompt = (
        f"Execute {task_file} exactly. Working directory: {ROOT}. "
        f"Write the final report to {report}. Do not dispatch real tickets."
    )
    cmd = ["opencode", "run", "--model", model, "--format", "json", prompt]
    if is_gpu_ticket(ticket):
        cmd = [
            "flock",
            "-o",
            GPU_LOCK,
            *cmd,
        ]  # -o: children (servers) must not inherit the lock
    return cmd


def render():
    subprocess.run(
        [sys.executable, str(ROOT / "tools" / "gen_tasks.py")], cwd=ROOT, check=True
    )


def run_reviewer(ticket: dict, model_override: str | None = None):
    data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
    reviewer = ticket.get("reviewer", "none")
    if reviewer == "none":
        return {"run": False, "passed": True, "status": "not_required"}
    num = int(ticket["id"][1:])
    review_report = ROOT / "tasks" / "reports" / f"task_{num:03d}.review.md"
    before = review_snapshot(ticket["id"])
    model = model_override or model_for(
        "cheap" if reviewer == "cheap" else reviewer, data
    )
    prompt = (
        f"Review {ticket['id']} in {ROOT}. Read its rendered ticket and implementation diff. "
        f"Write concise review findings to {review_report}."
    )
    proc = subprocess.run(
        ["opencode", "run", "--model", model, "--format", "json", prompt],
        cwd=ROOT,
        check=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    output = proc.stdout.decode("utf-8", errors="replace")
    review_log = next_review_log(ticket["id"])
    review_log.write_text(output, encoding="utf-8")
    after = review_snapshot(ticket["id"])
    written = before != after
    status = review_status(ticket["id"]) if written else "none"

    infra = is_infra_failure(
        output,
        proc.returncode,
        report_written=written,
        report_status_value=status,
    )
    passed = proc.returncode == 0 and written and status == "pass"
    result = {
        "run": True,
        "passed": passed,
        "infra": infra,
        "status": status,
        "returncode": proc.returncode,
        "model": model,
        "log_text": output,
        "report": str(review_report),
    }
    log_event(
        "review_infra" if infra else ("review_pass" if passed else "review_failed"),
        ticket["id"],
        model=model,
        returncode=proc.returncode,
        status=status,
        log=str(review_log),
    )
    return result


def finish_done_ticket(
    ticket: dict,
    model_override: str | None = None,
    review: dict | None = None,
):
    """Gate auto-push behind a successful configured review."""
    ticket_id = ticket["id"]
    set_status(ticket_id, "done")
    clear_infra_retry(ticket_id)
    if review is None:
        if model_override or ticket.get("_infra_model"):
            review = run_reviewer(ticket, model_override or ticket.get("_infra_model"))
        else:
            review = run_reviewer(ticket)
    if not isinstance(review, dict):
        review = {
            "run": bool(ticket.get("reviewer", "none") != "none"),
            "passed": False,
            "infra": False,
            "status": "none",
            "log_text": "",
            "returncode": 1,
        }
    render()

    if review.get("infra"):
        schedule_infra_retry(
            ticket_id,
            review.get("model") or ticket.get("model") or "reviewer",
            review.get("log_text", ""),
            review.get("returncode"),
        )
        update_infra_phase(ticket_id, "review")
        render()
        return "infra"

    if ticket.get("reviewer", "none") != "none" and not review.get("passed"):
        set_status(ticket_id, "hold-rework")
        log_event("review_failed_no_push", ticket_id, status=review.get("status"))
        render()
        return "hold-rework"

    push = auto_push_done_ticket(ticket_id)
    if not isinstance(push, dict):
        push = {"pushed": False, "reason": "push_result_missing"}
    if not push.get("pushed"):
        set_status(ticket_id, "hold-rework")
        log_event("done_push_failed", ticket_id, result=push.get("reason"))
        render()
        return "hold-rework"
    return "done"


def update_infra_phase(ticket_id: str, phase: str):
    def modify(ticket, _plan):
        ticket["_infra_phase"] = phase

    update_ticket(ticket_id, modify)


def clear_infra_retry(ticket_id: str, now: datetime | None = None):
    now = now or utc_now()

    def modify(ticket, plan):
        del plan
        for key in (
            "_infra_retry_at",
            "_infra_retry_count",
            "_infra_retry_index",
            "_infra_model",
            "_infra_phase",
            "_infra_last_failure_at",
        ):
            ticket.pop(key, None)

    try:
        update_ticket(ticket_id, modify)
    except KeyError:
        pass


def schedule_infra_retry(
    ticket_id: str,
    model: str,
    log_text: str = "",
    returncode: int | None = None,
    now: datetime | None = None,
):
    now = now or utc_now()

    def modify(ticket, plan):
        ticket["status"] = "todo"
        count = int(
            ticket.get("_infra_retry_count", ticket.get("_infra_retry_index", 0)) or 0
        )
        delay = infra_backoff_seconds(count)
        ticket["_infra_retry_count"] = count + 1
        ticket["_infra_retry_index"] = count + 1
        ticket["_infra_retry_at"] = utc_timestamp(now + timedelta(seconds=delay))
        ticket["_infra_model"] = model
        ticket["_infra_last_failure_at"] = utc_timestamp(now)

        state = plan.get("_infra_state")
        if not isinstance(state, dict):
            state = {}
        started = parse_utc(state.get("started_at"))
        if started is None:
            started = now
            state["started_at"] = utc_timestamp(started)
        state["failures"] = int(state.get("failures", 0) or 0) + 1
        state["last_at"] = utc_timestamp(now)

        paused = loop_is_paused(plan, now)
        if now - started >= timedelta(seconds=INFRA_WINDOW_SECONDS):
            paused = True
            state["paused"] = True
            state["paused_at"] = utc_timestamp(now)
            state["paused_by_ticket"] = ticket_id
            plan["_infra_paused"] = True
            plan["_infra_pause_until"] = None
            log_event(
                "infra_loop_paused",
                ticket_id,
                now,
                elapsed_seconds=int((now - started).total_seconds()),
                failures=int(state["failures"]),
            )
        else:
            if paused:
                state["paused"] = True
            else:
                state["paused"] = False
                plan.pop("_infra_paused", None)
                plan.pop("_infra_pause_until", None)
        plan["_infra_state"] = state

    update_ticket(ticket_id, modify)

    log_event(
        "infra_retry_scheduled",
        ticket_id,
        now,
        model=model,
        returncode=returncode,
        retry_at=(
            utc_timestamp(
                now
                + timedelta(
                    seconds=infra_backoff_seconds(
                        int(load_ticket(ticket_id).get("_infra_retry_count", 1)) - 1
                    )
                )
            )
        ),
    )
    return load_ticket(ticket_id)


def load_ticket(ticket_id: str):
    plan = load_plan()
    return next((t for t in plan["tasks"] if t["id"] == ticket_id), {})


def advance_escalation(ticket_id: str):
    plan = load_plan()
    current = next((t for t in plan["tasks"] if t["id"] == ticket_id), {})
    index = int(current.get("_escalation_index", 0))
    chain = yaml.safe_load(MODELS.read_text(encoding="utf-8"))["escalation"]

    if index + 1 < len(chain):

        def advance(ticket, _plan):
            ticket["status"] = "todo"
            ticket["_escalation_index"] = index + 1

        update_ticket(ticket_id, advance)
        log_event("task_escalation", ticket_id, escalation_index=index + 1)
        return "todo"

    set_status(ticket_id, "blocked")
    log_event("task_blocked", ticket_id)
    return "blocked"


def git_env(extra=None):
    env = os.environ.copy()
    env.pop("GIT_INDEX_FILE", None)
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_EDITOR"] = "true"
    if extra:
        env.update(extra)
    return env


def git_run(repo: Path, args: list[str], env_extra=None):
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        check=False,
        env=git_env(env_extra),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def auto_push_done_ticket(
    ticket_id: str, repo: Path | None = None, now: datetime | None = None
):
    """Push a finished ticket to origin/main when it is fast-forwardable."""
    repo = Path(repo or ROOT)
    now = now or utc_now()
    timestamp = utc_timestamp(now)
    reason = f"dispatcher {ticket_id} {timestamp}"

    fetch = git_run(repo, ["fetch", "--prune", "origin"])
    if fetch.returncode != 0:
        result = {
            "ticket": ticket_id,
            "pushed": False,
            "reason": "fetch_failed",
            "detail": fetch.stdout.strip(),
        }
        log_event(
            "auto_push_failed", ticket_id, now, reason=reason, result="fetch_failed"
        )
        return result

    branch = git_run(repo, ["symbolic-ref", "--short", "HEAD"])
    branch_name = branch.stdout.strip()
    if branch.returncode != 0 or branch_name != "main":
        result = {
            "ticket": ticket_id,
            "pushed": False,
            "reason": "not_on_main",
            "branch": branch_name,
        }
        log_event(
            "auto_push_skipped",
            ticket_id,
            now,
            reason=reason,
            result="not_on_main",
            branch=branch_name,
        )
        return result

    origin_check = git_run(repo, ["rev-parse", "--verify", "refs/remotes/origin/main"])
    if origin_check.returncode != 0:
        result = {"ticket": ticket_id, "pushed": False, "reason": "no_origin_main"}
        log_event(
            "auto_push_skipped", ticket_id, now, reason=reason, result="no_origin_main"
        )
        return result

    count = git_run(repo, ["rev-list", "--left-right", "--count", "origin/main...main"])
    if count.returncode != 0:
        result = {
            "ticket": ticket_id,
            "pushed": False,
            "reason": "count_failed",
            "detail": count.stdout.strip(),
        }
        log_event(
            "auto_push_failed", ticket_id, now, reason=reason, result="count_failed"
        )
        return result

    parts = count.stdout.strip().split()
    left, right = (int(parts[0]), int(parts[1])) if len(parts) == 2 else (0, 0)
    if right == 0:
        result = {
            "ticket": ticket_id,
            "pushed": False,
            "reason": "not_ahead",
            "left": left,
            "right": right,
        }
        log_event(
            "auto_push_skipped",
            ticket_id,
            now,
            reason=reason,
            result="not_ahead",
            left=left,
            right=right,
        )
        return result

    fast_forward = git_run(repo, ["merge-base", "--is-ancestor", "origin/main", "main"])
    rebase_attempted = False
    rebase_succeeded = None

    if fast_forward.returncode != 0:
        rebase_attempted = True
        rebase = git_run(repo, ["pull", "--rebase", "origin", "main"])
        rebase_succeeded = rebase.returncode == 0
        if not rebase_succeeded:
            abort = git_run(repo, ["rebase", "--abort"])
            result = {
                "ticket": ticket_id,
                "pushed": False,
                "reason": "rebase_failed",
                "rebase_aborted": abort.returncode == 0,
                "rebase_attempted": True,
                "detail": rebase.stdout.strip(),
            }
            log_event(
                "auto_push_failed",
                ticket_id,
                now,
                reason=reason,
                result="rebase_failed",
                rebase_aborted=abort.returncode == 0,
                detail=rebase.stdout.strip(),
            )
            return result

        fast_forward = git_run(
            repo, ["merge-base", "--is-ancestor", "origin/main", "main"]
        )
        count = git_run(
            repo, ["rev-list", "--left-right", "--count", "origin/main...main"]
        )
        parts = count.stdout.strip().split() if count.returncode == 0 else []
        left, right = (
            (int(parts[0]), int(parts[1])) if len(parts) == 2 else (left, right)
        )

    if fast_forward.returncode != 0 or right == 0:
        result = {
            "ticket": ticket_id,
            "pushed": False,
            "reason": "not_fast_forward",
            "rebase_attempted": rebase_attempted,
            "rebase_succeeded": rebase_succeeded,
            "left": left,
            "right": right,
        }
        log_event(
            "auto_push_failed",
            ticket_id,
            now,
            reason=reason,
            result="not_fast_forward",
            rebase_attempted=rebase_attempted,
            rebase_succeeded=rebase_succeeded,
        )
        return result

    push = git_run(
        repo,
        ["push", "origin", "main:main"],
        {"LUNI_PUSH_GATE": "1", "LUNI_PUSH_REASON": reason},
    )
    pushed = push.returncode == 0
    result = {
        "ticket": ticket_id,
        "pushed": pushed,
        "reason": "pushed" if pushed else "push_failed",
        "rebase_attempted": rebase_attempted,
        "rebase_succeeded": rebase_succeeded,
        "left": left,
        "right": right,
        "detail": push.stdout.strip(),
    }
    log_event(
        "auto_push" if pushed else "auto_push_failed",
        ticket_id,
        now,
        reason=reason,
        result="pushed" if pushed else "push_failed",
        rebase_attempted=rebase_attempted,
        rebase_succeeded=rebase_succeeded,
    )
    return result


push_done_ticket = auto_push_done_ticket


def execute_attempt(ticket: dict, model: str):
    cmd = build_command(ticket, model)
    log = next_log(ticket["id"])
    before = report_snapshot(ticket["id"])
    proc = subprocess.run(
        cmd,
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )
    output = proc.stdout.decode("utf-8", errors="replace")
    log.write_text(output, encoding="utf-8")
    after = report_snapshot(ticket["id"])
    report_written = before != after

    status = report_status(ticket["id"]) if report_written else "none"

    if status in ("done", "blocked", "partial", "hold-rework"):
        infra = False
    else:
        infra = is_infra_failure(
            output,
            proc.returncode,
            report_written=report_written,
            report_status_value=status,
        )
    _ATTEMPT_DETAILS[ticket["id"]] = {
        "returncode": proc.returncode,
        "log_text": output,
        "report_written": report_written,
        "status": status,
        "infra": infra,
    }
    if infra:
        log_event(
            "infra_detected",
            ticket["id"],
            model=model,
            returncode=proc.returncode,
            log=str(log),
        )
    return proc.returncode, status


def handle_result(ticket: dict, model: str):
    first = execute_attempt(ticket, model)
    rc, status = (
        first if isinstance(first, tuple) and len(first) >= 2 else (first, "none")
    )
    detail = _ATTEMPT_DETAILS.pop(ticket["id"], {})
    infra = detail.get("infra")
    log_text = detail.get("log_text", "")
    report_written = detail.get("report_written", status not in ("none", ""))

    if infra is None:
        infra = is_infra_failure(
            log_text,
            rc,
            report_written=report_written,
            report_status_value=status,
        )

    if infra:
        schedule_infra_retry(
            ticket["id"],
            model,
            log_text,
            rc,
        )
        render()
        return "infra"

    if status == "done":
        return finish_done_ticket(ticket)

    if status == "partial":
        second = execute_attempt(ticket, model)
        rc, status = (
            second
            if isinstance(second, tuple) and len(second) >= 2
            else (second, "none")
        )
        detail = _ATTEMPT_DETAILS.pop(ticket["id"], {})
        infra = detail.get("infra")
        log_text = detail.get("log_text", "")
        report_written = detail.get("report_written", status not in ("none", ""))
        if infra is None:
            infra = is_infra_failure(
                log_text,
                rc,
                report_written=report_written,
                report_status_value=status,
            )
        if infra:
            schedule_infra_retry(ticket["id"], model, log_text, rc)
            render()
            return "infra"
        if status == "done":
            return finish_done_ticket(ticket)
        if status == "hold-rework":
            set_status(ticket["id"], "hold-rework")
            clear_infra_retry(ticket["id"])
            render()
            return "hold-rework"

        clear_infra_retry(ticket["id"])
        result = advance_escalation(ticket["id"])
        render()
        return result

    if status == "blocked":
        clear_infra_retry(ticket["id"])
        result = advance_escalation(ticket["id"])
        render()
        return result

    if status == "hold-rework":
        set_status(ticket["id"], "hold-rework")
        clear_infra_retry(ticket["id"])
        render()
        return "hold-rework"

    clear_infra_retry(ticket["id"])
    set_status(ticket["id"], "todo")
    log_event("no_task_report", ticket["id"], model=model, returncode=rc)
    render()
    return "todo"


def run_claimed_ticket(ticket: dict, model_override: str | None = None):
    render()
    data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
    plan = load_plan()
    current = next((t for t in plan["tasks"] if t["id"] == ticket["id"]), ticket)
    infra_model = current.get("_infra_model")
    infra_phase = current.get("_infra_phase")
    index = int(current.get("_escalation_index", 0))
    model = (
        model_override
        or infra_model
        or (
            ticket_model(current, data)
            if index == 0
            else escalation_model(current, index)
        )
    )
    if infra_phase == "review":
        review = run_reviewer(current, infra_model or model_override)
        if review.get("infra"):
            schedule_infra_retry(
                current["id"],
                review.get("model") or model,
                review.get("log_text", ""),
                review.get("returncode"),
            )
            update_infra_phase(current["id"], "review")
            render()
            return "infra"
        if not review.get("passed"):
            set_status(current["id"], "hold-rework")
            render()
            return "hold-rework"
        return finish_done_ticket(current, infra_model or model_override)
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
        if is_proposed_ticket(ticket):
            parser.error(
                f"{args.id} is a proposed watch candidate and cannot be dispatched"
            )
        data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
        if args.escalation_index is None:
            index = int(ticket.get("_escalation_index", 0))
            model = (
                ticket_model(ticket, data)
                if index == 0
                else escalation_model(ticket, index)
            )
        else:
            model = escalation_model(ticket, args.escalation_index)
        if args.dry_run:
            print(" ".join(shlex.quote(x) for x in build_command(ticket, model)))
            return
        current = load_plan()
        live = next((t for t in current["tasks"] if t["id"] == ticket["id"]), ticket)
        if live.get("_infra_model"):
            model = live["_infra_model"]
        run_ticket(live, model)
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
                cpu_slots = sum(
                    1 for future in running if getattr(future, "_gpu", False) is False
                )
                gpu_slots = sum(
                    1 for future in running if getattr(future, "_gpu", False) is True
                )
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
                    if is_proposed_ticket(ticket):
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
                if args.once and not running:
                    break
                if running:
                    wait(running, timeout=1, return_when=FIRST_COMPLETED)
                elif not started:
                    if args.once:
                        break
                    time.sleep(60)


if __name__ == "__main__":
    main()
