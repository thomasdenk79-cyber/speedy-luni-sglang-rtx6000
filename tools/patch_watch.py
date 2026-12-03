#!/usr/bin/env python3
"""Read-only W2/W3 patch discovery and proposed-ticket append automation."""

from __future__ import annotations

import argparse
import datetime as dt
import fcntl
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PLAN = ROOT / "tasks" / "plan.yaml"
STATE = ROOT / "tasks" / "patch-watch-state.yaml"
WATCH_DIR = ROOT / "docs" / "patch-watch"
ENGINE_REPO = Path(
    os.environ.get("SPEEDY_ENGINE_REPO", "/srv/community-repos/speedy-sglang")
)

KEYWORDS = (
    "sm120",
    "blackwell",
    "nvfp4",
    "fp4",
    "qwen3.8",
    "flash-next",
    "qsa",
    "mtp",
    "nextn",
    "eagle",
    "hicache",
    "nixl",
    "mamba",
    "gdn",
    "cake",
    "ple",
    "csf",
    "moe",
    "kv cache",
    "kv-cache",
    "draft vocab",
    "speculative",
    "flashinfer",
    "triton",
    "cutlass",
    "cuda graph",
)

REMOTES = (
    "upstream",
    "donor",
    "pennyroyal",
    "hyperburst",
    "lesilva",
    "hyudryu",
    "vllm",
)

COMMIT_URLS = {
    "upstream": "https://github.com/sgl-project/sglang/commit/{sha}",
    "donor": "https://github.com/aiueo52/sglang-rtxpro6000/commit/{sha}",
    "pennyroyal": "https://github.com/jpezzulli/sglang-rtxpro6000/commit/{sha}",
    "hyperburst": "https://github.com/aiueo52/hyperburst-rtxpro6000/commit/{sha}",
    "lesilva": "https://github.com/Lesilva/qwen38-flashnext-nvfp4-kv/commit/{sha}",
    "hyudryu": "https://github.com/hyudryu/Qwen3.8-Flash-Next-FP4-1xRTXPro6000/commit/{sha}",
    "vllm": "https://github.com/vllm-project/vllm/commit/{sha}",
}

GITHUB_API_REPOS = (
    "sgl-project/sglang",
    "flashinfer-ai/flashinfer",
    "triton-lang/triton",
    "vllm-project/vllm",
)


def utc_today() -> dt.date:
    return dt.datetime.now(dt.UTC).date()


def date_iso(value: dt.date) -> str:
    return value.isoformat()


def parse_iso_date(value: str) -> dt.date:
    return dt.datetime.fromisoformat(value).date()


def slug(value: str, limit: int = 52) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return value[:limit].rstrip("-")


def load_yaml(path: Path, default):
    if not path.exists():
        return default
    return yaml.safe_load(path.read_text(encoding="utf-8") or "{}") or default


