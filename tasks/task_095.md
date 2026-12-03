# T095 - P9 continuous patch watch (every 2 days)

| Field | Value |
|---|---|
| Phase | P9 |
| Status | work |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | none |
| Depends | none |
| GPU | no |
| Serves | - |
| Tests | L0 |

## Goal
Automation that reruns the W2/W3 method for new items only and appends candidates to plan.yaml as todo tickets with status proposed.

## Prerequisites
- none

## Steps
1. (see goal)

## Acceptance
- none

## Outputs
- none

## Escalation
3 genuinely different attempts -> reviewer (cheap) -> opus -> astra/fable (alternating); never drop (W2)

## Common rules
- Read first: `/srv/luni-repos/luni-base/AGENTS.md`, `docs/concept/concept.md` (sections 1, 3, 7, 8).
- Commit identity: `-c user.name="Thomas Denk" -c user.email="thomas.denk@siemens.com"`,
  trailer `Co-authored-by: <your model>`. Push the same day. No `git add -A`, no force push.
- GPU only under `flock /srv/llm-cache/speedy/gpu.lock`; stop `speedy-8001` before taking the lock.
- Never edit `~/orapg-lab-backup/**`. Secrets from `~/.config/workstation-setup/credentials.env`, never printed.
- Report to `tasks/reports/task_095.md` (format in `tasks/README.md`).
