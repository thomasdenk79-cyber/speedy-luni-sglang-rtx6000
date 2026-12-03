#!/usr/bin/env python3
"""Thin restart-safe dispatcher for speedy's task plan."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

import yaml

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "tasks" / "plan.yaml"
MODELS = ROOT / "tasks" / "models.yaml"
PLAN_LOCK = ROOT / "tasks" / ".plan.lock"
_DEFAULT_PLAN = PLAN
_DEFAULT_PLAN_LOCK = PLAN_LOCK
GPU_LOCK = "/srv/llm-cache/speedy/gpu.lock"
WORKTREES_ROOT = Path(os.environ.get(
    "SPEEDY_WORKTREES_ROOT", "/srv/community-repos/speedy-wt"
))

INFRA_BACKOFF_SECONDS = (60, 120, 300, 600, 1200)
INFRA_BACKOFF_MINUTES = (1, 2, 5, 10, 20)
INFRA_PAUSE_AFTER_SECONDS = 2 * 60 * 60
INFRA_RETRY_FIELD = "_retry_at"
BACKOFF_SECONDS = INFRA_BACKOFF_SECONDS
_last_attempt_output = {}


def utc_timestamp(now: datetime | None = None) -> str:
    if now is None:
        now = datetime.now(timezone.utc)
    if isinstance(now, str):
        parsed = parse_utc(now)
        if parsed is not None:
            now = parsed
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    return now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_utc(value: str | datetime | None) -> datetime | None:
    if not value:
        return None
    if isinstance(value, datetime):
        parsed = value
    else:
        try:
            if value.endswith("Z"):
                value = value[:-1] + "+00:00"
            parsed = datetime.fromisoformat(value)
        except (AttributeError, TypeError, ValueError):
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def infra_backoff_seconds(failure_count: int) -> int:
    """Return the retry delay; the 20 minute delay is retained after the fifth failure."""
    index = max(int(failure_count), 1) - 1
    if index >= len(INFRA_BACKOFF_SECONDS):
        return INFRA_BACKOFF_SECONDS[-1]
    return INFRA_BACKOFF_SECONDS[index]


retry_delay_seconds = infra_backoff_seconds
backoff_seconds = infra_backoff_seconds
infra_backoff = infra_backoff_seconds


INFRA_MARKERS = (
    "ENOTFOUND",
    "eNotFound",
    "ECONNRESET",
    "ETIMEDOUT",
    "fetch failed",
    "connection reset",
    "socket hang up",
    "network error",
    "network is unreachable",
    "timed out",
    "timeout",
    "deadline exceeded",
    "too many requests",
    "rate limit",
)


def is_infra_failure(output: str = "", returncode: int | None = None,
                     report_written: bool = False) -> bool:
    """Classify provider/network failures only when this run wrote no report."""
    if report_written:
        return False
    text = output or ""
    if not isinstance(text, str):
        text = str(text)
    lower = text.lower()
    for marker in INFRA_MARKERS:
        if marker.lower() in lower:
            return True
    status_match = re.compile(r"(?i)(?:429|5(?:[0-9]{2}|xx))(?![0-9])")
    if status_match.search(text):
        return True
    if isinstance(returncode, int):
        if returncode == 429 or 500 <= returncode <= 599:
            return True
    if isinstance(returncode, dict):
        for key in ("exit_code", "exitCode", "code", "status"):
            value = returncode.get(key)
            if isinstance(value, int) and value:
                return is_infra_failure(text, value, report_written)
    return False


# Short aliases for unit and integration callers.
classify_infra_failure = is_infra_failure
infra_failure = is_infra_failure


def report_path(ticket_id: str, repo: Path | None = None) -> Path:
    num = int(ticket_id[1:])
    if repo is not None:
        base = Path(repo)
    else:
        worktree = ticket_worktree({"id": ticket_id})
        base = worktree if worktree.exists() else ROOT
    return base / "tasks" / "reports" / f"task_{num:03d}.md"


def file_snapshot(path: Path) -> dict:
    path = Path(path)
    if not path.exists():
        return {"exists": False, "sha256": None, "mtime_ns": None}
    data = path.read_bytes()
    stat = path.stat()
    return {"exists": True, "sha256": hashlib.sha256(data).hexdigest(),
            "mtime_ns": stat.st_mtime_ns}


def file_written_since(path: Path, snapshot: dict) -> bool:
    before_exists = bool(snapshot.get("exists"))
    after = file_snapshot(path)
    if not after["exists"]:
        return False
    if not before_exists:
        return True
    return after.get("sha256") != snapshot.get("sha256")


def report_snapshot(ticket_id: str) -> dict:
    return file_snapshot(report_path(ticket_id))


def valid_task_report_status(ticket_id: str) -> str:
    path = report_path(ticket_id)
    if not path.exists():
        return "none"
    text = path.read_text(encoding="utf-8", errors="replace")
    status_match = None
    for line in text.splitlines():
        match = re.fullmatch(r"TASK:[ \t]*(\S+)[ \t]+STATUS:[ \t]*(DONE|BLOCKED|PARTIAL|HOLD-REWORK)[ \t]*", line)
        if match:
            status_match = match
            break
    if not status_match:
        return "none"
    report_id = status_match.group(1).upper()
    if report_id != ticket_id.upper():
        return "none"
    return status_match.group(2).lower()


def report_written_since(ticket_id: str, snapshot: dict) -> bool:
    before_exists = bool(snapshot.get("exists"))
    path = report_path(ticket_id)
    if not path.exists():
        return False
    after = report_snapshot(ticket_id)
    changed = (not before_exists or
               after.get("sha256") != snapshot.get("sha256"))
    return changed and valid_task_report_status(ticket_id) != "none"


def infra_log_event(ticket_id: str, event: str, **details) -> None:
    logdir = status_repo() / "tasks" / "logs"
    logdir.mkdir(parents=True, exist_ok=True)
    row = {"ts": utc_timestamp(), "ticket": ticket_id, "event": event}
    row.update(details)
    with (logdir / "infra.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")


def infra_loop_paused(plan: dict) -> bool:
    state = plan.get("_infra_state") or {}
    return bool(state.get("paused", False))


def loop_paused(plan: dict) -> bool:
    return infra_loop_paused(plan)


is_infra_loop_paused = infra_loop_paused

def find_main_checkout(repo: Path | None = None) -> Path:
    """Return the checkout whose HEAD is main, or the supplied checkout fallback."""
    repo = Path(repo) if repo is not None else ROOT
    override = os.environ.get("SPEEDY_MAIN_REPO")
    if override:
        candidate = Path(override).resolve()
        if candidate.exists():
            return candidate

    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "worktree", "list", "--porcelain"],
            cwd=repo,
            env={key: value for key, value in os.environ.items() if key != "GIT_INDEX_FILE"},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=60,
        )
        current = None
        if proc.returncode == 0:
            for line in proc.stdout.splitlines():
                if line.startswith("worktree "):
                    current = Path(line[len("worktree "):]).resolve()
                elif line == "branch refs/heads/main" and current is not None:
                    return current
    except (OSError, subprocess.TimeoutExpired):
        pass
    return repo.resolve()


main_checkout = find_main_checkout


def status_repo() -> Path:
    return find_main_checkout(ROOT)


def status_plan_path() -> Path:
    if PLAN != _DEFAULT_PLAN:
        return PLAN
    main = status_repo()
    if main != ROOT.resolve():
        return main / "tasks" / "plan.yaml"
    return PLAN


def status_lock_path() -> Path:
    if PLAN_LOCK != _DEFAULT_PLAN_LOCK:
        return PLAN_LOCK
    main = status_repo()
    if main != ROOT.resolve():
        return main / "tasks" / ".plan.lock"
    return PLAN_LOCK


def load_plan():
    plan_path = status_plan_path()
    return yaml.safe_load(plan_path.read_text(encoding="utf-8") or "{}")


def update_plan(modify):
    """Exclusive flock, reload, modify plan, and atomically rename plan.yaml."""
    plan_path = status_plan_path()
    lock_path = status_lock_path()
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        plan = yaml.safe_load(plan_path.read_text(encoding="utf-8") or "{}")
        modify(plan)
        tmp = plan_path.with_suffix(".yaml.tmp")
        tmp.write_text(yaml.safe_dump(plan, sort_keys=False, allow_unicode=True), encoding="utf-8")
        os.replace(tmp, plan_path)
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


def update_ticket(ticket_id: str, modify):
    """Atomically modify one ticket plus optional top-level plan state."""
    def modify_plan(plan):
        ticket = next((t for t in plan["tasks"] if t["id"] == ticket_id), None)
        if ticket is None:
            raise KeyError(ticket_id)
        modify(ticket, plan)
    update_plan(modify_plan)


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
    if infra_loop_paused(plan):
        return []
    tickets = {t["id"]: t for t in plan["tasks"]}
    ready = []
    now = datetime.now(timezone.utc)
    for ticket in plan["tasks"]:
        if ticket.get("status", "todo") != "todo":
            continue
        retry_at = parse_utc(ticket.get(INFRA_RETRY_FIELD))
        if retry_at is not None and retry_at > now:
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
    logdir = status_repo() / "tasks" / "logs"
    logdir.mkdir(parents=True, exist_ok=True)
    nums = []
    pat = re.compile(rf"{re.escape(ticket_id)}-(\d+)\.jsonl$")
    for path in logdir.glob("*.jsonl"):
        m = pat.match(path.name)
        if m:
            nums.append(int(m.group(1)))
    n = max(nums, default=0) + 1
    return logdir / f"{ticket_id}-{n}.jsonl"


def ticket_worktree(ticket: dict, repo: Path | None = None) -> Path:
    """Return the isolated notes checkout path for a ticket."""
    return WORKTREES_ROOT / f"tkt-{ticket['id']}"


def ensure_ticket_worktree(ticket: dict, repo: Path | None = None) -> dict:
    """Create or reuse a ticket worktree/branch, never on the main checkout."""
    repo = Path(repo) if repo is not None else find_main_checkout(ROOT)
    ticket_id = ticket["id"]
    branch = f"tkt/{ticket_id}"
    worktree = ticket_worktree(ticket)
    worktree.parent.mkdir(parents=True, exist_ok=True)

    if worktree.exists():
        wt_branch = git_git(worktree, "symbolic-ref", "--short", "HEAD")
        if wt_branch.returncode == 0:
            actual = wt_branch.stdout.strip()
            if actual != branch:
                return {"ticket": ticket_id, "worktree": str(worktree),
                        "branch": branch, "created": False,
                        "error": f"worktree branch mismatch: {actual}"}
        elif wt_branch.returncode != 0:
            return {"ticket": ticket_id, "worktree": str(worktree),
                    "branch": branch, "created": False,
                    "error": "existing worktree is not on a branch"}
        fetched = git_git(worktree, "fetch", "origin", "--prune")
        return {"ticket": ticket_id, "worktree": str(worktree),
                "branch": branch, "created": False,
                "fetch": fetched.returncode}

    fetched = git_git(repo, "fetch", "origin", "--prune")

    existing = git_git(repo, "rev-parse", "--verify", f"refs/heads/{branch}")
    remote = git_git(repo, "rev-parse", "--verify", f"refs/remotes/origin/{branch}")
    if existing.returncode == 0:
        added = git_git(repo, "worktree", "add", str(worktree), branch)
    elif remote.returncode == 0:
        added = git_git(repo, "worktree", "add", "-b", branch,
                        str(worktree), f"refs/remotes/origin/{branch}")
    else:
        origin_main = git_git(repo, "rev-parse", "--verify", "origin/main")
        if origin_main.returncode == 0:
            base = "origin/main"
        else:
            base_ref = git_git(repo, "rev-parse", "--verify", "refs/heads/main")
            if base_ref.returncode != 0:
                return {"ticket": ticket_id, "worktree": str(worktree),
                        "branch": branch, "created": False,
                        "error": fetched.stdout.strip() or "origin/main and main are missing"}
            base = "main"
        added = git_git(repo, "worktree", "add", "-b", branch,
                        str(worktree), base)
    if added.returncode != 0:
        return {"ticket": ticket_id, "worktree": str(worktree),
                "branch": branch, "created": False,
                "error": added.stdout.strip()}
    return {"ticket": ticket_id, "worktree": str(worktree),
            "branch": branch, "created": True}


def build_command(ticket: dict, model: str, dry_run: bool = False):
    ticket_num = int(ticket["id"][1:])
    worktree = ticket_worktree(ticket)
    task_file = worktree / "tasks" / f"task_{ticket_num:03d}.md"
    report = worktree / "tasks" / "reports" / f"task_{ticket_num:03d}.md"
    prompt = (
        f"Execute {task_file} exactly. Working directory: {worktree}. "
        f"Write the final report to {report}. Do not dispatch real tickets. "
        f"This is a private ticket worktree on branch tkt/{ticket['id']}. "
        f"Commit only files for this ticket in {worktree}; do not use git add -A. "
        f"Use commit identity -c user.name=\"Thomas Denk\" -c user.email=\"thomas.denk@siemens.com\" "
        f"and trailer Co-authored-by: github-copilot/mai-code-2-flash. "
        f"Status writes stay in the MAIN checkout plan.yaml through the dispatcher "
        f"locked helper. Do not edit tasks/plan.yaml in this worktree."
    )
    cmd = ["opencode", "run", "--model", model, "--format", "json", prompt]
    if is_gpu_ticket(ticket):
        cmd = ["flock", "-o", GPU_LOCK, *cmd]  # -o: children (servers) must not inherit the lock
    return cmd


def render():
    main = find_main_checkout(ROOT)
    subprocess.run([sys.executable, str(main / "tools" / "gen_tasks.py")], cwd=main, check=True)


def report_status(ticket_id: str):
    return valid_task_report_status(ticket_id)


def latest_log(ticket_id: str) -> Path | None:
    logdir = status_repo() / "tasks" / "logs"
    pat = re.compile(rf"{re.escape(ticket_id)}-(\d+)\.jsonl$")
    matches = []
    for path in logdir.glob("*.jsonl") if logdir.exists() else ():
        match = pat.match(path.name)
        if match:
            matches.append((int(match.group(1)), path))
    return max(matches, default=(0, None))[1]


def read_latest_attempt_output(ticket_id: str) -> str:
    stored = globals().get("_last_attempt_output")
    if isinstance(stored, dict):
        output = stored.pop(ticket_id, None)
        if output:
            return str(output)
    elif isinstance(stored, str) and stored:
        globals()["_last_attempt_output"] = {}
        return stored
    path = latest_log(ticket_id)
    if path is None:
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def read_latest_attempt_returncode(ticket_id: str) -> int | None:
    stored = globals().get("_last_attempt_returncode")
    if isinstance(stored, dict):
        value = stored.pop(ticket_id, None)
        if isinstance(value, int):
            return value
    if isinstance(stored, int):
        return stored
    return None


def review_report_path(ticket_id: str) -> Path:
    num = int(ticket_id[1:])
    worktree = ticket_worktree({"id": ticket_id})
    base = worktree if worktree.exists() else ROOT
    return base / "tasks" / "reports" / f"task_{num:03d}.review.md"


def valid_reviewer_status(ticket_id: str) -> str:
    path = review_report_path(ticket_id)
    if not path.exists():
        return "none"
    text = path.read_text(encoding="utf-8", errors="replace")

    for line in text.splitlines():
        review_match = re.fullmatch(r"TASK:[ \t]*(\S+)[ \t]+REVIEW:[ \t]*(PASS|FAIL)[ \t]*", line)
        if review_match:
            if review_match.group(1).upper() != ticket_id.upper():
                return "none"
            return review_match.group(2).lower()

    for line in text.splitlines():
        task_match = re.fullmatch(r"TASK:[ \t]*(\S+)[ \t]*", line)
        if task_match and task_match.group(1).upper() != ticket_id.upper():
            return "none"

    status_match = None
    for line in text.splitlines():
        match = re.fullmatch(r"STATUS:[ \t]*(APPROVED(?:[ \t]+\([^\r\n]*\))?|BLOCKED|PASS|FAIL)[ \t]*", line)
        if match:
            status_match = match
            break
    if not status_match:
        return "none"
    value = status_match.group(1)
    return "approved" if value.upper().startswith("APPROVED") else value.lower()


valid_review_status = valid_reviewer_status


def run_reviewer(ticket: dict, model_override: str | None = None):
    data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
    reviewer = ticket.get("reviewer", "none")
    if reviewer == "none":
        return {"reviewed": True, "returncode": 0, "status": "none", "report": None}
    num = int(ticket["id"][1:])
    ensure = ensure_ticket_worktree(ticket)
    if ensure.get("error"):
        return {"reviewed": True, "returncode": 1, "status": "none",
                "report": str(review_report_path(ticket["id"])), "written": False,
                "infra": False, "model": model_override or "", "output": ensure["error"]}
    worktree = ticket_worktree(ticket)
    review_report = worktree / "tasks" / "reports" / f"task_{num:03d}.review.md"
    model = model_override or model_for("cheap" if reviewer == "cheap" else reviewer, data)
    prompt = (
        f"Review {ticket['id']} in {worktree}. Read its rendered ticket and implementation diff. "
        f"Write concise review findings to {review_report}. Do not edit tasks/plan.yaml."
    )
    before = file_snapshot(review_report)
    proc = subprocess.run(["opencode", "run", "--model", model, "--format", "json", prompt],
                          cwd=worktree, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = proc.stdout.decode("utf-8", errors="replace")
    written = file_written_since(review_report, before)
    status = valid_reviewer_status(ticket["id"])
    infra = is_infra_failure(output, proc.returncode, report_written=written)
    result = {"reviewed": True, "returncode": proc.returncode,
              "status": status, "report": str(review_report),
              "written": written, "output": output,
              "infra": infra, "model": model}
    return result


def execute_attempt(ticket: dict, model: str):
    ensure = ensure_ticket_worktree(ticket)
    if ensure.get("error"):
        raise RuntimeError(ensure["error"])
    worktree = ticket_worktree(ticket)
    cmd = build_command(ticket, model)
    log = next_log(ticket["id"])
    proc = subprocess.run(cmd, cwd=worktree, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = proc.stdout.decode("utf-8", errors="replace")
    log.write_text(output, encoding="utf-8")
    globals()["_last_attempt_output"] = {ticket["id"]: output}
    globals()["_last_attempt_returncode"] = {ticket["id"]: proc.returncode}
    return proc.returncode, report_status(ticket["id"])


def schedule_infra_retry(ticket_id: str, now: datetime | str | None = None,
                         log_event: bool = True, model: str | None = None,
                         phase: str = "execute") -> dict:
    """Keep an INFRA ticket retryable without escalation and update loop pause state."""
    now_dt = parse_utc(now) or datetime.now(timezone.utc)
    now_text = utc_timestamp(now_dt)
    result = {}

    def modify(plan):
        state = plan.setdefault("_infra_state", {})
        failures = int(state.get("failures", 0) or 0) + 1
        started_at = parse_utc(state.get("started_at"))
        if started_at is None:
            started_at = now_dt

        elapsed = max(0.0, (now_dt - started_at).total_seconds())
        paused = bool(state.get("paused", False)) or elapsed >= INFRA_PAUSE_AFTER_SECONDS
        delay = infra_backoff_seconds(failures)

        state.update({
            "paused": paused,
            "failures": failures,
            "started_at": utc_timestamp(started_at),
            "last_at": now_text,
        })
        ticket = next((item for item in plan["tasks"] if item["id"] == ticket_id), None)
        ticket_failures = 0
        if ticket is not None:
            ticket_failures = int(ticket.get("_infra_failures", 0) or 0) + 1
            delay = infra_backoff_seconds(ticket_failures)
            ticket["status"] = "todo"
            ticket["_infra_failures"] = ticket_failures
            ticket["_retry_phase"] = phase
            if model:
                ticket["_retry_model"] = model
            ticket[INFRA_RETRY_FIELD] = utc_timestamp(now_dt + timedelta(seconds=delay))

        result.update({
            "ticket": ticket_id,
            "failures": failures,
            "ticket_failures": ticket_failures,
            "delay_seconds": delay,
            "retry_at": ticket[INFRA_RETRY_FIELD] if ticket is not None else None,
            "paused": paused,
            "started_at": state["started_at"],
            "model": model,
            "phase": phase,
        })

    update_plan(modify)
    if log_event:
        infra_log_event(ticket_id, "infra_retry", **result)
    if result.get("paused"):
        if log_event:
            infra_log_event(ticket_id, "loop_paused", pause_after_seconds=INFRA_PAUSE_AFTER_SECONDS,
                            **{key: value for key, value in result.items() if key != "ticket"})
    return result


schedule_infra = schedule_infra_retry


def reset_infra_state(now: datetime | str | None = None, resume_paused: bool = False) -> None:
    now_dt = parse_utc(now) or datetime.now(timezone.utc)

    def modify(plan):
        state = plan.setdefault("_infra_state", {})
        state.update({"failures": 0, "started_at": None,
                      "last_at": utc_timestamp(now_dt)})
        if resume_paused:
            state["paused"] = False

    update_plan(modify)


def clear_ticket_retry(ticket_id: str) -> None:
    def modify(ticket, _plan):
        ticket.pop(INFRA_RETRY_FIELD, None)
        ticket.pop("_retry_model", None)
        ticket.pop("_retry_phase", None)
        ticket.pop("_infra_failures", None)
    update_ticket(ticket_id, modify)


def push_log_event(ticket_id: str, event: str, **details) -> None:
    logdir = status_repo() / "tasks" / "logs"
    logdir.mkdir(parents=True, exist_ok=True)
    row = {"ts": utc_timestamp(), "ticket": ticket_id, "event": event}
    row.update(details)
    with (logdir / "auto-push.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")


def git_git(repo: Path, *args: str, timeout: int = 60,
            env: dict | None = None,
            input_text: str | None = None) -> subprocess.CompletedProcess:
    git_env = dict(os.environ if env is None else env)
    git_env.pop("GIT_INDEX_FILE", None)
    return subprocess.run(["git", "-C", str(repo), *args], cwd=repo,
                          env=git_env, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, timeout=timeout,
                          input=input_text)


def auto_push_done_ticket(ticket_id: str, repo: Path | None = None,
                          now: datetime | str | None = None) -> dict:
    return git_push_done_ticket(ticket_id, repo=repo, now=now)


def git_push_done_ticket(ticket_id: str, repo: Path | None = None,
                         now: datetime | str | None = None) -> dict:
    """Push committed main to origin only after fetch and fast-forward checks."""
    repo = Path(repo) if repo is not None else find_main_checkout(ROOT)
    now_dt = parse_utc(now) or datetime.now(timezone.utc)
    timestamp = utc_timestamp(now_dt)
    result = {"ticket": ticket_id, "timestamp": timestamp, "pushed": False,
              "rebase_attempted": False}

    fetched = git_git(repo, "fetch", "origin", "--prune")
    if fetched.returncode != 0:
        result["error"] = fetched.stdout.strip()
        push_log_event(ticket_id, "push_failed", **result)
        return result

    branch = git_git(repo, "symbolic-ref", "--short", "HEAD")
    if branch.returncode != 0 or branch.stdout.strip() != "main":
        result["error"] = "main checkout required"
        push_log_event(ticket_id, "push_failed", **result)
        return result

    remote_ref = git_git(repo, "rev-parse", "--verify", "refs/remotes/origin/main")
    local_ref = git_git(repo, "rev-parse", "--verify", "refs/heads/main")
    if remote_ref.returncode != 0 or local_ref.returncode != 0:
        result["error"] = "missing main or origin/main"
        push_log_event(ticket_id, "push_failed", **result)
        return result

    remote_sha = remote_ref.stdout.strip()
    local_sha = local_ref.stdout.strip()
    result["remote_sha"] = remote_sha
    result["local_sha"] = local_sha

    if remote_sha == local_sha:
        result["pushed"] = False
        result["reason"] = "already current"
        push_log_event(ticket_id, "push_skipped", **result)
        return result

    ahead = git_git(repo, "rev-list", "--count", "origin/main..main")
    if ahead.returncode != 0 or int(ahead.stdout.strip() or "0") == 0:
        result["reason"] = "main is not ahead of origin/main"
        push_log_event(ticket_id, "push_skipped", **result)
        return result

    ff = git_git(repo, "merge-base", "--is-ancestor", "origin/main", "main")
    if ff.returncode != 0:
        rebased = git_git(repo, "pull", "--rebase", "origin", "main")
        result["rebase_attempted"] = True
        result["rebase_output"] = rebased.stdout.strip()
        if rebased.returncode != 0:
            git_git(repo, "rebase", "--abort")
            result["error"] = "pull --rebase failed"
            push_log_event(ticket_id, "push_failed", **result)
            return result

    env = dict(os.environ)
    env.pop("GIT_INDEX_FILE", None)
    env["LUNI_PUSH_GATE"] = "1"
    env["LUNI_PUSH_REASON"] = f"dispatcher {ticket_id} {timestamp}"
    pushed = git_git(repo, "push", "origin", "main", env=env)

    if pushed.returncode == 0:
        result["pushed"] = True
        result["reason"] = "pushed"
        push_log_event(ticket_id, "push_succeeded", **result)
        return result

    # A push can race a peer after preflight. Rebase once and retry once.
    if not result["rebase_attempted"]:
        rebased = git_git(repo, "pull", "--rebase", "origin", "main")
        result["rebase_attempted"] = True
        result["rebase_output"] = rebased.stdout.strip()
        if rebased.returncode != 0:
            git_git(repo, "rebase", "--abort")
        elif rebased.returncode == 0:
            pushed = git_git(repo, "push", "origin", "main", env=env)
            if pushed.returncode == 0:
                result["pushed"] = True
                result["reason"] = "pushed after rebase"
                push_log_event(ticket_id, "push_succeeded", **result)
                return result

    result["error"] = pushed.stdout.strip()
    push_log_event(ticket_id, "push_failed", **result)
    return result


# Public naming aliases for tests and dispatcher callers.
auto_push_done_ticket = git_push_done_ticket
push_done_ticket = git_push_done_ticket
auto_push = git_push_done_ticket


def set_ticket_note(ticket_id: str, note: str) -> None:
    def modify(ticket, _plan):
        ticket["note"] = note
    update_ticket(ticket_id, modify)


def set_ticket_status_note(ticket_id: str, status: str, note: str) -> None:
    def modify(ticket, _plan):
        ticket["status"] = status
        ticket["note"] = note
    update_ticket(ticket_id, modify)


def merge_in_conflict(repo: Path) -> bool:
    unmerged = git_git(repo, "ls-files", "-u")
    return unmerged.returncode == 0 and bool(unmerged.stdout.strip())


def merge_ticket_done(ticket: dict) -> dict:
    """Merge a ticket branch through a detached worktree, preserving main's foreign index state."""
    ticket_id = ticket["id"]
    branch = f"tkt/{ticket_id}"
    worktree = ticket_worktree(ticket)
    main = find_main_checkout(ROOT)

    if not worktree.exists():
        set_ticket_status_note(ticket_id, "hold-rework", "worktree-missing")
        return {"ticket": ticket_id, "merged": False,
                "reason": "worktree-missing"}

    fetched = git_git(main, "fetch", "origin", "--prune")

    branch_ref = git_git(main, "rev-parse", "--verify", f"refs/heads/{branch}")
    if branch_ref.returncode != 0:
        branch_ref = git_git(main, "rev-parse", "--verify", f"refs/remotes/origin/{branch}")
    if branch_ref.returncode != 0:
        reason = "fetch-failed" if fetched.returncode != 0 else "branch-missing"
        set_ticket_status_note(ticket_id, "hold-rework", reason)
        return {"ticket": ticket_id, "merged": False,
                "reason": reason, "error": branch_ref.stdout.strip()}

    symbolic = git_git(main, "symbolic-ref", "--short", "HEAD")
    if symbolic.returncode != 0 or symbolic.stdout.strip() != "main":
        set_ticket_status_note(ticket_id, "hold-rework", "main-checkout-required")
        return {"ticket": ticket_id, "merged": False,
                "reason": "main-checkout-required", "error": symbolic.stdout.strip()}

    branch_sha = branch_ref.stdout.strip()
    main_sha = git_git(main, "rev-parse", "--verify", "refs/heads/main").stdout.strip()

    if worktree.exists():
        wt_branch = git_git(worktree, "symbolic-ref", "--short", "HEAD")
        if wt_branch.returncode != 0 or wt_branch.stdout.strip() != branch:
            set_ticket_status_note(ticket_id, "hold-rework", "worktree-branch-mismatch")
            return {"ticket": ticket_id, "merged": False,
                    "reason": "worktree-branch-mismatch"}

    already_merged = git_git(main, "merge-base", "--is-ancestor", branch_sha, "main")
    if already_merged.returncode == 0:
        if worktree.exists():
            clean = git_git(worktree, "status", "--porcelain=v1")
            if clean.returncode == 0 and not clean.stdout.strip():
                removed = git_git(main, "worktree", "remove", "--force", str(worktree))
                if removed.returncode != 0:
                    set_ticket_status_note(ticket_id, "hold-rework", "worktree-remove-failed")
                    return {"ticket": ticket_id, "merged": False,
                            "reason": "worktree-remove-failed", "error": removed.stdout.strip()}
        return {"ticket": ticket_id, "merged": True,
                "merge_sha": main_sha, "reason": "already-merged"}

    merge_base = git_git(main, "merge-base", "main", branch_sha)
    if merge_base.returncode != 0:
        set_ticket_status_note(ticket_id, "hold-rework", "merge-conflict")
        return {"ticket": ticket_id, "merged": False,
                "reason": "merge-conflict", "error": merge_base.stdout.strip()}

    WORKTREES_ROOT.mkdir(parents=True, exist_ok=True)
    temp_name = tempfile.mkdtemp(prefix=f".merge-{ticket_id}-", dir=str(WORKTREES_ROOT))
    temp_path = Path(temp_name)
    temp_path.rmdir()

    try:
        added = git_git(main, "worktree", "add", "--detach", str(temp_path), main_sha)
        if added.returncode != 0:
            set_ticket_status_note(ticket_id, "hold-rework", "merge-worktree-failed")
            return {"ticket": ticket_id, "merged": False,
                    "reason": "merge-worktree-failed", "error": added.stdout.strip()}

        merged = git_git(temp_path, "merge", "--no-ff", "--no-commit", branch_sha)
        if merged.returncode != 0:
            was_conflict = merge_in_conflict(temp_path)
            git_git(temp_path, "merge", "--abort")
            git_git(main, "worktree", "remove", "--force", str(temp_path))
            note = "merge-conflict" if was_conflict else "merge-failed"
            set_ticket_status_note(ticket_id, "hold-rework", note)
            return {"ticket": ticket_id, "merged": False,
                    "reason": note, "error": merged.stdout.strip()}

        commit_message = f"Merge ticket {ticket_id}: {branch}"
        committed = git_git(
            temp_path,
            "-c", "user.name=Thomas Denk",
            "-c", "user.email=thomas.denk@siemens.com",
            "commit", "--no-verify", "-m", commit_message,
            "-m", "Co-authored-by: github-copilot/mai-code-2-flash",
        )
        if committed.returncode != 0:
            git_git(temp_path, "merge", "--abort")
            git_git(main, "worktree", "remove", "--force", str(temp_path))
            set_ticket_status_note(ticket_id, "hold-rework", "merge-commit-failed")
            return {"ticket": ticket_id, "merged": False,
                    "reason": "merge-commit-failed", "error": committed.stdout.strip()}

        merge_sha = git_git(temp_path, "rev-parse", "--verify", "HEAD").stdout.strip()
        removed = git_git(main, "worktree", "remove", "--force", str(temp_path))
        if removed.returncode != 0:
            set_ticket_status_note(ticket_id, "hold-rework", "merge-worktree-remove-failed")
            return {"ticket": ticket_id, "merged": False,
                    "reason": "merge-worktree-remove-failed", "error": removed.stdout.strip()}

        read_tree = git_git(main, "read-tree", "-m", "-u", main_sha, merge_sha)
        if read_tree.returncode != 0:
            set_ticket_status_note(ticket_id, "hold-rework", "main-index-update-failed")
            return {"ticket": ticket_id, "merged": False,
                    "reason": "main-index-update-failed", "error": read_tree.stdout.strip()}

        update_ref = git_git(main, "update-ref", "refs/heads/main", merge_sha, main_sha)
        if update_ref.returncode != 0:
            set_ticket_status_note(ticket_id, "hold-rework", "main-ref-update-failed")
            return {"ticket": ticket_id, "merged": False,
                    "reason": "main-ref-update-failed", "error": update_ref.stdout.strip()}

    finally:
        if temp_path.exists():
            git_git(main, "worktree", "remove", "--force", str(temp_path))

    if worktree.exists():
        clean = git_git(worktree, "status", "--porcelain=v1")
        if clean.returncode == 0 and not clean.stdout.strip():
            removed = git_git(main, "worktree", "remove", "--force", str(worktree))
            if removed.returncode != 0:
                set_ticket_status_note(ticket_id, "hold-rework", "worktree-remove-failed")
                return {"ticket": ticket_id, "merged": False,
                        "merge_sha": merge_sha,
                        "reason": "worktree-remove-failed",
                        "error": removed.stdout.strip()}
    return {"ticket": ticket_id, "merged": True,
            "merge_sha": merge_sha}