def save_yaml(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    os.replace(tmp, path)


def load_state() -> dict:
    default = {
        "schema": 1,
        "last_run": None,
        "next_due": None,
        "seen": {},
        "last_candidates": [],
        "last_errors": [],
    }
    state = load_yaml(STATE, default)
    state.setdefault("schema", 1)
    state.setdefault("seen", {})
    state.setdefault("last_candidates", [])
    state.setdefault("last_errors", [])
    return state


def latest_watch_date() -> dt.date:
    dates = []
    if WATCH_DIR.exists():
        for path in WATCH_DIR.glob("*.md"):
            match = re.search(r"(20[0-9]{2}-[0-9]{2}-[0-9]{2})", path.name)
            if match:
                try:
                    dates.append(parse_iso_date(match.group(1)))
                except ValueError:
                    pass
    if dates:
        return max(dates)
    return dt.date(2026, 11, 20)


def candidate_key(candidate: dict) -> str:
    if candidate.get("watch_key"):
        return str(candidate["watch_key"])
    sha = candidate.get("sha")
    if sha:
        return f"git:{sha.lower()}"
    url = candidate.get("url")
    if url:
        return f"url:{url.rstrip('/')}"
    return f"title:{slug(str(candidate.get('title', '')))}"


def candidate_seen(candidate: dict, seen: set[str]) -> bool:
    key = candidate.get("key") or candidate_key(candidate)
    if key in seen:
        return True
    sha = str(candidate.get("sha") or "")
    if sha:
        sha = sha.lower()
        if any(
            isinstance(item, str)
            and item.startswith("git:")
            and sha.startswith(item[4:].lower())
            for item in seen
        ):
            return True
    url = str(candidate.get("url") or "").rstrip("/.,")
    return bool(url and f"url:{url}" in seen)


def seed_seen(state: dict) -> set[str]:
    seen = set()
    raw_seen = state.get("seen", {})
    if isinstance(raw_seen, (dict, list)):
        seen.update(str(key) for key in raw_seen)

    if PLAN.exists():
        plan = load_yaml(PLAN, {"tasks": []})
        for ticket in plan.get("tasks", []):
            key = ticket.get("watch_key")
            if key:
                seen.add(str(key))

    if WATCH_DIR.exists():
        for path in WATCH_DIR.glob("*.md"):
            text = path.read_text(encoding="utf-8", errors="replace")
            for url in re.findall(r"https?://[^\s|)>]+", text):
                url = url.rstrip("/.,")
                seen.add(f"url:{url}")
                pr_match = re.search(r"github\.com/([^/]+)/([^/]+)/pull/(\d+)", url)
                if pr_match:
                    seen.add(
                        f"pr:{pr_match.group(1)}/{pr_match.group(2)}#{pr_match.group(3)}"
                    )
                release_match = re.search(
                    r"github\.com/([^/]+)/([^/]+)/releases/tag/(.+)", url
                )
                if release_match:
                    seen.add(
                        f"release:{release_match.group(1)}/{release_match.group(2)}:{release_match.group(3)}"
                    )
                repo_match = re.search(r"github\.com/([^/]+)/([^/?#]+)(?:[/?#]|$)", url)
                if repo_match and "/commit/" not in url and "/pull/" not in url:
                    seen.add(f"repo:{repo_match.group(1)}/{repo_match.group(2)}")
            for sha in re.findall(
                r"(?<![0-9A-Za-z])[0-9a-f]{7,40}(?![0-9A-Za-z])", text
            ):
                seen.add(f"git:{sha.lower()}")
    return seen


def run_command(args: list[str], timeout: int = 180) -> tuple[int, str, str]:
    env = os.environ.copy()
    env.setdefault("GIT_OPTIONAL_LOCKS", "0")
    proc = subprocess.run(
        args, capture_output=True, text=True, env=env, timeout=timeout, check=False
    )
    return proc.returncode, proc.stdout, proc.stderr


def infer_risk(text: str) -> str:
    text = text.lower()
    if any(
        word in text
        for word in ("mtp", "qsa", "gdn", "mamba", "eagle", "nvfp4 kv", "spec")
    ):
        return "high"
    if any(
        word in text
        for word in ("moe", "hicache", "kernel", "flashinfer", "cutlass", "sparse")
    ):
        return "med/high"
    return "med"


def infer_family(text: str) -> str:
    text = text.lower()
    for family, needles in (
        ("mtp-spec-decode", ("mtp", "eagle", "speculative", "draft")),
        ("qsa-attention", ("qsa", "attention", "xqa")),
        ("kv-cache-nvfp4", ("nvfp4 kv", "kv-cache", "kv cache", "page")),
        ("gdn-linear-attn", ("gdn", "mamba", "linear attention")),
        ("moe-kernels", ("moe", "swi glu", "swiglu", "cutlass")),
        ("loader-startup", ("loader", "checkpoint", "startup", "csf", "ple")),
        ("hicache", ("hicache", "offload", "nixl", "kv offload")),
        ("flashinfer-overlay", ("flashinfer", "triton")),
    ):
        if any(needle in text for needle in needles):
            return family
    return "other"


def why_category(text: str) -> str:
    text = text.lower()
    if any(word in text for word in ("nvfp4", "kv cache", "kv-cache", "cache")):
        return "KV/RAM"
    if any(word in text for word in ("mtp", "eagle", "draft", "spec")):
        return "speed/quality"
    if any(word in text for word in ("startup", "loader", "jit", "compile")):
        return "startup/deps"
    if any(
        word in text for word in ("qsa", "gdn", "moe", "kernel", "triton", "cutlass")
    ):
        return "speed"
    return "comfort/correctness"


def matches_keywords(subject: str, files: list[str]) -> bool:
    haystack = (subject + " " + " ".join(files)).lower()
    return any(keyword in haystack for keyword in KEYWORDS)


def github_json(url: str, timeout: int = 30):
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "speedy-patch-watch/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8")), None
    except (
        urllib.error.HTTPError,
        urllib.error.URLError,
        TimeoutError,
        json.JSONDecodeError,
    ) as exc:
        return None, str(exc)


