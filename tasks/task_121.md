# T121 - Patch watch proposal: IngeniousIdiocy/pennyroyal-qwen38-flash-optimized: Fastest SM120 inference stack for Qwen3.8-Flash-N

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
Evaluate patch-watch candidate IngeniousIdiocy/pennyroyal-qwen38-flash-optimized: Fastest SM120 inference stack for Qwen3.8-Flash-Next (NVFP4) on a single NVIDIA RTX PRO 6000 Blackwell (96 GB), built on Penny Royal v3.1.7. Verify line-level coverage, native-NVFP4 impact, portability, license and risk; classify KEEP or HOLD-REWORK before any engine change.

## Prerequisites
- none

## Steps
1. Read docs/patch-watch/2026-12-03.md and the source https://github.com/IngeniousIdiocy/pennyroyal-qwen38-flash-optimized.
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
- Report to `tasks/reports/task_121.md` (format in `tasks/README.md`).
