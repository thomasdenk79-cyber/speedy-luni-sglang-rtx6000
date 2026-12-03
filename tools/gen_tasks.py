#!/usr/bin/env python3
"""Render tasks/task_NNN.md from tasks/plan.yaml (single source of truth)."""

import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULTS = {
    "status": "todo",
    "proposed": False,
    "model": "github-copilot/mai-code-2-flash (reasoning: max)",
    "reviewer": "none",
    "depends": [],
    "prereq": [],
    "req": [],
    "tests": ["L0"],
    "gpu": "no",
    "escalate": "3 genuinely different attempts -> reviewer (cheap) -> opus -> astra/fable (alternating); never drop (W2)",
    "outputs": [],
}
COMMON = """## Common rules
- Read first: `/srv/luni-repos/luni-base/AGENTS.md`, `docs/concept/concept.md` (sections 1, 3, 7, 8).
- Commit identity: `-c user.name="Thomas Denk" -c user.email="thomas.denk@siemens.com"`,
  trailer `Co-authored-by: <your model>`. Push the same day. No `git add -A`, no force push.
- ONE server, always on 127.0.0.1:30000 (container `speedy-prod`, sgtop watches it). Use it for measurements and
  profiling (`/start_profile`). Restart ONLY if the ticket really needs different server flags (each restart = 6-7 min
  outage for the owner's sgtop). If a ticket needs other flags: restart it on port 30000 with `container/run.sh`, and
  at the end restore production with `bench/profiles/prod.env`. Never leave the GPU without a server on 30000.
- GPU lock: a dispatcher GPU ticket already holds it - do NOT call flock on /srv/llm-cache/speedy/gpu.lock
  yourself (deadlock). Outside the dispatcher use `flock -o /srv/llm-cache/speedy/gpu.lock <cmd>`.
- Benchmarks: NEVER measure artificial bottlenecks - use `bench/profiles/dev-bench.env` (max-running 12, graphs 1..12,
  enough Mamba slots, KV for the prompts); runs with slot waits, retractions, evictions or graph misses are invalid
  (`/srv/luni-repos/luni-base/docs/benchmarks.md#ground-rule-no-artificial-bottlenecks`).
- Never edit `~/orapg-lab-backup/**`. Secrets from `~/.config/workstation-setup/credentials.env`, never printed.
- Report to `tasks/reports/{fname}` (format in `tasks/README.md`).
"""


def bullet(items):
    return "\n".join(f"- {i}" for i in items) if items else "- none"


def numbered(items):
    return (
        "\n".join(f"{n}. {i}" for n, i in enumerate(items, 1))
        if items
        else "1. (see goal)"
    )


def main():
    plan = yaml.safe_load((ROOT / "tasks" / "plan.yaml").read_text())
    ids = set()
    for t in plan["tasks"]:
        t = {**DEFAULTS, **t}
        if t["id"] in ids:
            sys.exit(f"duplicate id {t['id']}")
        ids.add(t["id"])
        fname = f"task_{int(t['id'][1:]):03d}.md"
        proposed_line = (
            "| Proposed | true |\n"
            if t.get("candidate_status") == "proposed" or t.get("proposed") is True
            else ""
        )
        text = f"""# {t["id"]} - {t["title"]}

| Field | Value |
|---|---|
| Phase | {t["phase"]} |
| Status | {t["status"]} |
{proposed_line}| Model | {t["model"]} |
| Reviewer | {t["reviewer"]} |
| Depends | {", ".join(t["depends"]) or "none"} |
| GPU | {t["gpu"]} |
| Serves | {", ".join(t["req"]) or "-"} |
| Tests | {", ".join(t["tests"])} |

## Goal
{t["goal"].strip()}

## Prerequisites
{bullet(t["prereq"])}

## Steps
{numbered(t.get("steps", []))}

## Acceptance
{bullet(t.get("accept", []))}

## Outputs
{bullet(t["outputs"])}

## Escalation
{t["escalate"]}

{COMMON.format(fname=fname)}"""
        (ROOT / "tasks" / fname).write_text(text)
    missing = [
        (t["id"], d)
        for t in plan["tasks"]
        for d in t.get("depends", [])
        if d not in ids
    ]
    if missing:
        sys.exit(f"unknown dependencies: {missing}")
    print(f"rendered {len(ids)} tickets")


if __name__ == "__main__":
    main()
