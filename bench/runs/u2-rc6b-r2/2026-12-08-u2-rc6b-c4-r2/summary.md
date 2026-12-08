# Benchmark Summary

- **Run:** `2026-12-08-u2-rc6b-c4-r2`
- **UTC:** `2026-12-08T18:42:24Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C4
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
| C4 | 48/48 | 524.7 | 151.9 | 158.1 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 10421/10523/10848 |
| 8000 | 8 | 13967/14061/14119 |
| 16000 | 8 | 14098/14145/14183 |
| 32000 | 8 | 14241/14330/14362 |
| 64000 | 8 | 14210/14234/14244 |
