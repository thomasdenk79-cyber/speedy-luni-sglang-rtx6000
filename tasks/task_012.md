# T012 - MTP acceptance diagnosis on FP4-Local

| Field | Value |
|---|---|
| Phase | P1 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | opus |
| Depends | T010 |
| GPU | True |
| Serves | R8, G1 |
| Tests | L2 |

## Goal
Find why accept len was 1.5-2.1 (NVFP4 test) and reach donor-level acceptance (~2.75+ mean on real agent traffic, higher at C1) on FP4-Local.

## Prerequisites
- none

## Steps
1. Measure accept len / accept rate at C1 for 3 prompt types (code, prose, tool JSON), thinking on and off.
2. A/B one variable at a time - token map public_49152 / public_32768 / none; adaptive config w16_c1 / w16_c4 / fixed steps 3,7; draft quant inherited vs explicit; SGLANG_MTP_EMBED_TABLE on/off.
3. Check MTP weights are those of FP4-Local (mtp.* tensors, U8+BF16+F8 mix) and loaded without warnings.
4. Record results in bench/MTP-ACCEPTANCE-FP4LOCAL.md with the best config.

## Acceptance
- table with every variant; best config documented; hypothesis for remaining gap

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
- Report to `tasks/reports/task_012.md` (format in `tasks/README.md`).