def discover_git_commits(
    since: dt.date, no_fetch: bool = False
) -> tuple[list[dict], list[str]]:
    candidates = []
    errors = []
    if not ENGINE_REPO.exists():
        return candidates, [f"engine repo missing: {ENGINE_REPO}"]

    if not no_fetch:
        for remote in REMOTES:
            rc, _out, err = run_command(
                ["git", "-C", str(ENGINE_REPO), "fetch", "--prune", remote], timeout=300
            )
            if rc != 0:
                errors.append(f"git fetch {remote}: {err.strip()}")

    for remote in REMOTES:
        rc, out, err = run_command(
            [
                "git",
                "-C",
                str(ENGINE_REPO),
                "for-each-ref",
                "--format=%(refname:short)|%(committerdate:short)|%(objectname:short)",
                f"refs/remotes/{remote}",
            ],
            timeout=60,
        )
        if rc != 0:
            errors.append(f"git refs {remote}: {err.strip()}")
            continue
        refs = []
        for line in out.splitlines():
            parts = line.split("|", 2)
            if len(parts) != 3:
                continue
            ref, date_text, sha = parts
            if ref.endswith("/HEAD"):
                continue
            try:
                ref_date = dt.date.fromisoformat(date_text)
            except ValueError:
                continue
            if ref_date >= since:
                refs.append((ref, sha))

        for ref, _tip in refs[:40]:
            rc, log_out, err = run_command(
                [
                    "git",
                    "-C",
                    str(ENGINE_REPO),
                    "log",
                    "-n",
                    "100",
                    f"--since={since.isoformat()}T00:00:00Z",
                    "--format=%H%x1f%cI%x1f%s",
                    ref,
                ],
                timeout=120,
            )
            if rc != 0:
                errors.append(f"git log {ref}: {err.strip()}")
                continue
            for line in log_out.splitlines():
                parts = line.split("\x1f", 2)
                if len(parts) != 3:
                    continue
                sha, commit_iso, subject = parts
                if subject.lower().startswith("archive ") or subject.lower().startswith(
                    "merge "
                ):
                    continue
                rc_files, files_out, _err = run_command(
                    [
                        "git",
                        "-C",
                        str(ENGINE_REPO),
                        "diff-tree",
                        "--no-commit-id",
                        "--name-only",
                        "-r",
                        sha,
                    ],
                    timeout=60,
                )
                files = files_out.splitlines() if rc_files == 0 else []
                if not matches_keywords(subject, files):
                    continue
                date = commit_iso[:10]
                full_subject = f"{subject}"
                url_template = COMMIT_URLS.get(remote)
                url = url_template.format(sha=sha) if url_template else ""
                subject_lower = subject.lower()
                if remote == "upstream" and any(
                    marker in subject_lower
                    for marker in (
                        "[amd]",
                        "[npu]",
                        "[cpu]",
                        "[xpu]",
                        "[rocm]",
                        "lora:",
                        "deepseek-v4",
                        "minimax_m3",
                        "gemma4",
                    )
                ):
                    continue
                text = f"{subject} {' '.join(files)}"
                candidates.append(
                    {
                        "id": f"{remote}-commit-{sha[:12]}",
                        "key": f"git:{sha.lower()}",
                        "sha": sha,
                        "title": full_subject,
                        "url": url,
                        "source": f"W2 git {ref}",
                        "date": date,
                        "status": "merged/fork commit",
                        "why": why_category(text),
                        "family": infer_family(text),
                        "risk": infer_risk(text),
                        "files": files[:20],
                    }
                )
    return candidates, errors


