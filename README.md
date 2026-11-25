# Speedy SM120 durable engine refs (U00, 2026-11-25)

Durable, non-invasive source lock for the binding handover work order
(`/tmp/opencode/handover/00-ARBEITSAUFTRAG.md`). Nothing here changes the
running benchmark or pushes a branch.

## Contents
- `sglang-donor-engine.git/` — bare mirror of the donor engine repo family, with annotated tags:
  - `lkg-sm120-f9bf31a` → `f9bf31ad1a7336e075f3965d9b1f45fee8ffb4b0` (rollback target)
  - `active-p0p2c-e5d63e6` → `e5d63e647fbc8b97f9821c8ac7ca20492a39d303` (diagnostic screen only)
  - branches preserved: `luni-donor-lru` (0248b5a), `donor-nvfp4-kv` (c3a7545 incl. flag alias), `flash-next-fast` (8edd1fa)
- `lkg-active-20261125.bundle` — verified portable bundle (33 MB) containing both tags, full history
- `source-lock.json` — actual process, import paths, worktrees, SHAs, model/map hashes, wheel digests, JIT overlay
- `launch-replay.sh` — runtime argv/env of the active screen, **secrets redacted**; owner supplies keys
- `feature-gap-matrix.md` — donor vs official pin, patch presence, holds, duplicate traps
- `patch-groups.md` — atomic patch families: what belongs together and must be tested as a unit
- `verdicts.md` — arm labels and benchmark values (native ON vs switches-off control)
- `phase-a-report.md` — M-sweep crossover, backend choice, native SM120 MMA SASS proof
- `execution-plan.md` — serial GPU queue, C1–C8 focus, switches-off control, Phase A, frozen qualification gates, stretch goal >1000 t/s at C8
- `kernel-status.md` — per-kernel PROFILED / TESTED / BUILT / OPEN matrix and profiling plan
- `hicache-readiness.md` — file-vs-NIXL decision, host-RAM constraint, PREPARED (not activated) GPU screen plan

## Restore LKG source (does not touch port 8001)

```
git clone /srv/community-repos/speedy-sm120-engine-refs/sglang-donor-engine.git <isolated-dir>
git -C <isolated-dir> checkout -b lkg-sm120 lkg-sm120-f9bf31a
```

Or import the bundle:

```
git clone /srv/community-repos/speedy-sm120-engine-refs/lkg-active-20261125.bundle <isolated-dir>
```

## Status

- Active experiment `donor-nvfp4-dense-native-fp4-20261125T112203Z` still running on `:8001`;
  finish, never abort. Diagnostic only — not a qualification.
- U01 pins verified: 13/14 exact; all six critical pins fetched at exact SHA.
- HOLD: local `/srv/community-repos/sglang-upstream` HEAD `108c00266f` reapplies rejected #50156.
- Governance: no push main/dev, no queue activation, no GPU window, no `git add -A`, no shared-tree clean/checkout.
