# T026 - Mixed chunked prefill + decode for the hybrid model - feasibility and design

| Field | Value |
|---|---|
| Phase | P2 |
| Status | done |
| Model | github-copilot/mai-code-2 |
| Reviewer | opus |
| Depends | none |
| GPU | no |
| Serves | R9, G2, G3 |
| Tests | L0 |

## Goal
Design docs/concept/mixed-chunk.md for running decode requests and a prefill chunk in one forward on SGLang with GDN + QSA + MTP, based on how vLLM does it.

## Prerequisites
- none

## Steps
1. Study vLLM chunked prefill / mixed batches for hybrid (mamba/GDN) models with spec decode - token budget, attention metadata, mamba state handling, piecewise CUDA graphs.
2. Find why SGLang --enable-mixed-chunk is unsupported for Qwen3.8 hybrid (guards in server_args, scheduler, model runner, GDN backend, QSA backend, eagle worker).
3. Write the design - batch composition, metadata per path (GDN chunked + recurrent rows, QSA indexer mixed lengths, verify rows), graphs (decode graphed, prefill eager), scheduler budget, expected gain, risks, change list with files and effort.
4. List quick wins possible earlier (prefill_decode_interval, smaller chunks under decode load).

## Acceptance
- design reviewed by opus
- change list with files and effort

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
- Report to `tasks/reports/task_026.md` (format in `tasks/README.md`).
