# T002 - Benchmark harness on P16 (BetterBench d00ad5e, C1-C12, identity)

| Field | Value |
|---|---|
| Phase | P0 |
| Status | done |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | none |
| GPU | no |
| Serves | W4, G3 |
| Tests | L0, L1 |

## Goal
One command measures a running engine at C1,C2,C4,C6,C8,C10,C12 with 48 requests per level and writes benchmark-identity.json.

## Prerequisites
- none

## Steps
1. Clone https://github.com/GGZ14/BetterBench to /srv/community-repos/BetterBench, checkout d00ad5ec8098c06584a88ec3468bacd37d5ed098 (detached).
2. Read /srv/luni-repos/luni-base/scripts/bench/bench.sh and docs/benchmarks.md; adapt only via its documented options/env (no fork of the script). If a change is unavoidable, make it in luni-base on a branch wip/p16/bench and note it.
3. Create bench/profiles/levels-c1-c12.env in the notes repo with the level list and request count.
4. Create tools/bench-run.sh in the notes repo wrapping bench.sh for port 8001 and writing to bench/runs/<date>-<label>/ including benchmark-identity.json (engine sha, image tag, checkpoint path+.source, all SGLANG_* env, argv from podman inspect, cache state cold/warm).
5. Dry-run against the mock (bench/mock_engine.py) to prove the pipeline without GPU.

## Acceptance
- mock run produces summary.md + benchmark-identity.json
- levels C1..C12 present

## Outputs
- tools/bench-run.sh
- bench/profiles/levels-c1-c12.env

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
- Report to `tasks/reports/task_002.md` (format in `tasks/README.md`).
