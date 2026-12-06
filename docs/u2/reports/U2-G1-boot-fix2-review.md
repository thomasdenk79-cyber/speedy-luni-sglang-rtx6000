# U2-G1 second failed-boot repair

- Reviewer: `mai-code-2` plus `hp/qwen4-35b` independent diff check.
- Previous: `3630d016e754d3a439f7837f6567aea2e81eadb4`.
- Candidate: `a9a5e0af5739f05453b50eeab122a7e5f4faf379`.
- Failure: `ModuleNotFoundError: sglang.srt.speculative.dl_graph` after target weights loaded in 235.19 s.

## Root cause

A09 ported callers into `eagle_worker_v2.py` but omitted two files from the donor. `dl_policy.py` was present, while `dl_graph.py` and `dl_kernels.py` were absent. The launcher profile enables DL/VT behavior, so the missing module reached import only during draft-worker construction.

## Repair

Commit `a9a5e0af573` is a byte-identical COPY from A05/`4fded068fc1` of:

- `python/sglang/srt/speculative/dl_graph.py`
- `python/sglang/srt/speculative/dl_kernels.py`

## Verdict

**PASS for fix-forward retry.**

- CPU: 28 passed + 31 subtests over adaptive-confidence and host-register suites.
- `py_compile`, `git diff --check`, and byte COPY checks PASS.
- Donor/current blob IDs match exactly: `dl_graph.py=c0e2a80db9d`, `dl_kernels.py=a1c00e705f1`.
- Pinned-image import smoke resolves `dl_graph`, `dl_kernels`, `dl_policy`, Triton and returns `DL_IMPORT_PASS False` in the no-device CPU process.
- HP/Qwen4 P1 import/provenance questions were closed by the import/blob checks; GPU CUDA-graph capture remains a G1 boot/smoke item.
- Immutable worktree has rebuilt Rust extensions and assembled VT/VTOEA overlays.
- No older engine fallback; newest head only.

The local Qwen reviewer remains unavailable because port 30000 is down after failed boot. It resumes after this candidate's health gate; HP/Qwen4 covers the independent fix review now under the failed-boot escalation rule.
