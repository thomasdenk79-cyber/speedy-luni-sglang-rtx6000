# U2-G1 shared-vocab loader repair

- Orchestrator: `mai-code-2`.
- Independent reviewer: `hp/qwen4-35b`.
- Failed candidate: `b40057143feab95e98a265a1f342d79338b379a6`.
- Fix head: `37abac709fff5adf0bd1aed1019d40a7acac6db3`.
- Evidence: `/srv/llm-cache/speedy/u2-logs/run-b40057143fea-20261206T164041Z`.

## Failure

The fourth boot loaded target weights (229.56 s) and began the draft load. `serve-fast.sh` sets `SGLANG_DRAFT_SKIP_VOCAB_WEIGHTS=1`, so Qwen4 MTP constructed `[1,2560]` embedding/LM-head placeholders for later target sharing. The subclass filter recognized only names containing `mtp`. The checkpoint emitted `model.embed_tokens.weight`, so the upstream Qwen3.5 loader copied `[248320,2560]` into `[1,2560]` and raised a broadcast-shape error. This was not OOM.

## Repair

- `12e94812205` added target vocab names to the shared-vocab classifier and regression tests.
- HP review correctly found the hardcoded name set brittle and the standalone path untested.
- `37abac709ff` generalizes classification to all `embed_tokens.weight`, `lm_head.weight`, and `shared_head.head` names, including nested checkpoint names. It also verifies the non-shared/default path continues forwarding the vocab tensor.

## Gates

- Pinned-image CPU suite: 40 passed + 31 subtests.
- Regression exercises classifier, prefetch filter, shared `load_weights` forwarding boundary, nested names, and `skip_vocab_weights=False`.
- Pinned image import/compile and `git diff --check 2b71d22d6a0..HEAD`: PASS.
- Immutable worktree rebuilt Rust extensions and assembled VT/VTOEA overlays.
- HP initial review returned two P1 rework findings; both were fixed. Final HP follow-up: **PASS**, no open P0/P1.
- MAI review: **PASS**.

## Decision

**Cleared for one owner-approved fifth boot of the newest head only.** No old engine restore is permitted. GPU proof remains mandatory: draft loading, first inference, boot timing, and 20-request smoke.
