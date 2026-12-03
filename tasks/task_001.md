# T001 - Merge container recipe branch wip/p16/E into notes main

| Field | Value |
|---|---|
| Phase | P0 |
| Status | done |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | none |
| GPU | no |
| Serves | R11, R13 |
| Tests | L0 |

## Goal
The container recipe (container/*) that boots the engine on P16 is on main, documented, without secrets.

## Prerequisites
- none

## Steps
1. In /srv/community-repos/speedy-wt/recipe-E pull wip/p16/E; run bash -n on all container/*.sh.
2. grep the branch diff for secrets (keys, tokens); there must be none.
3. Update container/README.md so it describes run.sh variables SPEEDY_ENGINE, SPEEDY_MODEL, SPEEDY_MEM_FRACTION, SPEEDY_MAMBA_SLOTS, SPEEDY_DRAFT_QUANT_ARGS and the GPU lock rule.
4. Merge wip/p16/E into main with a merge commit; push with LUNI_PUSH_GATE=1 and a LUNI_PUSH_REASON.

## Acceptance
- main contains container/
- README lists all variables
- no secret in diff

## Outputs
- notes repo main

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
- Report to `tasks/reports/task_001.md` (format in `tasks/README.md`).
