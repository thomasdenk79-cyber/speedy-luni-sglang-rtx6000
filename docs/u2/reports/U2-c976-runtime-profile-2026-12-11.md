# U2 c976 runtime profile (2026-12-11)

## Identity

- Engine: `c9761b7670736e6bc6528d5b6bf2236b257f18e7` on `u2/upstream-20261211`
- Image: `localhost/speedy-nightly-base:47c790c8` / `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Exact serving profile: LOWM=0, 1.0M max tokens, reserve 0, QSA/NVFP4 KV, FP8 draft KV.
- Smoke: 20/20 requests, including 6,417-token prompt and slot reuse.

## Speed evidence

Three qualified BetterBench repeats completed at `bench/runs/2026-12-11-c976-1000m-speed/`.

| concurrency | aggregate t/s (r1/r2/r3) | median |
|---:|---:|---:|
| 1 | 230.743 / 229.912 / 231.748 | **230.743** |
| 4 | 373.380 / 478.352 / 477.891 | **477.891** |

C4 repeat 1 is a visible outlier (47.9% below repeats 2/3); preserve it, do not silently exclude it. C1 is below the 242.5 baseline at 1.16M, and C4 is below 499.5. The new upstream-rebased head is stable and identity-qualified, but not yet a speed acceptance.

## Profile attribution

40-step torch profiles at C1 and C4 show the next optimization order:

| concurrency | GPU busy | MoE | dense GEMM | HC mix | QSA |
|---:|---:|---:|---:|---:|---:|
| 1 | 95.8% | 31.5% | 37.7% | 12.4% | 2.0% |
| 4 | 99.3% | 43.9% | 29.9% | 9.9% | 2.1% |

Dominant kernels are the stock grouped CUTLASS MoE path, the SM120 MXFP8 dense GEMM, and `_hc_mix_persistent_kernel`. QSA is not the current decode bottleneck.

Evidence: `bench/runs/2026-12-11-c976-c1-profile/` and `bench/runs/2026-12-11-c976-c4-profile/`.

## LOWM donor decision

The donor register-direct FC2 experiment is not accepted: C_d=80 regresses from 0.570 ms (stock) to 0.848 ms (+48.7%). A hybrid that retains the stock SMEM FC2 path returns C_d=80 to 0.567 ms while preserving the donor E4M3 conversion optimization. Exact conversion is separately validated exhaustively (65,536 pairs, zero mismatches). Keep serving disabled until the complete stock-oracle M=1..64 and e2e C1/C4 gates pass.

## Next proof

1. Retain only the exact conversion + test-binding portion of U2-31q; do not land the regdirect FC2 path.
2. Complete stock-oracle microbench M=1,2,4,5,8,9,16,32,52,64.
3. Optimize the ranked stock MoE and dense GEMM paths one family at a time; QSA work is secondary.
4. Repeat a paired C1/C4 run after the next immutable candidate, preserving both the first-run and steady repeats.
