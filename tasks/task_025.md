# T025 - CSF expert scales - in-place decode, free the compressed source

| Field | Value |
|---|---|
| Phase | P2 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | T024 |
| GPU | yes |
| Serves | R6, R7, G6 |
| Tests | L0, L1, L2 |

## Goal
Loading FP4-Local leaves exactly one copy of the expert block scales (E4M3, swizzled as the MoE kernel needs) and no retained CSF buffer or transient duplicate larger than one layer.

## Prerequisites
- none

## Steps
1. Read docs/concept/sm120-architecture.md D1 and the corrected audit (T024).
2. Measure peak and steady VRAM of the scale path per layer (torch.cuda.memory_stats around one layer load).
3. Stream per layer - decode CSF directly into the final swizzled parameter storage, free CSF bytes immediately; parallel CPU decode (numpy, AVX2 threads) if faster than GPU.
4. Unit test - bit-exact scales vs current path for 3 layers; record VRAM delta.

## Acceptance
- bit-exact
- no extra retained scale copy
- load time not worse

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
- Report to `tasks/reports/task_025.md` (format in `tasks/README.md`).
