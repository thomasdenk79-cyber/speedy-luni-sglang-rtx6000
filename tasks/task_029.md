# T029 - rc5 post-mortem - why HyperBoost speed was lost on modern upstream

| Field | Value |
|---|---|
| Phase | P2 |
| Status | todo |
| Model | github-copilot/mai-code-2 |
| Reviewer | opus |
| Depends | none |
| GPU | no |
| Serves | R1, R3 |
| Tests | L0 |

## Goal
Written causes (with evidence) why rc/qwen38-rc5-p1 (upstream 2026-11-23 + 18 HB ports) was slower than the donor, so T2 does not repeat it.

## Prerequisites
- none

## Steps
1. Compare origin/rc/qwen38-rc5-p1 vs donor/flash-next-fast per HB family (docs/hb-family-map.md) - which HB commits were missing or ported differently.
2. Collect rc5 measurements and notes from the archive (~/orapg-lab-backup/srv/community-repos/speedy-evidence-2026-11-27, speedy-sm120-engine-refs, luni-knowledge-as-code memory; grep rc5).
3. Identify upstream changes after 2026-08-27 that conflict with HB assumptions (scheduler, spec worker, QSA backend, graph capture, sampling).
4. Write docs/concept/rc5-postmortem.md with a table cause -> evidence -> T2 countermeasure.

## Acceptance
- causes with evidence
- countermeasures mapped to T2 tickets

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
- Report to `tasks/reports/task_029.md` (format in `tasks/README.md`).