def finish_done(ticket: dict) -> str:
    ticket_id = ticket["id"]
    retry_model = ticket.get("_retry_model")
    retry_phase = ticket.get("_retry_phase")
    clear_ticket_retry(ticket_id)
    set_status(ticket_id, "done")
    review_result = (run_reviewer(ticket, model_override=retry_model)
                     if retry_phase == "review" and retry_model
                     else run_reviewer(ticket)) or {}

    if review_result.get("infra", False):
        schedule_infra_retry(ticket_id, model=review_result.get("model"), phase="review")
        set_status(ticket_id, "todo")
        render()
        return "infra"

    reviewer_failed = (
        ticket.get("reviewer", "none") != "none" and
        (review_result.get("returncode", 1) != 0 or
         review_result.get("status") not in ("pass", "approved") or
         not review_result.get("written", False))
    )
    if reviewer_failed:
        clear_ticket_retry(ticket_id)
        infra_log_event(ticket_id, "review_failed_done_not_pushed",
                        review=review_result)
        set_status(ticket_id, "hold-rework")
        render()
        return "hold-rework"

    render()
    merge_result = merge_ticket_done(ticket)
    infra_log_event(ticket_id, "done_ticket_merge", **merge_result)
    if merge_result.get("merged") is not True:
        set_ticket_status_note(
            ticket_id,
            "hold-rework",
            merge_result.get("reason", "merge-conflict"),
        )
        render()
        return "hold-rework"
    push_result = git_push_done_ticket(ticket_id)
    infra_log_event(ticket_id, "done_ticket_auto_push", **push_result)
    if push_result.get("pushed") is True or push_result.get("reason") == "already current":
        reset_infra_state(resume_paused=True)
        return "done"
    if push_result.get("pushed") is False:
        clear_ticket_retry(ticket_id)
        set_status(ticket_id, "hold-rework")
        render()
        return "hold-rework"
    return "done"


