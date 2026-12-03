# T004 - Worktree and branch hygiene after the rebuild

| Field | Value |
|---|---|
| Phase | P0 |
| Status | done |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | none |
| Depends | none |
| GPU | no |
| Serves | R11 |
| Tests | L0 |

## Goal
Every worktree under /srv/community-repos/speedy-wt is either active (listed in tasks/plan.yaml) or removed after its branch is pushed; repo-durability-check has no findings for speedy repos.

## Prerequisites
- none

## Steps
1. Run /srv/luni-repos/luni-base/scripts/repo-durability-check.sh /srv/community-repos.
2. {'For each finding in speedy-sglang / speedy-luni-sglang-rtx6000 / speedy-wt/*': 'push branch or remove worktree (git worktree remove) only when clean and pushed.'}
3. Commit the list of active worktrees into docs/repo-map.md.

## Acceptance
- no findings for speedy repos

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
- Report to `tasks/reports/task_004.md` (format in `tasks/README.md`).
