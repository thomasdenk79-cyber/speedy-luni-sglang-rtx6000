# T101 - Patch watch proposal: [37/88] [sglang-miles] Quantized weight-update fixes: Qwen3.5 draft KV budget, UE8M0 partial blocks,

| Field | Value |
|---|---|
| Phase | P9 |
| Status | todo |
| Proposed | true |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | none |
| Depends | none |
| GPU | False |
| Serves | - |
| Tests | L0 |

## Goal
Evaluate patch-watch candidate [37/88] [sglang-miles] Quantized weight-update fixes: Qwen3.5 draft KV budget, UE8M0 partial blocks, mxfp8 fused indexer, NVFP4 input scales (#43251). Verify line-level coverage, native-NVFP4 impact, portability, license and risk; classify KEEP or HOLD-REWORK before any engine change.

## Prerequisites
- none

## Steps
1. Read docs/patch-watch/2026-12-03.md and the source https://github.com/sgl-project/sglang/commit/7b392dae18189ff5a7af65d816faea7a7c952441.
2. Check line-level coverage against the current upstream/nightly and active family branches.
3. Run only static or isolated CPU checks; do not apply or benchmark blindly.
4. Record KEEP or HOLD-REWORK per concept W2, with an explicit missing piece if neutral/negative.

## Acceptance
- dated watch report contains source, family, native-NVFP4 impact and risk
- no engine branch, worktree or GPU state is changed
- verdict is KEEP or HOLD-REWORK and is not silently dropped

## Outputs
- docs/patch-watch/2026-12-03.md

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
- Report to `tasks/reports/task_101.md` (format in `tasks/README.md`).
