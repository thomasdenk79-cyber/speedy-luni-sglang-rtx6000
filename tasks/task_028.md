# T028 - PRIORITY - profile decode and prefill, find the top brakes, SM120 coverage of every kernel

| Field | Value |
|---|---|
| Phase | P1 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | none |
| GPU | yes |
| Serves | R2, R6, G1, G2 |
| Tests | L2 |

## Goal
Ranked list of where time goes per decode step (B=1, 4, 8, 12) and per 8K prefill on the T1 server (FP4-Local), split GPU kernels vs host (scheduler, Python, syncs, launches), with SM120 coverage per kernel; top brakes become the next tickets.

## Prerequisites
- none

## Steps
1. Start the T1 server (container/run.sh, SPEEDY_ENGINE=/srv/community-repos/speedy-wt/A05, best known config) under the GPU lock.
2. nsys profile (or torch profiler with CUDA activities) 50 decode steps at B=1,4,8,12 and one 8K prefill; also py-spy dump of the scheduler process for host time.
3. Report per step - total ms, GPU busy %, host ms (run_batch, metadata, sampling, event syncs), launches, graph replay on/off; per kernel - time share, MMA type from SASS (cuobjdump -sass | grep -c OMMA/QMMA/HMMA), source (upstream/FlashInfer/HB/own), SM120-native yes/no, bytes moved vs 1.8 TB/s.
4. Compare with Q20 (t15, 22.26 ms/step, host 15.69 ms, sync 4.69 ms, MoE persistent 7.90 ms).
5. Write docs/concept/profile-t1-p16.md with a TOP-10 brakes table (ms/step, % share, cause, fix idea, ticket proposal).

## Acceptance
- kernel table covers >= 95 % of step time
- TOP-10 brakes with fix ideas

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
- Report to `tasks/reports/task_028.md` (format in `tasks/README.md`).
