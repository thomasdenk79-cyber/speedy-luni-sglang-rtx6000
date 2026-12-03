# T003 - Accuracy harness (gsm8k 250 + mmlu 250, fixed template)

| Field | Value |
|---|---|
| Phase | P0 |
| Status | done |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | none |
| Depends | T010 |
| GPU | True |
| Serves | G8, W4 |
| Tests | L0, L3 |

## Goal
One command runs gsm8k 250 and mmlu 250 against port 8001 with thinking on and records scores with identity.

## Prerequisites
- none

## Steps
1. Locate the accuracy scripts used in the t15 campaigns (grep -rn gsm8k in ~/orapg-lab-backup/srv/community-repos/speedy-evidence-2026-11-27 and the notes repo bench/); copy the method, not /tmp paths.
2. Implement tools/acc-run.sh (fixed seed, same prompts, chat template of the checkpoint) writing bench/runs/<date>-<label>/acc.json.
3. Document the reference band (+-4 items) in bench/ACCURACY.md.

## Acceptance
- script runs end to end against a live server; acc.json has both scores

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
- Report to `tasks/reports/task_003.md` (format in `tasks/README.md`).
