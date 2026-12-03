# T1 P16 decode and prefill profile

## Status

- Task: T028
- Outcome: **BLOCKED — no valid P16 timing capture**
- Date: 2026-12-03
- Engine: `/srv/community-repos/speedy-wt/A05` at `316d3a7db1bb5ef4686eda367809c86d6707dac2`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Image: `localhost/speedy-sglang-base:latest` (`3a2902d67e7d37f61d1694384b0a72423173ad7a65a00ab44c87d813044b6650`)

This document records the blocked profiling handoff. It does not claim timing, kernel coverage, or a valid benchmark identity.

## Requested matrix

| Workload | Required | Result |
|---|---:|---|
| Decode B=1 | 50 steps | not run; server never became ready |
| Decode B=4 | 50 steps | not run; server never became ready |
| Decode B=8 | 50 steps | not run; server never became ready |
| Decode B=12 | 50 steps | not run; active `wa` profile had max-running 8 / graphs 1..8 |
| Prefill 8K | 1 capture | not run; server never became ready |
| Kernel coverage | >= 95 % | not measured |
| TOP-10 brakes | 10 ranked rows | not possible without trace evidence |

## Blocker

Three genuinely different startup paths failed:

1. `container/run-fast.sh` failed while pinning the PLE host table because the NVFP4 table was on the `meta` device. A peer fixed this in A05 commit `316d3a7db1bb` (`python/sglang/srt/models/qwen4_exp.py`).
2. The ticket's `container/run.sh` / `dev-bench.env` launch was replaced by another `speedy-prod` launcher in the shared GPU tree before it reached readiness. Repeating it would race the peer owner and violate the one-server rule.
3. The peer-corrected PLE path completed registration and model weight loading, but failed while initializing the speculative draft head:

```text
ValueError: SGLANG_RND_DRAFT_CTX_VOCAB requires single-layer EAGLE/MTP,
single-GPU CUDA per-row FP8 target rows, a speculative token map, and no LoRA
```

`serve-fast.sh` enables `SGLANG_RND_DRAFT_CTX_VOCAB=256`, while the FP4-Local target LM-head representation does not satisfy the CUDA-FP8 guard in `eagle_worker_v2.py:init_lm_head()`.

The launch was therefore not ready on `127.0.0.1:30000`, so generating requests or creating a synthetic partial profile would be invalid.

## Historical priors only

The following values are **not P16 T028 results**:

| Source | Identity | Prior |
|---|---|---|
| Q20 | t15; batch/conventions not established here | 22.26 ms/step; host 15.69 ms; sync 4.69 ms; MoE persistent 7.90 ms |
| `bench/DONOR-NVFP4-PROFILE.md` | donor `f9bf31a`, c1/c4, 40 scheduler steps | GEMV 36.6%/27.2%; MoE 21.8%/37.0%; hyper-connections 12.7%/9.6%; GDN 4.2%/6.7% |

These priors can guide hypotheses and ticket ordering, but cannot satisfy current-engine, P16, B12, 8K-prefill, or >=95% coverage acceptance.

## TOP-10 brakes handoff

No ranked TOP-10 can be produced honestly without traces. The next controlled capture should test these existing hypotheses in measured order:

1. Draft-context vocabulary initialization / target-head layout.
2. Host scheduler and Python time inside `run_batch`.
3. Event synchronizations and launch gaps.
4. Persistent SM120 MoE time.
5. W8A16 / dense GEMV memory traffic.
6. Hyper-connection kernels and fusion opportunities.
7. GDN decode/prefill kernels.
8. QSA indexing/top-k and Cake attention.
9. Sampling and metadata preparation.
10. CUDA graph replay versus eager fallback and batch-size misses.

## Recovery plan

After the shared-tree GPU owner stabilizes `speedy-prod`:

1. Assert effective engine identity, max-running 12, graph sizes 1..12, and Mamba/KV capacity before boot.
2. Test the same A05 identity with `SGLANG_RND_DRAFT_CTX_VOCAB=0`; this is the smallest supported configuration change because the initializer treats zero as disabled.
3. Boot smoke test first; if healthy, capture one 50-step B1 trace.
4. Continue B4/B8/B12 and one 8K prefill only if the identity and trace are valid.
5. Correlate executed kernel names with SASS/SM120 instructions and source provenance; do not infer executed MMA coverage from a fatbin-wide mnemonic count.
6. Restore the production profile and verify `127.0.0.1:30000` healthy.

No real tickets were dispatched.
