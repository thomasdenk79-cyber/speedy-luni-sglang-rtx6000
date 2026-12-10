# U2-31 enabled screening

## Decision

`HOLD-REWORK` for `QFN-U2-MOE` as a performance feature. The opt-in route boots, captures CUDA graphs, and completes 48/48 requests at C1 and C8, but is approximately 90% slower than the accepted G2 baseline. Do not broaden or enable the route by default.

## Identity

- Candidate: `fde4f4ffd0ad0f77733a774f2d1a4fb77ec6ee01`
- Branch: `u2/u31-hb`
- Container/port: `speedy-prod` / `30000`
- `SGLANG_SM120_LOWM_MOE=1`
- Image: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Measurement: `bench/runs/2026-12-10-u2-31-c1-c8-r1/`

## Observed screen

| Level | Accepted G2 B | U2-31 enabled | Ratio |
|---:|---:|---:|---:|
| C1 aggregate tok/s | 242.4 | 40.8 | 0.168 |
| C8 aggregate tok/s | 624.8 | 61.7 | 0.099 |

Both U2-31 levels completed 48/48 without OOM or server failure. The severe decode regression is therefore a performance diagnosis, not a reliability failure. The candidate remained healthy and served path-hit logs in eager and captured modes through M=52.

## Failure mode

The isolated kernels satisfy their numerical/CUDA-graph tests, but the integrated W4A16 low-M path cannot meet stock CUTLASS decode throughput. The next proof must isolate FC1/FC2 launch cost, expert grouping, and output-finalization cost at M=1,4,8,16,32, and 52 before another live screen.

## Next step

1. Reboot the same immutable `fde4f4ffd0ad` head with `SGLANG_SM120_LOWM_MOE=0` to retain stock fallback service and confirm the regression belongs to the opt-in path.
2. Run a shorter matched C1/C8 stock-control screen on that same engine image.
3. Add kernel microbenchmarks for the low-M implementation; do not move `QFN-U2-MOE` to ACCEPT.
4. Keep the feature default-off and branch-local.
