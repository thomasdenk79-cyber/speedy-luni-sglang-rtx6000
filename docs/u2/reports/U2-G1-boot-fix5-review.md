# U2-G1 speculative kernel closure repair

- Orchestrator: `mai-code-2`.
- Independent reviewer: `hp/qwen4-35b`.
- Failed candidate: `37abac709fff5adf0bd1aed1019d40a7acac6db3`.
- Fix candidate: `c244dc7c2ee73c0de69cf68b927bef608e4c1e9d`.
- Evidence: `/srv/llm-cache/speedy/u2-logs/run-37abac709fff-20261206T172021Z`.

## Progress and failure

The fifth boot proved the shared-vocab fix: target and draft weights completed, Mamba warmup ran, and target/draft KV pools allocated 317,248 tokens each. It then failed when `DraftContextVocab` imported `sglang.kernels.ops.speculative.context_vocab`, an exact donor module omitted by the clean A09 port. A route audit found the same class of omission for `sparse_verify`, whose callers are enabled by the launcher's sparse rejection-sampling path.

## Repair

`c244dc7c2ee` adds byte-identical copies from A05 donor `4fded068fc1`:

- `context_vocab.py`, blob `55146ac505ec5d0550e6c559950b15173e58100d`
- `sparse_verify.py`, blob `9b904ccad2d85d715bfda8a5d93d5457d962d9fe`

No existing source is changed and no route is disabled.

## Evidence

- Pinned-image imports of both modules, `DraftContextVocab`, and the full EAGLE worker: PASS.
- Pinned CPU suite: 40 passed + 31 subtests.
- `ruff`, `git diff --check`, exact `cmp`, and donor/current blob identity: PASS.
- Immutable worktree has rebuilt Rust extensions and assembled VT/VTOEA overlays.
- MAI review: **PASS**.
- HP review: source-level **PASS**; no blocking P0/P1. Triton runtime compilation/launch remains the intended G1 GPU proof.

## Gate

This is an additive missing-module closure, not a fallback or output-route change. GPU execution of both Triton kernels is the next boot/smoke proof. The immutable candidate is cleared for that newest-head boot only.
