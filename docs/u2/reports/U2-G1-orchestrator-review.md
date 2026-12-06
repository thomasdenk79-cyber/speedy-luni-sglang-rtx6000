# U2-G1 orchestrator bundle review

- Reviewer: `mai-code-2` (orchestrator; not this review subject's executor).
- Bundle: `BLN-0001`.
- Engine: `2beead092a5` (`origin/u2/wip` equal; clean immutable detached worktree used for candidate evidence).
- Content hash: `353a83c500d340d8b78f70334d748664bfa4668ec17b03bc4dcf5e8c65cde6c6`.
- Candidate image: `13a05020f335` full ID pinned in manifest.

## Verdict

**PASS**, subject to the independent local review returning PASS on the same hash.

## Checklist evidence

1. Manifest/check: `tools/u2_bundle_check.py` PASS; exact 107 members for `2b71d22d6a0..2beead092a5`; no duplicate members. Structural CPU tests 2/2.
2. Identity: all 107 members resolve and have known families. Owner-approved G1 waivers name every nonstandard subject/missing Source and the A04 no-op evidence commit. History is not rewritten. Family accepted-card evidence remains the attribution source.
3. Prior cards: A00–A12/A10/A11/C01 are ACCEPT in `status.md`; reports and independent reviews are present.
4. Diff/COPY: `git diff --check 2b71d22d6a0..2beead092a5` PASS; C01/A10 COPY/import gates and A08 strict 0.7.5.5 overlay assembly passed. Scope uses a clean detached worktree so peer dirty `overrides.py`, `model_runner.py`, and argv-redaction files cannot enter the measured mount.
5. CPU/static: all accepted card evidence is linked; current bundle/smoke checkers 3/3 PASS, Ruff F821 PASS, family gate 21/21 PASS. A10 CPU print and C01 wrapper gates are preserved.
6. T2: PLE 4/4, HC 10/10, GDN 4/4, QSA 15/15, causal conv 28/28, VT+VTOEA full SM120 module link PASS. Exactness and microbench rows are `docs/u2/kernel-tests.tsv`; raw evidence is `bench/runs/u2-t2-2beead092a5/`.
7. Protected fixes: `kv_cache_hook.py` and `pool_configurator.py` are diff-empty versus accepted A12 baseline `b1c0a0aa1c9` and are present in the candidate.
8. Labels/env: `container/run-u2.sh` CPU `--print` shows exactly one fraction `0.806066945607`, exact profile, HICACHE 0, donor SM120 SwiGLU 0, CuTe persistence 1, one 1..8 graph list, and matching real-boot tail. Port/name/image are fail-closed.
9. Bench plan: G1 matrix is health + boot.tsv + first inference + 20-request smoke (ready, long prefill, verify, slot reuse, repeated decode). No performance claim is planned; G2 ABBA follows after G1 only.
10. Rollback: fix-forward only, newest head only, no historical restore. A05 is control/current engine solely before the switch and is never a fallback after stopping it.
11. Quiet/monitoring: before switch, local reviewers/subagents are complete, GPU lock is acquired, `nvidia-smi` checked, A05 stopped, logs/inspect captured. `run-u2.sh` emits per-SHA cache/run dirs and boot.tsv on pre-ready failure.

## Findings

- P0: none.
- P1: none.
- P2: T2 GDN donor strided-T16 patch is absent, so it is explicitly excluded and deferred to C03 rather than claimed.
- P3: T2 microbench CV is host-noisy; it is evidence identity, not an acceptance threshold. G1 makes no throughput claim from those windows.

## Post-review launcher identity

Opus review `c674acd` found and fixed a real boot-identity gap. `run-u2.sh` now
requires the full expected SHA before any cache directory/container action;
`launch.env` records the full SHA, source path and image ID. The orchestrator reran
4/4 launcher tests plus Bash/ShellCheck; independent local re-review returned PASS.
The G1 command is therefore cleared with explicit immutable worktree and full SHA.
