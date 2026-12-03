# T034 - Accuracy harness v2 - statistically sound

| Field | Value |
|---|---|
| Phase | P0 |
| Status | work |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | T003 |
| GPU | yes |
| Serves | G8, W4 |
| Tests | L3 |

## Goal
Review 2026-12-03 (docs/concept/reviews/*): +-4 of 250 is inside the noise. Extend tools/acc-run.sh - gsm8k full 1319, mmlu >= 1000 items, thinking ON and OFF references, paired per-item comparison (McNemar), a long-context test (needle/RULER-style 64K, 128K, 256K), FP8-KV vs NVFP4-KV comparison mode.

## Prerequisites
- none

## Steps
1. Extend the harness and document runtime per mode in bench/ACCURACY.md.
2. Run reference on T1 FP4-Local with FP8 KV and NVFP4 KV.

## Acceptance
- reference numbers with confidence intervals
- NVFP4 KV vs FP8 KV accuracy difference stated with significance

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
- Report to `tasks/reports/task_034.md` (format in `tasks/README.md`).
