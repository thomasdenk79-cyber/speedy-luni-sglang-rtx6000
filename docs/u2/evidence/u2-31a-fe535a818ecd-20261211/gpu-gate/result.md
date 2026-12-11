# U2-31a standalone GPU gate

- Candidate: `fe535a818ecd4d98d552ab65b4eee5fa32aefd15`
- Extension: `b70c7ba38405057f4ba89148b8a5d330b714d58b648f141a9654cb754823f90c`
- Execution: isolated test container, serving engine stopped, exact GPU exposed.
- Result: **PASS — 4/4** in 36.167s.

## Covered

- Exhaustive E4M3 conversion BF16 bits.
- M1/M8 persistent eager and CUDA graph correctness on two streams.
- 1,000 eager launches per stream.
- 1,000 graph replays per graph.
- CTA counts 1, 4 and 5 for M=1 finalize progress.
- 30-second stream watchdogs.
- Impossible persistent occupancy rejection.
- Persistent versus v2 stock behavior and determinism test.

## Not claimed

- No serving-time enablement; LOWM remains 0.
- No stock-oracle, E2E speed, or accuracy promotion claim.
- Live-server attempt was invalid for kernel qualification because the 1M-KV server left less than 0.8 GiB for required 800 MiB fixtures; the isolated GPU run is the valid proof.
