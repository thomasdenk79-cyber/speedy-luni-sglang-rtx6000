# T133 - Wide-M dense: replace 10b8195 GEMV loop (QFN-U1-DENSE-WIDE)

| Field | Value |
|---|---|
| Phase | P3 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | T132 |
| GPU | yes |
| Serves | - |
| Tests | L2 |

## Goal
Microbench GEMV-loop vs bounded-scratch dequant+mm vs native P0.2c MIN-M large-M kernel at M=16/32/1024/8192, both apply() and apply_into_split(); keep skinny GEMV for decode; land the fastest native-compatible path. Source: docs/reviews-2026-12-04/astra-review.md

## Prerequisites
- none

## Steps
1. Follow docs/reviews-2026-12-04/astra-review.md corrected DAG step for this item.
2. Gates: AGENTS.md "Engine quality gates"; bench-run --expect-sha; patches/families.yaml entry; no DROP except correctness/concept.

## Acceptance
- numerics vs reference at all M
- 8-64K prefill TTFT not worse than pre-10b8195
- ABBA vs parent same image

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
- Report to `tasks/reports/task_133.md` (format in `tasks/README.md`).
