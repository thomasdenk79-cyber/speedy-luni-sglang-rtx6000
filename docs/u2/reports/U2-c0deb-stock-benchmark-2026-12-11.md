# U2 c0deb stock benchmark control

## Hypothesis and identity

- Candidate: `c0deb365275464171a988dd492faeecf9029133c`
- Profile: 1,000,000 target NVFP4 KV, LOWM=0, 0.92 fraction, 4 running requests, chunk 4096, speculative 15/16, HiCache off, normal exact profile.
- Image: `localhost/speedy-nightly-base:47c790c8`, digest `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`.
- Checkpoint: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`.
- BetterBench: `d00ad5ec8098c06584a88ec3468bacd37d5ed098`.
- Evidence: `bench/runs/2026-12-11-c0deb-1000m-stock-r2/`.

## Results

| Metric | C1 | C4 |
|---|---:|---:|
| Completed | 144/144 | 144/144 |
| Aggregate repeat 1 | 232.080 | 402.748 |
| Aggregate repeat 2 | 234.534 | 436.929 |
| Aggregate repeat 3 | 232.422 | 480.964 |
| Aggregate median | 232.422 | 436.929 |
| Summary decode median | 283.8 | 143.0 |
| TTFT p50 | 177.3 ms | 202.7 ms |

Qualification passed with 156 metric samples, zero invalid samples, zero counter resets, and identical initial/final loaded-module snapshots by artifact hash. The module snapshot records the nine expected deleted Torch temporary exports explicitly; all persistent relevant modules were hashable and unchanged.

## Interpretation

- C1 is stable but far below the 369.9 t/s goal.
- C4 is 38.5% below the 710.2 t/s target and has material run-to-run spread (402.7–481.0 t/s).
- The prior `c976` C4 median was 477.891 t/s, so this `c0deb` control is 8.6% lower by median. The prior run had one 373.380 outlier; C4 remains nonstationary and needs donor A/B attribution, not another identical repeat.
- No qualification, quality, OOM, queue, or counter-reset failure was observed.

## Decision and next proof

**Result: qualified stock control; speed target HOLD-REWORK.** Keep LOWM=0. Proceed to the pinned HyperBurst donor A/B/B/A with the same 1.0M KV/C1/C4/48-request method. Do not enable 31q or infer a speed win from isolated kernels; compare whole-engine C1/C4, task quality, TTFT, stalls, OOM, and provenance first.
