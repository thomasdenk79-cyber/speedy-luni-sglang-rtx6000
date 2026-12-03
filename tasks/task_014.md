# T014 - Evaluate public H4 MTP head on FP4-Local

| Field | Value |
|---|---|
| Phase | P1 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | T012 |
| GPU | True |
| Serves | R8 |
| Tests | L2 |

## Goal
Decide whether the H4 head (/srv/llm-models/Qwen3.8-Flash-Next-MTP-H4, BF16, base Qwen3.8-Flash-Next) can replace the FP4-Local MTP head and what it gains.

## Prerequisites
- none

## Steps
1. Read USAGE.md and apply_head.py; build an overlay checkpoint dir under /srv/llm-models/Qwen3.8-Flash-Next-FP4-Local-H4 using symlinks for unchanged files (no full copy).
2. Check tensor names/dtypes/shapes vs FP4-Local mtp.*; adapt the loader only if needed (separate commit).
3. Compare accept len and C1 tok/s vs T012 best config.

## Acceptance
- result table; keep as HOLD-REWORK if negative with hypothesis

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
- Report to `tasks/reports/task_014.md` (format in `tasks/README.md`).
