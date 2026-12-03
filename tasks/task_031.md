# T031 - T2 bootable baseline - upstream nightly + our loader family (FP4-Local)

| Field | Value |
|---|---|
| Phase | P3 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | none |
| Depends | T030 |
| GPU | True |
| Serves | R1, R5 |
| Tests | L2 |

## Goal
Review 2026-12-03 (docs/concept/reviews/*): stock upstream cannot load FP4-Local (no CSF, no NVFP4 PLE, no NVFP4 QSA). Build nightly/base + F02 loader family (CSF #46153, NVFP4 PLE #41624, exact pin #48249, language-model-only) and boot FP4-Local with FP8 KV first (NVIDIA-validated), then NVFP4 KV. Record what else is missing.

## Prerequisites
- none

## Steps
1. Use upstream's documented Qwen3.8 Flash-Next command for RTX PRO 6000 (cookbook/presets) adapted to port 30000.
2. Record which of our needs are missing (NVFP4 KV, CSF, PLE NVFP4, language-model-only...).

## Acceptance
- boots or exact missing-feature list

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
- Report to `tasks/reports/task_031.md` (format in `tasks/README.md`).
