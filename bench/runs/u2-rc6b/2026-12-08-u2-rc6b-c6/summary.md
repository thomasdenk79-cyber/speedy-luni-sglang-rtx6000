# Benchmark Summary

- **Run:** `2026-12-08-u2-rc6b-c6`
- **UTC:** `2026-12-08T18:15:49Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C6
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `9dbd74c2238141aae65389b50d528d5e7658f95d`
- Engine source: `/srv/llm-cache/speedy/u2/parity-rc6b`
- Image tag: `localhost/speedy-nightly-base:47c790c8`
- Image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `120`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C6 | 48/48 | 578.0 | 118.6 | 164.7 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 5759/11007/11285 |
| 8000 | 8 | 12819/13495/14116 |
| 16000 | 8 | 12026/13784/14218 |
| 32000 | 8 | 14300/14346/14363 |
| 64000 | 8 | 11624/13443/14120 |
