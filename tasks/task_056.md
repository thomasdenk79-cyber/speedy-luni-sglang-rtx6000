# T056 - F16 family gate runner

| Field | Value |
|---|---|
| Phase | P4 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | none |
| Depends | T016, T032 |
| GPU | no |
| Serves | - |
| Tests | L0 |

## Goal
Reusable gate procedure - ABBA vs T1 at C1-C12 + accuracy; verdict per concept W2 (accept / hold-rework).

## Prerequisites
- none

## Steps
1. tools/gate.sh <family-branch> using T002/T003 harness; writes bench/gates/<family>.md

## Acceptance
- gate run on one family end to end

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
- Report to `tasks/reports/task_056.md` (format in `tasks/README.md`).
