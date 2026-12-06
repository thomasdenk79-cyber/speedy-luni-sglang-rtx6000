# U2 G2 B1 CUTLASS chunk fallback review

## Scope

- Measured failing candidate: `725386e147438b7dc1e58d6b7075df7823c03b45`
- Fixed candidate: `299b6b8d2f7359c7d3e460e84823e7115ff6417e`
- Final delta commits: `cf53661fdde8f3727cc1be4a79b8518f74d96d18`, `ac53f6e657e2058d4592ee57ad00573c162009f8`, `299b6b8d2f7359c7d3e460e84823e7115ff6417e`
- Family: `QFN-R01-MEMACCT`

The GPU proof disproved a cache-only retry: the 840 MiB `getWorkspaceInfo` allocation failed again with 747.69 MiB free after `empty_cache()`. The exception occurs before `runMoe`, so the output was not touched.

The final fallback recursively halves token rows only for the measured CUDA workspace OOM. It slices row tensors and the last-axis NVFP4 scale layout into disjoint output views. It rejects variable-token `vt_lens`, CUDA graph capture, unsplittable one-row calls, malformed token shapes, and non-CUDA `MemoryError`. FlashInfer's singleton-list output contract is checked on every chunk.

## CPU gates

- Ruff format/check: PASS
- `py_compile`: PASS
- `git diff --check`: PASS
- Pinned-container unit suite: 6 tests, PASS
- Tests cover row chunking, NVFP4 scale slicing, output assembly, unsplittable OOM, host OOM, `vt_lens`, and graph capture.

## Reviews

- MAI orchestrator: **PASS**. The observed persistent workspace deficit is converted into token-independent bounded MoE subcalls without changing the G2 launch profile.
- HP Qwen4: **PASS**. No P0/P1 findings; full review is `U2-G2-b1-fix3-hp-review.json`.

## GPU proof required

Boot only `299b6b8d2f7359c7d3e460e84823e7115ff6417e` with the unchanged profile, then repeat B1 C1 and require 48/48 completion and no scheduler exit. Verify that the log records row splitting if the 840 MiB workspace OOM recurs. Accuracy and exactness remain gated on the full C1/C2/C4/C6/C8 matrix.
