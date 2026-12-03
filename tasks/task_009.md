# T009 - Second worker hp (ZBook Fury) - LATER, owner gate

| Field | Value |
|---|---|
| Phase | P0 |
| Status | hold-rework |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | T008 |
| GPU | no |
| Serves | R12, R13 |
| Tests | L0 |

## Goal
When the owner releases it: run CPU tickets and SM120 kernel microbenchmarks on host hp (ssh hp; CachyOS, fish login shell, 24 threads, 188 GB RAM, RTX PRO 4000 Blackwell Laptop 16 GB = SM120) via the dispatcher.

## Prerequisites
- none

## Steps
1. OWNER GATE - hp is being set up (KVM, iGPU passthrough, Looking Glass) and reboots often; do not start before the owner says so.
2. Remote run via ssh hp with bash -lc (login shell is fish); clone repos to the same /srv paths; own GPU lock on hp.
3. Dispatcher - worker field per ticket (p16|hp), heartbeat, re-queue on host reboot.

## Acceptance
- one CPU ticket and one kernel microbench run on hp end to end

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
- Report to `tasks/reports/task_009.md` (format in `tasks/README.md`).
