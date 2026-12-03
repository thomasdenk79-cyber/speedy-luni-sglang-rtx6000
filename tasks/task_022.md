# T022 - T1 profile ledger - bytes and ms per committed token per component

| Field | Value |
|---|---|
| Phase | P2 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | none |
| Depends | T028, T011 |
| GPU | no |
| Serves | R7, G4, G5, G6 |
| Tests | L0 |

## Goal
Review 2026-12-03 (docs/concept/reviews/*): per-component ledger (dense MXFP8 weights, unique MoE experts, draft chain, lm_head, KV/indexer, host gaps) in bytes and ms per COMMITTED token at B=1,4,8; this is the parity reference for every T2 family gate. tools/budget.py predicts VRAM/KV within 2 %.

## Prerequisites
- none

## Steps
1. tools/budget.py reading safetensors headers
2. config.json
3. flags; docs/concept/budget.md

## Acceptance
- prediction within 2 % of measured KV tokens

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
- Report to `tasks/reports/task_022.md` (format in `tasks/README.md`).
