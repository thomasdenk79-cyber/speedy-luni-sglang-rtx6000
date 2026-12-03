# T006 - Thin ticket dispatcher tools/dispatch.py (opencode run per ticket)

| Field | Value |
|---|---|
| Phase | P0 |
| Status | done |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | T005 |
| GPU | no |
| Serves | R13, R12, W6 |
| Tests | L0, L1 |

## Goal
A small, restart-safe dispatcher that runs ready tickets from tasks/plan.yaml with the exact model per ticket, enforces dependencies, the GPU lock, parallelism limits, the reviewer step and the escalation chain, and records state back into plan.yaml.

## Prerequisites
- none

## Steps
1. Read the evaluation summary in docs/concept/concept.md section 9 and reuse ideas from luni-ai-operator origin/dev (read via git show; do not run its daemon) - bin/task_queue.py (blocked-by ordering), bin/task_review.py (review settle), scripts/repo_index.sh (private index), scripts/pushguard-hook.
2. Create tasks/models.yaml mapping roles to exact ids (concept section 8) and the variant for max reasoning (find the variant names with `~/.opencode/bin/opencode models --verbose` or the docs).
3. Implement tools/dispatch.py - commands `status`, `next`, `run <id>`, `loop --max-parallel N` (default 2 CPU + 1 GPU). A ticket is ready when status todo, all depends done. GPU tickets take `flock /srv/llm-cache/speedy/gpu.lock`. Runs `opencode run --model <id> --format json "<prompt>"` where the prompt is the rendered task_NNN.md plus the report path; working dir = notes repo. Writes logs to tasks/logs/<id>-<n>.jsonl, sets status work/done/blocked, re-renders tickets.
4. Escalation - when the report says BLOCKED, re-dispatch with the next model in the chain (executor -> cheap reviewer -> opus -> astra/fable alternating), max one step per run; never mark tickets dropped.
5. Reviewer - when reviewer != none, after DONE start the reviewer model on the same ticket with a review prompt; result to tasks/reports/<id>.review.md.
6. Tests - unit tests with a fake opencode binary (tests/test_dispatch.py) for ready-selection, dependency blocking, GPU serialization and escalation order.
7. Document usage in tasks/README.md. Do not start the loop on real tickets; the judge does that.

## Acceptance
- tests pass
- status and next work on the real plan
- run T004 --dry-run prints the exact opencode command

## Outputs
- tools/dispatch.py
- tasks/models.yaml
- tests/test_dispatch.py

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
- Report to `tasks/reports/task_006.md` (format in `tasks/README.md`).
