# T034 - Accuracy harness v2 - statistically sound

| Field | Value |
|---|---|
| Phase | P0 |
| Status | todo |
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
- GPU: if this ticket was started by tools/dispatch.py as a GPU ticket, the GPU lock is ALREADY held for you -
  do NOT call flock on /srv/llm-cache/speedy/gpu.lock (it deadlocks). Outside the dispatcher use
  `flock -o /srv/llm-cache/speedy/gpu.lock <cmd>`. Stop `speedy-8001` before starting your own server.
- Benchmarks: NEVER measure artificial bottlenecks - use `bench/profiles/dev-bench.env` (max-running 12, graphs 1..12,
  enough Mamba slots, KV for the prompts); runs with slot waits, retractions, evictions or graph misses are invalid
  (`/srv/luni-repos/luni-base/docs/benchmarks.md#ground-rule-no-artificial-bottlenecks`).
- Never edit `~/orapg-lab-backup/**`. Secrets from `~/.config/workstation-setup/credentials.env`, never printed.
- Report to `tasks/reports/task_034.md` (format in `tasks/README.md`).
