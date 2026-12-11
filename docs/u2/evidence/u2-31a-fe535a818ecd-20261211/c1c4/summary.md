# Benchmark Summary

- **Run:** `2026-12-11-u2-g1-lowm-safe-stock-c1c4-r4`
- **UTC:** `2026-12-11T22:19:46Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C4
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `fe535a818ecd4d98d552ab65b4eee5fa32aefd15`
- Engine source: `/srv/community-repos/speedy-wt/U2-lowm-stream-safe`
- Image tag: `localhost/speedy-nightly-base:47c790c8`
- Image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `127`

## Concurrency results (all repeats pooled)

| Level | OK (sum) | Repeats | Aggregate tok/s min/med/max | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---|---:|---:|
| C1 | 144/144 | 3 | 233.3/233.7/235.0 | 287.1 | 177.1 |
| C4 | 144/144 | 3 | 485.6/487.1/491.6 | 145.1 | 196.5 |

## Prefill results (all repeats pooled)

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 24 | 5084/8230/8606 |
| 8000 | 24 | 9612/12479/12800 |
| 16000 | 24 | 11744/13538/13748 |
| 32000 | 24 | 12984/13689/13759 |
| 64000 | 24 | 13168/13367/13614 |