def escalate_task_failure(ticket: dict) -> str:
    ticket_id = ticket["id"]
    plan = load_plan()
    current = next((item for item in plan["tasks"] if item["id"] == ticket_id), {})
    index = int(current.get("_escalation_index", 0))
    chain = yaml.safe_load(MODELS.read_text(encoding="utf-8"))["escalation"]
    if index + 1 < len(chain):
        def advance(item, _plan):
            item["status"] = "todo"
            item["_escalation_index"] = index + 1
            item.pop(INFRA_RETRY_FIELD, None)
            item.pop("_retry_model", None)
            item.pop("_retry_phase", None)
            item.pop("_infra_failures", None)
        update_ticket(ticket_id, advance)
    else:
        set_status(ticket_id, "blocked")
    clear_ticket_retry(ticket_id)
    render()
    return "blocked"


def handle_result(ticket: dict, model: str):
    ticket_id = ticket["id"]

    def classify_attempt(snapshot: dict, rc: int, status: str):
        written = report_written_since(ticket_id, snapshot)
        output = read_latest_attempt_output(ticket_id)
        returncode = read_latest_attempt_returncode(ticket_id)
        if returncode is None:
            returncode = rc
        infra = is_infra_failure(output, returncode, report_written=written)
        return written, infra

    snapshot = report_snapshot(ticket_id)
    rc, status = execute_attempt(ticket, model)
    written, infra = classify_attempt(snapshot, rc, status)

    if infra:
        schedule_infra_retry(ticket_id, model=model, phase="execute")
        render()
        return "infra"

    if status == "done" and written:
        return finish_done(ticket)

    if status == "partial" and written:
        snapshot = report_snapshot(ticket_id)
        rc, status = execute_attempt(ticket, model)
        written, infra = classify_attempt(snapshot, rc, status)
        if infra:
            schedule_infra_retry(ticket_id, model=model, phase="partial_retry")
            render()
            return "infra"
        if status == "done" and written:
            return finish_done(ticket)
        if status == "hold-rework" and written:
            clear_ticket_retry(ticket_id)
            set_status(ticket_id, "hold-rework")
            render()
            return "hold-rework"
        if status in ("blocked", "partial") and written:
            return escalate_task_failure(ticket)
        # A rerun with no written task report is neither infra nor task escalation.
        clear_ticket_retry(ticket_id)
        set_status(ticket_id, "todo")
        infra_log_event(ticket_id, "no_task_report_after_partial_retry",
                        returncode=rc, status=status)
        render()
        return "no-report"

    if status == "blocked" and written:
        return escalate_task_failure(ticket)

    if status == "hold-rework" and written:
        clear_ticket_retry(ticket_id)
        set_status(ticket_id, "hold-rework")
        render()
        return "hold-rework"

    # Missing reports, unchanged reports and unrecognized report text do not
    # advance the model escalation chain.
    clear_ticket_retry(ticket_id)
    set_status(ticket_id, "todo")
    infra_log_event(ticket_id, "no_task_failure_report",
                    returncode=rc, status=status)
    render()
    return "no-report"


