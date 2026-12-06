# U2-G2 B1 Sparse-RS relay fix review

- Orchestrator: `mai-code-2`.
- Immutable engine: `bcf1edc287f515fd91b841a01028cd0256a4327f` (branch `fix/g2-sparse-rs-copy`, parent `64728c8b62052ebfc6d288d0ce3ea722efb7c8da`).
- Scope: `python/sglang/srt/managers/overlap_utils.py`, `test/registered/unit/kernel_plugins/nvidia/test_eagle_binding.py`.
- Failure: G2 B1 exited after C2 when an overlap-filtered one-request draft batch still carried a stale two-row Sparse-RS support tensor; CUDA graph replay copied `[2,16]` into `[1,16]`.

## Review

- MAI: **PASS**. The fix relays `draft_support_probs` and `draft_support_tokens` through the pool-indexed FutureMap alongside top-k state, resolves them after filtering by request pool indices, preserves bonus-only staging, clears only explicitly Eagle-owned skipped draft-extend rows, and validates paired presence, row count, trailing shape, and dtype. No graph-copy slicing or request prefix assumption is used.
- `hp/qwen4-35b`: **PASS**. Remaining findings are P2 only: strengthen future stash-path integration coverage, document the zero cold-state sentinel, and reduce test coupling to `gather_spec_extras`.

## CPU gates

- `ruff format --check`: PASS after applying format.
- `ruff check --select F821,F401,F811,F841`: PASS.
- `python -m py_compile`: PASS for changed production and test files.
- `git diff --check`: PASS.
- Pinned `localhost/speedy-nightly-base:47c790c8` CPU tests: 9 PASS (`TestSpecRelayBypass` plus `test_eagle_draft_cuda_graph_runner`).
- Tests cover two-row publish to one-row request-indexed resolve, bonus-only preservation, skipped-support clearing, late buffer initialization, and unchanged deferred-relay bypass.

## Decision

Immutable dual review: **PASS/PASS**. The next proof is a same-profile GPU restart of `bcf1edc287f515fd91b841a01028cd0256a4327f`, followed by the B1 C1/C2 sequence that triggered the fault, then the remainder of G2. No launch setting changes are authorized.
