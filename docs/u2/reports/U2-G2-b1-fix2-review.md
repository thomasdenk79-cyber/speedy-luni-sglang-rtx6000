# U2 G2 B1 workspace-OOM fix review

## Scope

- Baseline: `bcf1edc287f515fd91b841a01028cd0256a4327f`
- Candidate: `725386e147438b7dc1e58d6b7075df7823c03b45`
- Code commits: `b816cc86debb624271a2ed4206a547d390df7a20`, `725386e147438b7dc1e58d6b7075df7823c03b45`
- Family: `QFN-R01-MEMACCT`

The B1 `bcf1edc` run reached `FusedMoeRunner::getWorkspaceInfo` and failed in `TVMFFIEnvTensorAlloc` while allocating an 840 MiB CUTLASS MoE workspace. The process had 745.69 MiB free, including 163.81 MiB in the PyTorch cache allocator. The trace failed before `run_moe`, so the caller-owned output had not been mutated.

The candidate catches the PyTorch CUDA OOM form and TVM's plain `MemoryError: CUDA out of memory` form. It empties cached allocator blocks and retries exactly once. CUDA graph capture, unrelated `MemoryError`, and a second OOM propagate immediately.

## CPU gates

- Ruff format/check: PASS
- `py_compile`: PASS
- `git diff --check`: PASS
- Pinned-container unit suite: 6 tests, PASS
- New tests cover TVM exception translation, retry-once, capture refusal, second-OOM propagation, and host-memory non-retry.

## Reviews

- MAI orchestrator: **PASS**. The retry is limited to the measured pre-kernel workspace allocation OOM, is non-graph, bounded once, and does not mask persistent or non-CUDA failures. The fixed G2 launch profile remains unchanged.
- HP Qwen4: **PASS**. No P0/P1 findings; full review is `U2-G2-b1-fix2-hp-review.json`.

## GPU proof required

- Boot candidate `725386e147438b7dc1e58d6b7075df7823c03b45` at port 30000.
- Re-run the B1 `bench-run.sh` sweep at the fixed G2 profile.
- Require a logged workspace-cache retry if the same cold OOM recurs, followed by successful completion without scheduler exit or output mismatch.
- Continue with B1 accuracy/exactness only after C1/C2/C4/C6/C8 complete.
