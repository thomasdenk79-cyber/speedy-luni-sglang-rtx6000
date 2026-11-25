# Task reconciliation — handover 2026-11-25 (no duplicates, no queue activation)

Basis: `/tmp/opencode/handover/00-ARBEITSAUFTRAG.md` (single binding work
order), `evidence/09-OPERATOR-TASK-MIGRATION.md` (mapping authority).

Canonical operator tree: `/srv/luni-repos/luni-ai-operator`, branch `dev`
@ `9a6d5399`. `TASKS/todo` and `TASKS/pool` are empty; active states are
`work`, `parked/todo`, `error`, `discard`, `done`, `owner-review`. Worktree
copies under `/srv/luni-repos/wt-*` are stale snapshots, never canonical.

Card 247 = `TASKS/work/hb-donor-baseline-20261124.md` (L21-22: `id: 247`,
`status: open`): the live measuring run on the unchanged donor / port 8001.
Finish, do not abort, do not duplicate. Numeric collision:
`TASKS/error/247-unpushed-commits-drift.md`.

## Update in place (preserve `phase`/`status` — no queue activation)

| New ID | Existing card (canonical path) | Note |
|---|---|---|
| U00 | `TASKS/work/hb-donor-baseline-20261124.md`; `TASKS/parked/todo/2026-11-21-speedy-baseline.md` | add source-lock inventory; do not change live state |
| M04 | `TASKS/parked/todo/2026-11-21-speedy-pennyroyal-draft43-55.md` | draft H1024/R22, M<=4 path |
| G01 | `TASKS/parked/todo/2026-11-21-speedy-port-50236.md` | GDN patches; HOLD #50156/#50703 |
| Q01 | `TASKS/parked/todo/2026-11-21-speedy-nvfp4-flashinfer.md` | NVFP4 KV + Cake #6804 |
| Q02 | `TASKS/discard/2026-11-21-speedy-pennyroyal-qsa162.md` | re-activate in place, never create a second |
| Q03 | `TASKS/parked/todo/172-qsa-fp8-scratch-accuracy.md` | sparse geometry / scale contract |
| Q04 | `TASKS/parked/todo/2026-11-21-speedy-vllm-qsa-fusions.md` | vLLM #59533 semantic port |
| S01 | `TASKS/parked/todo/2026-11-21-speedy-agentload-c1-c10.md` | reuse C1-C10; no re-run |
| S02 | `TASKS/parked/todo/2026-11-21-speedy-hicache-nixl-ab.md`, `...-sched-tier-admission.md` | keep parked |
| R01 | `TASKS/parked/todo/2026-11-21-speedy-release-integration.md`, `.../27-flashnext-release-orchestration.md` | consolidate gates; no tag/deploy |
| - | `2026-11-21-hyperburst-gpu-ab`, `-quality-regression`, `-hyperburst-pdl` | close/update, do not resurrect |

## New IDs (no carrier card)

U01, N01/N02, N03, N04, M01, M02, M03, G02, T00-T05. Reuse existing evidence:
`DONOR-NVFP4-PROFILE.md`, `DONOR-LRU8-QUALIFICATION.md`,
`0001-spec-add-fully-replaceable-LRU...patch`, `23-DENSE-FIXED-VERDICT...md`,
`sm120-moe-tuning.md`. G03 stays parked per WO L8.

## Duplicate traps

1. Migration doc L22-31 calls 10 cards "new" although they already exist —
   the primary trap. Canonical copy is the shared `dev` tree only.
2. `speedy-hyperburst-gpu-ab` is `blocked` (dead pid 84776, rc=1) — finish,
   do not duplicate.
3. Evidence doc L80 calls P0.2b "positive"; the binding WO L71 rejects it and
   keeps P0.2/P0.2b OFF. Work order wins.
4. `27-flashnext-release-orchestration.md` (P0/P1/P2) and the browser-agent
   AUFTRAG are superseded by the handover work order.
5. HiCache/NIXL/SSD/DFlash2 cards stay parked; do not bind them to G02/G03/S02.
6. Numeric 247 ambiguity: live work card vs `247-unpushed-commits-drift`.

## Governance

WO L9: no push main/dev, no `git add -A` (private index + explicit paths), no
`git clean/checkout` in shared trees, no GPU window, no queue activation.
Statuses: `PREPARED/SCREENED/QUALIFIED/HOLD/REJECTED`; no `gpu_validated: true`
without GPU; do not issue operator gates or claim parked tasks.
