# T130 - Freeze identities and split U1 into families

| Field | Value |
|---|---|
| Phase | P3 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | none |
| GPU | False |
| Serves | - |
| Tests | L2 |

## Goal
Pin T1/upstream/checkpoint/image/driver; preserve dirty F05-F08 and U1-sm120 deltas as commits on wip branches; map every U1 hunk to a QFN family (patches/families.yaml); designate the T2 integration parent without resetting shared refs. Source: docs/reviews-2026-12-04/astra-review.md

## Prerequisites
- none

## Steps
1. Follow docs/reviews-2026-12-04/astra-review.md corrected DAG step for this item.
2. Gates: AGENTS.md "Engine quality gates"; bench-run --expect-sha; patches/families.yaml entry; no DROP except correctness/concept.

## Acceptance
- Each U1 commit and dirty hunk listed in families.yaml with family id
- diagnostic commits marked drop_from_landing
- dirty worktrees committed to wip/* and pushed

## Outputs
- patches/families.yaml
- tasks/reports/

## Escalation
3 genuinely different attempts -> reviewer (cheap) -> opus -> astra/fable (alternating); never drop (W2)

## Common rules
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
- Report to `tasks/reports/task_130.md` (format in `tasks/README.md`).
