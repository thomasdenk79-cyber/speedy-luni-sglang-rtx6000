# U2-31a persistent stock-oracle gate

- Candidate: `fe535a818ecd4d98d552ab65b4eee5fa32aefd15`
- Extension: `b70c7ba38405057f4ba89148b8a5d330b714d58b648f141a9654cb754823f90c`
- Exact shapes: M=1,4,8; eager and CUDA graph; L2 warm and evict.
- Route: `uniform-512`, TOPK=10, E=512, H=2560, I=640.
- Timing: 10 warmup, 5 rounds, 20 iterations, stock FlashInfer FP4 route versus custom W4A16 route.
- Result: **HOLD-REWORK — persistent remains default-off**.

## Evidence

The 12 exact comparisons completed. Persistent was slower than stock in 11/12 cases; the only win was M=4/eager/L2-warm at 0.797x stock time. No sustained <=0.90x requirement is met.

| M | execution | L2 | custom ms | stock ms | ratio |
|---:|---|---|---:|---:|---:|
| 1 | eager | warm | 0.464608 | 0.202496 | 2.294x |
| 1 | eager | evict | 0.470016 | 0.090112 | 5.216x |
| 1 | graph | warm | 0.458928 | 0.075728 | 6.060x |
| 1 | graph | evict | 0.462848 | 0.080352 | 5.760x |
| 4 | eager | warm | 0.201312 | 0.252544 | 0.797x |
| 4 | eager | evict | 0.230400 | 0.148992 | 1.546x |
| 4 | graph | warm | 0.201040 | 0.118512 | 1.696x |
| 4 | graph | evict | 0.223232 | 0.136192 | 1.639x |
| 8 | eager | warm | 0.387328 | 0.360224 | 1.075x |
| 8 | eager | evict | 0.412672 | 0.250880 | 1.645x |
| 8 | graph | warm | 0.386976 | 0.226880 | 1.706x |
| 8 | graph | evict | 0.407552 | 0.237568 | 1.716x |

## Decision

- Keep `SGLANG_SM120_MOE_PERSISTENT=0` and `SGLANG_SM120_LOWM_MOE=0`.
- Correctness/stress proof passes, but performance proof fails the enablement threshold.
- Do not claim parity: custom arithmetic is W4A16 and stock arithmetic is FP4xFP4 (`comparison_class=different-arithmetic`); cosine is approximately 0.9863-0.9869.
- Next proof: profile persistent scheduling/allocation and compare 0.90x stock target per shape, starting with M=1 where warm/evict graph ratios are 6.06x/5.76x.
