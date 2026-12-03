# T011 - Launch profiles - dev-bench (no bottlenecks at C12) first, prod (KV >= 1.2 M) later

| Field | Value |
|---|---|
| Phase | P1 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | T010 |
| GPU | True |
| Serves | G4, G6, R6, R7 |
| Tests | L2 |

## Goal
Owner rule 2026-12-03: measure without artificial bottlenecks. Deliver bench/profiles/dev-bench.env for container/run.sh: max-running 12, decode graphs 1..12, Mamba slots so that 12 requests are admitted without slot waits (find the slot policy - about 5 slots per request with mamba-radix extra_buffer - and whether a cheaper strategy is fine for benchmarks), KV large enough for BetterBench prompts at C12 with zero evictions/retractions; verify with a C12 run (server log - no retract, no slot wait, no queue). Then explain the VRAM budget (weights vs Mamba vs KV vs graphs) and draft bench/profiles/prod.env (KV >= 1.2 M) as a later step.

## Prerequisites
- none

## Steps
1. {'From the boot log and torch.cuda.memory_stats after load, attribute memory to': 'expert packed weights, expert block scales (CSF expanded?), dense FP8/BF16, embed/lm_head, MTP (incl. MTP embed table copy 1.18 GB), PLE device parts, workspaces.'}
2. Verify the CSF hypothesis - expanded scales ~7.5 GiB - by reading nvfp4_csf.decode path and measuring.
3. Try in this order, one at a time, record KV tokens and free memory - DISPLAY_RESERVE_GB 4.2 -> 2.0 -> 1.0 (P16 GPU drives no display), SGLANG_MTP_EMBED_TABLE=0, mem fraction sweep 0.92-0.96 with prefill CUDA-graph cap, Mamba 48 vs 32.
4. Write bench/VRAM-BUDGET-FP4LOCAL.md with a table (item, GB, removable?, how).

## Acceptance
- C12 run with 12 concurrent running requests, zero retractions/evictions/slot waits in the log
- dev-bench.env committed
- VRAM budget table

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
- Report to `tasks/reports/task_011.md` (format in `tasks/README.md`).
