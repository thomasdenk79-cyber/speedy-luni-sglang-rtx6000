# T029 - rc5 post-mortem - why HyperBoost speed was lost on modern upstream

| Field | Value |
|---|---|
| Phase | P2 |
| Status | done |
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
- Report to `tasks/reports/task_029.md` (format in `tasks/README.md`).
