# T013 - Port h4-trims 01-05 onto the donor branch

| Field | Value |
|---|---|
| Phase | P1 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | none |
| Depends | T010 |
| GPU | True |
| Serves | R3, R8 |
| Tests | L0, L2 |

## Goal
The five H4 trims from donor/flash-next-fast:h4-trims/ apply to feat/A0.5-fp4local as separate commits.

## Prerequisites
- none

## Steps
1. Read h4-trims/README.md, apply.sh, sources.json; the exact-source gate fails because our eagle_worker_v2.py differs - port each patch manually to the current file.
2. L0 checks, commit each trim separately on feat/A0.6-h4trims (from feat/A0.5-fp4local).

## Acceptance
- 5 commits
- pyflakes clean
- boots (L2)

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
- Report to `tasks/reports/task_013.md` (format in `tasks/README.md`).
