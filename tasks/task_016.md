# T016 - T1 reference measurement (speed + accuracy)

| Field | Value |
|---|---|
| Phase | P1 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | opus |
| Depends | T002, T003, T011, T012 |
| GPU | True |
| Serves | G1, G2, G3, G8, W4 |
| Tests | L3, L4 |

## Goal
The T1 yardstick on P16 - C1..C12 ABBA-free baseline (3 repeats) + accuracy, best config from T011/T012.

## Prerequisites
- none

## Steps
1. Warm start, run tools/bench-run.sh 3x, tools/acc-run.sh once.
2. Write bench/T1-REFERENCE-P16.md; tag the engine commit t1-ref-p16-YYYYMMDD and push the tag.

## Acceptance
- medians per level
- acc
- identity; tag pushed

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
- Report to `tasks/reports/task_016.md` (format in `tasks/README.md`).
