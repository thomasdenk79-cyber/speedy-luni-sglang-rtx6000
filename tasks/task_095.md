# T095 - P9 continuous patch watch (every 2 days)

| Field | Value |
|---|---|
| Phase | P9 |
| Status | done |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | none |
| Depends | none |
| GPU | False |
| Serves | R11, R13 |
| Tests | L0, L1 |

## Goal
Automation that reruns the W2/W3 method for new items only and appends candidates to plan.yaml as todo tickets with status proposed.

## Prerequisites
- none

## Steps
1. Implement tools/patch_watch.py with read-only W2 git/API discovery and W3 repository search, 48-hour due state and watch-key deduplication.
2. Append each new candidate as a todo ticket with proposed candidate_status metadata and generate a dated W2/W3 report.
3. Install a user systemd service/timer pair that runs every 48 hours; run as CPU-only, no GPU lock or engine state change.

## Acceptance
- repeat runs are deduplicated and do not append existing watch keys
- new candidates are todo with candidate_status proposed
- status/due/offline/dry-run behavior is tested and timer cadence is 48 hours

## Outputs
- tools/patch_watch.py
- tests/test_patch_watch.py
- systemd/speedy-patch-watch.service
- systemd/speedy-patch-watch.timer
- tasks/patch-watch-state.yaml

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
- Report to `tasks/reports/task_095.md` (format in `tasks/README.md`).
