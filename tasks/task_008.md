# T008 - Per-ticket worktrees in the dispatcher (no shared checkout)

| Field | Value |
|---|---|
| Phase | P0 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | T007 |
| GPU | no |
| Serves | R11, R13 |
| Tests | L0, L1 |

## Goal
Each ticket runs in its own worktree/branch of the notes repo so agents never see or commit other tickets staged changes; the dispatcher merges finished branches into main.

## Prerequisites
- none

## Steps
1. Before starting a ticket - git worktree add /srv/community-repos/speedy-wt/tkt-<ID> -b tkt/<ID> origin/main (reuse if it exists); run opencode with that directory as working dir and tell the agent to commit only there.
2. Status writes stay in the MAIN checkout plan.yaml through the locked helper (not in the ticket worktree); the agent prompt must say not to edit tasks/plan.yaml.
3. On DONE (after review) - in main checkout: git fetch; merge --no-ff tkt/<ID> (on conflict: leave the branch, set status hold-rework with note merge-conflict); push per T007 auto-push; remove the worktree if clean.
4. Incident 2026-12-03 as regression test - a foreign staged deletion in main must not end up in a ticket commit.
5. Unit tests with a temp repo; update tasks/README.md.

## Acceptance
- tests pass incl. the staged-deletion regression
- dry-run shows worktree path in the opencode command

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
- Report to `tasks/reports/task_008.md` (format in `tasks/README.md`).
