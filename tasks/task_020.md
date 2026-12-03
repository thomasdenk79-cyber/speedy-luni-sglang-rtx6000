# T020 - NVFP4 data-path audit of the donor (every conversion)

| Field | Value |
|---|---|
| Phase | P2 |
| Status | done |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | opus |
| Depends | none |
| GPU | no |
| Serves | R6, R7, W1 |
| Tests | L0 |

## Goal
A complete list of every place where NVFP4/FP8 data is converted, copied or expanded on load or at runtime in the donor engine with FP4-Local.

## Prerequisites
- none

## Steps
1. Trace load path (loader, modelopt_quant, nvfp4_csf, qwen4_exp*, moe runners) and runtime path (QSA, Cake, GDN, MoE, GEMV, MTP, sampling).
2. For each conversion - file:line, from->to format, when (load/step), size (GB) or time (us/step from Q20-style profile), required by hardware yes/no, removal idea and source (W2/W3 patch-watch).
3. Write docs/concept/nvfp4-datapath-donor.md.

## Acceptance
- table complete with sizes; reviewed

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
- Report to `tasks/reports/task_020.md` (format in `tasks/README.md`).
