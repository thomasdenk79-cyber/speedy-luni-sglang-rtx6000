# Phase A — native NVFP4 SM120 kernel measurements (2026-11-25)

Evidence: `/srv/llm-cache/qwen38-flashnext/phase-a/results-20261125.json`
(timings) and `results-20261125-corrected.json` (corrected alpha + SASS probe,
in progress). Harness: `bench_nvfp4_phase_a.py`, shape N=16384, K=2560
(real `in_proj_qkvz`, TP=1), LKG stack torch 2.13.0+cu130 / FI 0.6.17.

## Median latency (ms)

`native total` = activation FP4 quant + `mm_fp4:b12x` — the two calls the
engine actually makes per prefill chunk.

| M | fp8 | bf16 | GEMV | b12x | cutlass | cudnn | quant | native total |
|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| 1 | 0.056 | 0.031 | 0.055 | 0.163 | 0.189 | 0.246 | 0.125 | 0.288 |
| 2 | 0.065 | 0.039 | 0.075 | 0.140 | 0.145 | 0.227 | 0.146 | 0.286 |
| 4 | 0.063 | 0.038 | 0.067 | 0.140 | 0.147 | 0.222 | 0.138 | 0.278 |
| 8 | 0.063 | 0.040 | 0.068 | 0.147 | 0.146 | 0.224 | 0.136 | 0.283 |
| 16 | 0.061 | 0.041 | 0.114 | 0.254 | 0.215 | 0.320 | 0.137 | 0.391 |
| 32 | 0.060 | 0.045 | n/a | 0.146 | 0.247 | 0.329 | 0.145 | 0.291 |
| 64 | 0.057 | 0.041 | n/a | 0.184 | 0.243 | 0.274 | 0.273 | 0.457 |
| 128 | 0.046 | 0.059 | n/a | 0.152 | 0.145 | 0.228 | 0.162 | 0.314 |
| 256 | 0.061 | 0.084 | n/a | 0.148 | 0.149 | 0.217 | 0.144 | 0.292 |
| 512 | 0.098 | 0.139 | n/a | 0.163 | 0.156 | 0.234 | 0.148 | 0.311 |
| 1024 | 0.170 | 0.243 | n/a | 0.351 | 0.311 | 0.577 | 0.239 | 0.589 |
| 2048 | 0.314 | 0.547 | n/a | 0.437 | 0.491 | 0.792 | 0.336 | 0.774 |
| 4096 | 0.599 | 0.961 | n/a | 0.643 | 0.680 | 0.909 | 0.505 | 1.148 |
| 8192 | 1.111 | 1.836 | n/a | **1.017** | 1.106 | 1.230 | 0.400 | 1.417 |

## Findings

1. **Small M belongs to the GEMV / dequant path.** For M<=16 the qualified
   W4A16 GEMV costs 0.055–0.114 ms; the native quant+GEMM needs 0.28–0.39 ms
   (2.5–5x more). This is the mechanism behind the 7x `acc` slowdown: the
   un-gated native path was applied to short/medium sequential requests.
2. **Native only beats the BF16 reference at the largest chunk.** At M=8192
   native total 1.417 ms vs bf16 1.836 ms (−23 %); at M=128–4096 it is 1.2–5.3x
   slower than bf16 and always slower than FP8. The engine's own control path
   adds a dequant step, so its real crossover is earlier than the bare bf16
   reference; a gated screen must measure it.
3. **Backend choice:** `b12x` is fastest at M=8192 (1.017 vs cutlass 1.106,
   cudnn 1.230), matching its SM120-specific `MmaMXF4NVF4Op`. `cutlass` is
   marginally better at M=32/128 but never changes the verdict. `cudnn` is
   consistently worst. Choose `b12x` for the candidate screen.
4. **CUDA graph replay:** OK for `mm_fp4:b12x` and FP8 at M=1 and M=8192.
5. **Native MMA proven in SASS:** `cuobjdump -sass` on FlashInfer's JIT
   `fp4_gemm_cutlass_sm120.so` finds 4736 ×
   `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X` (native block-scaled FP4 MMA,
   not `tcgen05`/TMEM) — SM120 route is real.
6. **Numerics:** the first results JSON used a wrong `alpha` (1/gs_act only,
   missing the weight global scale `gs≈0.0021`), producing ~500x inflated
   outputs. With the engine convention `alpha=(1/gs_act)*gs`, M=128 relative
   L2 error is 0.134 (cosine 0.991) vs FP8 0.038 (cosine 0.9993). The corrected
   rerun (`results-20261125-corrected.json`) confirms finite outputs and the
   same SASS result; its `mean_rel` column is dominated by near-zero reference
   elements and must NOT be read as an accuracy verdict. The accuracy suite (240/222 vs 241/218) remains
   the quality gate, not this synthetic-random probe.

## Gate decision for the next candidate

- Backend: **`b12x`** (explicit, no `auto`).
- `SGLANG_NVFP4_DENSE_PREFILL_NATIVE_MIN_M=**1024**`: small/medium sequential
  requests keep the GEMV/dequant path (fixing the `acc` regression), while
  8192-token prefill chunks stay on native (preserving the +21–28 % cold-prefill
  gain). This is a diagnostic screen value, not a final production threshold.
- No promotion until the assembled G-DENSE group is measured.
