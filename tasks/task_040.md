# T040 - Family plan expansion for T2

| Field | Value |
|---|---|
| Phase | P4 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | opus |
| Depends | T020, T031 |
| GPU | no |
| Serves | - |
| Tests | L0 |

## Goal
Expand each family below into port tickets T1xx in plan.yaml (one ticket per coherent commit group) using hb-family-map.md, patch-watch 2026-12-03*.md and the data-path audits.

## Prerequisites
- none

## Steps
1. For each family - list donor commits, upstream equivalents to take instead, external patches (W2/W3 top lists) and own patches; order by dependency.
2. Add tickets with exact cherry-pick lists, conflict hints and acceptance; keep ids T100-T399.
3. Regenerate tickets (python3 tools/gen_tasks.py); commit.

## Acceptance
- all families F01-F16 have port tickets; dependency graph acyclic

## Outputs
- none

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
- Report to `tasks/reports/task_040.md` (format in `tasks/README.md`).
