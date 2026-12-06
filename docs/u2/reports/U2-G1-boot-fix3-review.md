# U2-G1 third failed-boot repair

- Orchestrator: `mai-code-2`.
- Independent reviewer: `hp/qwen4-35b` (bounded to Basalt's measured 8704-token context).
- Previous candidate: `a9a5e0af5739f05453b50eeab122a7e5f4faf379`.
- Candidate: `b40057143feab95e98a265a1f342d79338b379a6`.
- Failure: `ModuleNotFoundError: sglang.srt.speculative.vt_kernels`.

## Root cause

A09 installed VT callers in `eagle_worker_v2.py` and `eagle_worker_common.py`, but the donor `vt_kernels.py` module was omitted. This is a second instance of the same A09 module-closure defect: DL helpers were restored by `a9a5e0af573`; VT kernels remained absent and reached import during draft-worker construction.

## Repair and scope

`b40057143fe` adds only `python/sglang/srt/speculative/vt_kernels.py`, copied byte-for-byte from A05 donor `4fded068fc1` (blob `a025d056d1906a30a54ec5c4d489d06a30cfb728`). No existing file changed. No output-changing SM120 or MoE route was enabled.

## Evidence

- Exact donor/current blob IDs match.
- Static AST scan: no donor-backed `sglang.srt.speculative.*` import remains missing.
- Pinned image import smoke: `dl_graph`, `dl_kernels`, `vt_kernels`, `eagle_worker_v2`, and `eagle_worker_common`: PASS.
- CPU suite: 28 passed + 31 subtests.
- `py_compile` and `git diff --check 2b71d22d6a0..HEAD`: PASS.
- Immutable detached worktree: rebuilt Rust extensions and assembled VT/VTOEA overlays.
- Bundle gate: 110 members, exact SHA `b40057143fe`, structural gate PASS.

## Verdict

**MAI PASS. HP PASS.** The one-file additive repair closes the concrete import failure and all donor-backed speculative import gaps found by static closure. HP found only two residual P2 design observations (non-normalized device keying and downstream consumers of assertion helpers), neither reachable or introduced by this gap-fill patch. CUDA/Triton execution and graph capture are intentionally left to the owner-approved fourth G1 boot/smoke window.

The hard stop after three reviewed boot failures was escalated to the owner. The owner approved one fourth attempt of this newest fix-forward candidate. No older engine may be restored. Local `qwen3.8` remains unavailable while :30000 is down; HP/Qwen4 is the independent failed-boot reviewer, as in the prior fixes.
