# T030 - T2 base worktree + container lock with newest torch/FlashInfer/Triton

| Field | Value |
|---|---|
| Phase | P3 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | none |
| GPU | True |
| Serves | R1, R2 |
| Tests | L0, L1 |

## Goal
Branch nightly/base-YYYYMMDD = upstream/main pin; a second base image speedy-nightly-base with the newest compatible torch cu13x, flashinfer-python (>= 0.7.6, sm120f JIT cache), triton (>= 3.9), sglang-kernel nightly.

## Prerequisites
- none

## Steps
1. git fetch upstream; create nightly/base-<date> at upstream/main; push to origin.
2. Read upstream python/pyproject.toml pins; create container/lock-nightly.txt; build image via container/build.sh variant (do not break the T1 image).
3. prebuild.sh for the T2 worktree; GPU import smoke.

## Acceptance
- image builds; import smoke prints versions; lock committed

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
- Report to `tasks/reports/task_030.md` (format in `tasks/README.md`).