def discover_github(since: dt.date) -> tuple[list[dict], list[dict], list[str]]:
    w2 = []
    w3 = []
    errors = []

    for repo in GITHUB_API_REPOS:
        pr_url = f"https://api.github.com/repos/{repo}/pulls?state=all&sort=updated&direction=desc&per_page=100"
        pulls, error = github_json(pr_url)
        if error:
            errors.append(f"GitHub PR {repo}: {error}")
        elif isinstance(pulls, list):
            for pull in pulls:
                updated = pull.get("updated_at") or pull.get("created_at") or ""
                try:
                    updated_date = parse_iso_date(updated[:10])
                except (TypeError, ValueError):
                    continue
                if updated_date < since:
                    continue
                title = str(pull.get("title") or "")
                body = str(pull.get("body") or "")
                text = f"{title} {body}"
                if not matches_keywords(title, body.splitlines()):
                    continue
                number = pull.get("number")
                status = (
                    "merged"
                    if pull.get("merged_at")
                    else str(pull.get("state") or "open")
                )
                url = pull.get("html_url") or f"https://github.com/{repo}/pull/{number}"
                w2.append(
                    {
                        "id": f"{repo.replace('/', '-')}-pr-{number}",
                        "key": f"pr:{repo}#{number}",
                        "title": f"{repo} PR #{number}: {title}",
                        "url": url,
                        "source": f"W2 GitHub PR {repo}",
                        "date": updated[:10],
                        "status": status,
                        "why": why_category(text),
                        "family": infer_family(text),
                        "risk": infer_risk(text),
                        "files": [],
                    }
                )

        release_url = f"https://api.github.com/repos/{repo}/releases?per_page=20"
        releases, error = github_json(release_url)
        if error:
            errors.append(f"GitHub releases {repo}: {error}")
        elif isinstance(releases, list):
            for release in releases:
                published = (
                    release.get("published_at") or release.get("created_at") or ""
                )
                try:
                    published_date = parse_iso_date(published[:10])
                except (TypeError, ValueError):
                    continue
                if published_date < since:
                    continue
                name = release.get("name") or release.get("tag_name") or "release"
                url = release.get("html_url") or f"https://github.com/{repo}/releases"
                w2.append(
                    {
                        "id": f"{repo.replace('/', '-')}-release-{release.get('tag_name', 'unknown')}",
                        "key": f"release:{repo}:{release.get('tag_name', '')}",
                        "title": f"{repo} release: {name}",
                        "url": url,
                        "source": f"W2 release {repo}",
                        "date": published[:10],
                        "status": "released",
                        "why": "deps/correctness",
                        "family": "flashinfer-overlay"
                        if "flashinfer" in repo
                        else "other",
                        "risk": "med",
                        "files": [],
                    }
                )

    search_query = urllib.parse.quote(
        f"qwen3.8 sm120 nvfp4 pushed:>={since.isoformat()}"
    )
    search_url = f"https://api.github.com/search/repositories?q={search_query}&sort=updated&order=desc&per_page=50"
    repos, error = github_json(search_url)
    if error:
        errors.append(f"GitHub W3 repository search: {error}")
    elif isinstance(repos, dict):
        for repo in repos.get("items", [])[:25]:
            full_name = repo.get("full_name") or ""
            updated = repo.get("updated_at") or repo.get("pushed_at") or ""
            title = repo.get("description") or repo.get("name") or full_name
            url = repo.get("html_url") or f"https://github.com/{full_name}"
            text = f"{full_name} {title}"
            w3.append(
                {
                    "id": f"repo-{slug(full_name)}",
                    "key": f"repo:{full_name}",
                    "title": f"{full_name}: {title}",
                    "url": url,
                    "source": "W3 internet repository search",
                    "date": updated[:10] if updated else since.isoformat(),
                    "status": "repository update",
                    "why": why_category(text),
                    "family": infer_family(text),
                    "risk": infer_risk(text),
                    "files": [],
                }
            )
    return w2, w3, errors