def run_claimed_ticket(ticket: dict, model_override: str | None = None):
    render()
    data = yaml.safe_load(MODELS.read_text(encoding="utf-8"))
    plan = load_plan()
    current = next((t for t in plan["tasks"] if t["id"] == ticket["id"]), ticket)
    index = int(current.get("_escalation_index", 0))
    retry_model = current.get("_retry_model")
    retry_phase = current.get("_retry_phase")
    if retry_model:
        model = retry_model
        if retry_phase == "review":
            retry_ticket = dict(current)
            retry_ticket["_retry_model"] = retry_model
            retry_ticket["_retry_phase"] = "review"
            return finish_done(retry_ticket)
        if retry_phase == "partial_retry":
            snapshot = report_snapshot(ticket["id"])
            rc, status = execute_attempt(current, model)
            written, infra = (report_written_since(ticket["id"], snapshot),
                              is_infra_failure(read_latest_attempt_output(ticket["id"]),
                                               read_latest_attempt_returncode(ticket["id"]),
                                               report_written=report_written_since(ticket["id"], snapshot)))
            if infra:
                schedule_infra_retry(ticket["id"], model=model, phase="partial_retry")
                render()
                return "infra"
            clear_ticket_retry(ticket["id"])
            if status == "done" and written:
                return finish_done(current)
            if status == "hold-rework" and written:
                set_status(ticket["id"], "hold-rework")
                render()
                return "hold-rework"
            if status in ("blocked", "partial") and written:
                return escalate_task_failure(current)
            set_status(ticket["id"], "todo")
            render()
            return "no-report"
    elif model_override:
        model = model_override
    elif index == 0:
        model = ticket_model(current, data)
    else:
        model = escalation_model(current, index)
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
            print(" ".join(shlex.quote(x) for x in build_command(ticket, model, dry_run=True)))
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
