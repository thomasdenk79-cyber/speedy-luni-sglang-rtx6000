# T007 - Dispatcher resilience: network retry, auto-push, infra vs task failure

| Field | Value |
|---|---|
| Phase | P0 |
| Status | work |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | T006 |
| GPU | no |
| Serves | R11, R12, R13 |
| Tests | L0, L1 |

## Goal
Network/provider failures (503, 429, eNotFound, timeouts, connection reset) never mark a ticket blocked or trigger model escalation; finished tickets are pushed automatically.

## Prerequisites
- none

## Steps
1. Classify an opencode run as INFRA failure when its JSON log or exit shows provider/network errors (HTTP 429/5xx, ENOTFOUND/eNotFound, ECONNRESET, ETIMEDOUT, fetch failed) and no TASK report was written in this run. INFRA -> keep status todo, retry the same model with backoff 1, 2, 5, 10, 20 min; after 2 h of INFRA failures pause the whole loop (not the ticket) and log it.
2. Only a written report with STATUS BLOCKED/PARTIAL counts as a task failure for escalation.
3. After a ticket is DONE (and its review if any): if the notes repo main is ahead of origin/main and fast-forwardable, push with LUNI_PUSH_GATE=1 and LUNI_PUSH_REASON="dispatcher <ID> <UTC timestamp>"; on non-fast-forward run git pull --rebase once, then retry; never force.
4. Unit tests with a fake opencode for INFRA classification, backoff, loop pause, auto-push (use a local bare repo as origin).
5. Do not restart the running unit speedy-dispatch; the judge restarts it after review.

## Acceptance
- tests pass
- a simulated 503 run leaves the ticket todo and schedules a retry
- DONE ticket gets pushed in the test bare repo

## Outputs
- tools/dispatch.py
- tests/test_dispatch.py
- tasks/README.md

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
- Report to `tasks/reports/task_007.md` (format in `tasks/README.md`).