def unique_candidates(items: list[dict]) -> list[dict]:
    out = []
    keys = set()
    for item in items:
        key = item.get("key") or candidate_key(item)
        if key in keys:
            continue
        keys.add(key)
        out.append(item)
    return out


def rank_candidates(items: list[dict]) -> list[dict]:
    """Rank by fast-Sm120/NVFP4 value, not by API order or repository noise."""

    def score(item: dict) -> int:
        text = " ".join(
            (
                str(item.get("title", "")),
                str(item.get("family", "")),
                " ".join(item.get("files", [])),
            )
        ).lower()
        value = 0
        if item.get("family") in (
            "mtp-spec-decode",
            "qsa-attention",
            "kv-cache-nvfp4",
            "gdn-linear-attn",
            "moe-kernels",
            "hicache",
        ):
            value += 40
        for needle, points in (
            ("nvfp4", 25),
            ("sm120", 25),
            ("qwen3.8", 20),
            ("flash-next", 20),
            ("flashinfer", 12),
            ("cutlass", 12),
            ("triton", 8),
            ("mtp", 10),
            ("eagle", 10),
            ("qsa", 10),
            ("gdn", 8),
            ("moe", 8),
            ("hicache", 8),
            ("kv cache", 8),
            ("kv-cache", 8),
        ):
            if needle in text:
                value += points
        if str(item.get("status", "")).lower() in ("merged", "released"):
            value += 5
        if str(item.get("source", "")).startswith("W3"):
            value -= 15
        return value

    return sorted(
        items,
        key=lambda item: (
            -score(item),
            str(item.get("date", "")),
            str(item.get("id", "")),
        ),
    )


def next_ticket_id(plan: dict) -> int:
    used = set()
    for ticket in plan.get("tasks", []):
        match = re.fullmatch(r"T([0-9]+)", str(ticket.get("id", "")))
        if match:
            used.add(int(match.group(1)))
    number = 96
    while number in used:
        number += 1
    return number


def make_ticket(item: dict, ticket_id: str, run_date: dt.date) -> dict:
    title = str(item["title"])
    url = str(item.get("url") or "")
    family = str(item.get("family") or "other")
    risk = str(item.get("risk") or "med")
    report = f"docs/patch-watch/{run_date.isoformat()}.md"
    goal = (
        f"Evaluate patch-watch candidate {title}. Verify line-level coverage, native-NVFP4 impact, "
        "portability, license and risk; classify KEEP or HOLD-REWORK before any engine change."
    )
    return {
        "id": ticket_id,
        "title": f"Patch watch proposal: {title[:100]}",
        "phase": "P9",
        "status": "todo",
        "proposed": True,
        "candidate_status": "proposed",
        "watch_key": item["key"],
        "watch_source": item["source"],
        "discovered": run_date.isoformat(),
        "watch_url": url,
        "watch_family": family,
        "watch_risk": risk,
        "goal": goal,
        "steps": [
            f"Read {report} and the source {url or 'without an external URL'}.",
            "Check line-level coverage against the current upstream/nightly and active family branches.",
            "Run only static or isolated CPU checks; do not apply or benchmark blindly.",
            "Record KEEP or HOLD-REWORK per concept W2, with an explicit missing piece if neutral/negative.",
        ],
        "accept": [
            "dated watch report contains source, family, native-NVFP4 impact and risk",
            "no engine branch, worktree or GPU state is changed",
            "verdict is KEEP or HOLD-REWORK and is not silently dropped",
        ],
        "tests": ["L0"],
        "gpu": False,
        "outputs": [report],
    }


