# T132 - R01 memory accounting reconciliation (QFN-R01-MEMACCT)

| Field | Value |
|---|---|
| Phase | P3 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | T130 |
| GPU | yes |
| Serves | - |
| Tests | L2 |

## Goal
Byte ledger: packed KV + scale sidecars, rings, target/draft aliases, Mamba, graphs, per-lane workspace. Reconcile pool_configurator generic FP4 recipe vs QSA allocation recipe; add explicit prefill workspace reserve. No mem-fraction tuning as fix. Source: docs/reviews-2026-12-04/astra-review.md

## Prerequisites
- none

## Steps
1. Follow docs/reviews-2026-12-04/astra-review.md corrected DAG step for this item.
2. Gates: AGENTS.md "Engine quality gates"; bench-run --expect-sha; patches/families.yaml entry; no DROP except correctness/concept.

## Acceptance
- ledger after load/pools/capture/autotune/8K prefill/C12 at 0.91
- 60k prefill without OOM with KV >= 1.2 M
- unit tests for recipe parity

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
- Report to `tasks/reports/task_132.md` (format in `tasks/README.md`).
