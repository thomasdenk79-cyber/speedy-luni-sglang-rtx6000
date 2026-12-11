# U2-31a qualification — 2026-12-11

## Contents

- Identity
- Gates and results
- Decision
- Next proof

## Identity

- Card: `U2-31a` stream-safe persistent Low-M MoE
- Candidate engine: `fe535a818ecd4d98d552ab65b4eee5fa32aefd15`
- Candidate branch: `wip/u2-lowm-stream-safe-20261211`
- Candidate mount: `/srv/community-repos/speedy-wt/U2-lowm-stream-safe`
- Runtime image ID: `13a05020f335f5633be2da5b59b53bf73af6f111d4444e2909019ae0e6ebffc8`
- Runtime image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Port/profile: 30000; 1,000,000 tokens; NVFP4 target KV; FP8 E4M3 draft KV; 0.92 static fraction; 4096 prefill chunk; HiCache 0.
- Route: `LOWM=0`, `PERSISTENT=0`, `V3=0`, `MTP_EMBED_TABLE=0`.
- Extension SHA-256: `b70c7ba38405057f4ba89148b8a5d330b714d58b648f141a9654cb754823f90c`.
- Immutable implementation reviews: MAI PASS/PASS and local Qwen PASS/PASS after rework; no P0-P3 findings.

## Gates and results

### Correctness and stream safety

Standalone Blackwell GPU gate: **PASS, 4/4, 36.167 s**.

Covered: exhaustive E4M3 BF16 conversion, M1/M8 eager and CUDA graph, 1,000 launches per stream, 1,000 graph replays, CTA counts 1/4/5, 30 s watchdogs, two concurrent streams, impossible-occupancy rejection, and persistent-versus-v2 determinism. The serving engine was stopped for this gate because its 1M-KV allocation left less than the fixtures' 800 MiB requirement.

### Stock-oracle timing

Result: **HOLD-REWORK**. Persistent completed 12 M=1/4/8 comparisons across eager/graph and L2 warm/evict, but was slower than stock in 11/12 cases. It was 0.797x stock only for M=4 eager/L2-warm; M=1 graph was 5.76x-6.06x stock. The comparison remains W4A16 custom arithmetic versus stock FP4xFP4 (`different-arithmetic`), so cosine/determinism are not exactness promotion evidence.

### Serving speed

Qualified warm-cache C1/C4 run: `2026-12-11-u2-g1-lowm-safe-stock-c1c4-r4`; 3 repeats, 144/144 requests at each level.

| Level | Aggregate min/median/max tok/s | Decode median tok/s | TTFT p50 ms |
|---:|---:|---:|---:|
| C1 | 233.3 / 233.7 / 235.0 | 287.1 | 177.1 |
| C4 | 485.6 / 487.1 / 491.6 | 145.1 | 196.5 |

Against controls C1 235.8 and C4 489.4 tok/s, this stock-off run is -0.9% and -0.5% respectively. It does not reach C1 >370 or C4 >=710 and is not evidence for persistent enablement.

### Accuracy

Provenance-correct run completed with zero request errors on exact candidate SHA, 1M NVFP4 target KV and 250 samples per dataset/mode.

| Thinking | GSM8K | MMLU |
|---|---:|---:|
| on | 247/250, 98.8%, 95% CI 96.532-99.591 | 230/250, 92.0%, 95% CI 87.967-94.762 |
| off | 243/250, 97.2%, 95% CI 94.334-98.637 | 220/250, 88.0%, 95% CI 83.386-91.464 |

The earlier equal-size probe is excluded from promotion because its harness recorded the default A05 worktree SHA, even though container env named `fe535a818ecd`. The accepted artifact records `engine_sha_source=container:SGLANG_ENGINE_SHA`.

### Provenance fixes exercised

- Benchmark module probing now requires the configured LOWM extension only when LOWM is enabled; LOWM=0 stock runs do not fail on an unused configured path.
- Accuracy now records the validated full live `SGLANG_ENGINE_SHA`, falling back to `--engine` only when the container does not declare one.

## Decision

**HOLD-REWORK** for persistent enablement.

- Keep `SGLANG_SM120_LOWM_MOE=0` and `SGLANG_SM120_MOE_PERSISTENT=0`.
- Safety/correctness is qualified: 4/4 GPU stress tests and serving smoke pass.
- Timing fails the required performance gate; exact stock numerical parity remains an independent 31b requirement.
- The stock serving route remains usable with no material measured regression and the accuracy run completes without errors.

## Next proof

Profile persistent M=1 eager/graph scheduling and allocation first, using the same frozen stock oracle. Then test the cheapest implementation that can approach or beat 0.90x stock with exact stock arithmetic parity across M=1/4/8. Only after that qualify paired E2E C1/C4; do not enable the route solely from determinism or cosine evidence.

## Evidence

Committed sidecars are under `docs/u2/evidence/u2-31a-fe535a818ecd-20261211/`. Raw run output was retained under `/srv/llm-cache/speedy/u2/fe535a818ecd/`.