def append_tickets(plan_path: Path, tickets: list[dict]) -> list[dict]:
    if not tickets:
        return []

    plan_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = plan_path.parent / ".plan.lock"
    with lock_path.open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        plan = load_yaml(plan_path, {"tasks": []})
        existing_keys = {
            str(ticket["watch_key"])
            for ticket in plan.get("tasks", [])
            if ticket.get("watch_key")
        }
        used_ids = {
            int(match.group(1))
            for ticket in plan.get("tasks", [])
            for match in [re.fullmatch(r"T([0-9]+)", str(ticket.get("id", "")))]
            if match
        }
        number = 96
        to_add = []
        for ticket in tickets:
            key = str(ticket["watch_key"])
            if key in existing_keys:
                continue
            while number in used_ids:
                number += 1
            ticket = dict(ticket)
            ticket["id"] = f"T{number:03d}" if number < 100 else f"T{number}"
            ticket["status"] = "todo"
            ticket["candidate_status"] = "proposed"
            used_ids.add(number)
            number += 1
            existing_keys.add(key)
            to_add.append(ticket)

        if not to_add:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
            return []

        plan.setdefault("tasks", []).extend(to_add)
        tmp = plan_path.with_suffix(".yaml.tmp")
        tmp.write_text(
            yaml.safe_dump(plan, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        os.replace(tmp, plan_path)
        fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
    return to_add


def render_ticket(ticket: dict) -> str:
    def bullet(values):
        values = values or []
        return "\n".join(f"- {value}" for value in values) if values else "- none"

    def numbered(values):
        values = values or []
        return (
            "\n".join(f"{index}. {value}" for index, value in enumerate(values, 1))
            if values
            else "1. (see goal)"
        )

    return f"""# {ticket["id"]} - {ticket["title"]}

| Field | Value |
|---|---|
| Phase | {ticket.get("phase", "P9")} |
| Status | {ticket.get("status", "todo")} |
| Proposed | {str(ticket.get("candidate_status") == "proposed").lower()} |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | none |
| Depends | none |
| GPU | {str(ticket.get("gpu", False)).lower()} |
| Serves | P9 |
| Tests | {", ".join(ticket.get("tests", ["L0"]))} |

## Goal
{ticket["goal"]}

## Prerequisites
- none

## Steps
{numbered(ticket.get("steps", []))}

## Acceptance
{bullet(ticket.get("accept", []))}

## Outputs
{bullet(ticket.get("outputs", []))}

## Escalation
3 genuinely different attempts -> reviewer (cheap) -> opus -> astra/fable (alternating); never drop (W2)

## Common rules
- Read first: `/srv/luni-repos/luni-base/AGENTS.md`, `docs/concept/concept.md` (sections 1, 3, 7, 8).
- Commit identity: `-c user.name="Thomas Denk" -c user.email="thomas.denk@siemens.com"`, trailer `Co-authored-by: <your model>`.
- GPU only under `flock /srv/llm-cache/speedy/gpu.lock`; no GPU work for this watch candidate.
- Report to `tasks/reports/task_{int(ticket["id"][1:]):03d}.md` (format in `tasks/README.md`).
"""


def write_ticket_file(ticket: dict) -> Path:
    number = int(ticket["id"][1:])
    path = ROOT / "tasks" / f"task_{number:03d}.md"
    path.write_text(render_ticket(ticket), encoding="utf-8")
    return path


def report_table(title: str, items: list[dict], cutoff: dt.date) -> str:
    lines = [
        f"# {title}",
        "",
        f"Generated by `tools/patch_watch.py` for cutoff `{cutoff.isoformat()}`.",
        "Read-only discovery: no engine branch, worktree or GPU state is changed.",
        "",
        "| id | source | date | status | WHY | touched files | family | risk | URL |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    if not items:
        lines.append("| none | - | - | no new item | - | - | - | - | - |")
    else:
        for item in items:
            files = ", ".join(item.get("files", [])[:5]) or "-"
            lines.append(
                f"| {item['id']} | {item['source']} | {item['date']} | {item['status']} | "
                f"{item['why']} | {files} | {item['family']} | {item['risk']} | {item['url']} |"
            )
    lines += [
        "",
        "## Rule",
        "",
        "Candidates are proposed only. Under concept W2, neutral or negative results become `HOLD-REWORK`",
        "with an explicit missing piece; only a concept conflict or unfixable correctness finding is dropped.",
        "",
    ]
    return "\n".join(lines)


def merge_report(
    path: Path, title: str, items: list[dict], cutoff: dt.date, run_date: dt.date
) -> None:
    if not items:
        if not path.exists():
            path.write_text(report_table(title, [], cutoff), encoding="utf-8")
        return
    if not path.exists():
        path.write_text(report_table(title, items, cutoff), encoding="utf-8")
        return
    existing = path.read_text(encoding="utf-8")
    marker = f"## New items: {run_date.isoformat()}"
    if marker not in existing:
        existing = existing.rstrip() + "\n\n" + marker + "\n\n"
    table = report_table(title, items, cutoff)
    section = table.split("\n## Rule", 1)[0]
    section = re.sub(
        r"^# .*\n\nGenerated by .*\nRead-only discovery:.*\n",
        "",
        section,
        flags=re.MULTILINE,
    )
    path.write_text(
        existing.rstrip() + "\n\n" + section.strip() + "\n", encoding="utf-8"
    )


def write_reports(
    run_date: dt.date, cutoff: dt.date, w2: list[dict], w3: list[dict]
) -> tuple[Path, Path]:
    WATCH_DIR.mkdir(parents=True, exist_ok=True)
    w2_path = WATCH_DIR / f"{run_date.isoformat()}.md"
    w3_path = WATCH_DIR / f"{run_date.isoformat()}-internet.md"
    merge_report(w2_path, "Patch Watch " + run_date.isoformat(), w2, cutoff, run_date)
    merge_report(
        w3_path, "Internet Patch Watch " + run_date.isoformat(), w3, cutoff, run_date
    )
    return w2_path, w3_path


def due(state: dict, run_date: dt.date) -> bool:
    next_due = state.get("next_due")
    if not next_due:
        return True
    try:
        return run_date >= parse_iso_date(str(next_due))
    except ValueError:
        return True


def run_watch(
    run_date: dt.date, cutoff: dt.date, apply: bool, no_fetch: bool, max_candidates: int
) -> dict:
    state = load_state()
    seen = seed_seen(state)

    w2_git, git_errors = discover_git_commits(cutoff, no_fetch=no_fetch)
    w2_github, w3, api_errors = discover_github(cutoff)
    w2 = rank_candidates(unique_candidates(w2_git + w2_github))
    w3 = rank_candidates(unique_candidates(w3))

    new_w2 = [item for item in w2 if not candidate_seen(item, seen)]
    new_w3 = [item for item in w3 if not candidate_seen(item, seen)]

    new_w2 = new_w2[:max_candidates]
    new_w3 = new_w3[:max_candidates]

    result = {
        "date": run_date.isoformat(),
        "cutoff": cutoff.isoformat(),
        "new_w2": len(new_w2),
        "new_w3": len(new_w3),
        "errors": git_errors + api_errors,
        "added": [],
        "reports": [],
        "apply": apply,
    }

    if apply:
        w2_report, w3_report = write_reports(run_date, cutoff, new_w2, new_w3)
        result["reports"] = [str(w2_report), str(w3_report)]

        plan = load_yaml(PLAN, {"tasks": []})
        number = next_ticket_id(plan)
        tickets = []
        for item in new_w2 + new_w3:
            key = item["key"]
            if key in seen:
                continue
            ticket = make_ticket(
                item, f"T{number:03d}" if number < 100 else f"T{number}", run_date
            )
            number += 1
            tickets.append(ticket)

        added = append_tickets(PLAN, tickets)
        if added:
            rc, out, err = run_command(
                [sys.executable, str(ROOT / "tools" / "gen_tasks.py")], timeout=120
            )
            if rc != 0:
                result["errors"].append(f"ticket render: {err.strip() or out.strip()}")
        result["added"] = [ticket["id"] for ticket in added]

        seen_keys = set(seen)
        seen_keys.update(item["key"] for item in new_w2)
        seen_keys.update(item["key"] for item in new_w3)
        seen_data = {
            key: {
                "date": run_date.isoformat(),
                "source": next(
                    (
                        item["source"]
                        for item in (new_w2 + new_w3)
                        if item["key"] == key
                    ),
                    "patch-watch",
                ),
            }
            for key in sorted(seen_keys)
        }
        state["schema"] = 1
        state["last_run"] = run_date.isoformat()
        state["next_due"] = (run_date + dt.timedelta(days=2)).isoformat()
        state["seen"] = seen_data
        state["last_candidates"] = result["added"]
        state["last_errors"] = result["errors"]
        save_yaml(STATE, state)

    return result


def print_status(run_date: dt.date) -> int:
    state = load_state()
    print("last_run=" + str(state.get("last_run") or "never"))
    print("next_due=" + str(state.get("next_due") or "now"))
    print("due=" + ("yes" if due(state, run_date) else "no"))
    print("seen=" + str(len(state.get("seen", {}))))
    print("last_candidates=" + ",".join(state.get("last_candidates", [])))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Speedy W2/W3 patch watch automation")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="show watch schedule and state")

    run = sub.add_parser("run", help="discover new patch-watch items")
    run.add_argument(
        "--apply", action="store_true", help="write reports, state and proposed tickets"
    )
    run.add_argument(
        "--dry-run", action="store_true", help="discover only; do not write files"
    )
    run.add_argument(
        "--offline", action="store_true", help="skip git fetch and GitHub API"
    )
    run.add_argument(
        "--no-fetch", action="store_true", help="use existing git refs without fetching"
    )
    run.add_argument("--force", action="store_true", help="run even before next_due")
    run.add_argument("--date", help="override UTC run date YYYY-MM-DD")
    run.add_argument("--since", help="override discovery cutoff YYYY-MM-DD")
    run.add_argument("--engine-repo", help="override engine repository path")
    run.add_argument("--max-candidates", type=int, default=25)

    args = parser.parse_args()
    run_date = (
        parse_iso_date(args.date)
        if hasattr(args, "date") and args.date
        else utc_today()
    )

    if args.command == "status":
        return print_status(run_date)

    if args.engine_repo:
        global ENGINE_REPO
        ENGINE_REPO = Path(args.engine_repo)

    state = load_state()
    if not args.force and not due(state, run_date):
        print(
            json.dumps(
                {
                    "date": run_date.isoformat(),
                    "skipped": True,
                    "reason": "next_due",
                    "next_due": state.get("next_due"),
                },
                sort_keys=True,
            )
        )
        return 0

    cutoff = parse_iso_date(args.since) if args.since else latest_watch_date()
    apply = args.apply and not args.dry_run
    no_fetch = args.offline or args.no_fetch

    if args.offline:
        git_errors = ["offline mode: git discovery skipped"]
        api_errors = ["offline mode: GitHub discovery skipped"]
        state = load_state()
        result = {
            "date": run_date.isoformat(),
            "cutoff": cutoff.isoformat(),
            "new_w2": 0,
            "new_w3": 0,
            "errors": git_errors + api_errors,
            "added": [],
            "reports": [],
            "apply": apply,
        }
        if apply:
            w2_report, w3_report = write_reports(run_date, cutoff, [], [])
            result["reports"] = [str(w2_report), str(w3_report)]
            state["schema"] = 1
            state["last_run"] = run_date.isoformat()
            state["next_due"] = (run_date + dt.timedelta(days=2)).isoformat()
            state["seen"] = state.get("seen", {})
            state["last_candidates"] = []
            state["last_errors"] = result["errors"]
            save_yaml(STATE, state)
    else:
        result = run_watch(run_date, cutoff, apply, no_fetch, args.max_candidates)

    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
