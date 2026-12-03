#!/usr/bin/env python3
"""Render tasks/task_NNN.md from tasks/plan.yaml (single source of truth)."""
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULTS = {
    "status": "todo",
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
- GPU only under `flock /srv/llm-cache/speedy/gpu.lock`; stop `speedy-8001` before taking the lock.
- Never edit `~/orapg-lab-backup/**`. Secrets from `~/.config/workstation-setup/credentials.env`, never printed.
- Report to `tasks/reports/{fname}` (format in `tasks/README.md`).
"""


def bullet(items):
    return "\n".join(f"- {i}" for i in items) if items else "- none"


def numbered(items):
    return "\n".join(f"{n}. {i}" for n, i in enumerate(items, 1)) if items else "1. (see goal)"


def main():
    plan = yaml.safe_load((ROOT / "tasks" / "plan.yaml").read_text())
    ids = set()
    for t in plan["tasks"]:
        t = {**DEFAULTS, **t}
        if t["id"] in ids:
            sys.exit(f"duplicate id {t['id']}")
        ids.add(t["id"])
        fname = f"task_{int(t['id'][1:]):03d}.md"
        text = f"""# {t['id']} - {t['title']}

| Field | Value |
|---|---|
| Phase | {t['phase']} |
| Status | {t['status']} |
| Model | {t['model']} |
| Reviewer | {t['reviewer']} |
| Depends | {', '.join(t['depends']) or 'none'} |
| GPU | {t['gpu']} |
| Serves | {', '.join(t['req']) or '-'} |
| Tests | {', '.join(t['tests'])} |

## Goal
{t['goal'].strip()}

## Prerequisites
{bullet(t['prereq'])}

## Steps
{numbered(t.get('steps', []))}

## Acceptance
{bullet(t.get('accept', []))}

## Outputs
{bullet(t['outputs'])}

## Escalation
{t['escalate']}

{COMMON.format(fname=fname)}"""
        (ROOT / "tasks" / fname).write_text(text)
    missing = [(t["id"], d) for t in plan["tasks"] for d in t.get("depends", []) if d not in ids]
    if missing:
        sys.exit(f"unknown dependencies: {missing}")
    print(f"rendered {len(ids)} tickets")


if __name__ == "__main__":
    main()
