# Benchmark Summary

- **Run:** `2026-12-07-u2-g2-b4-c6`
- **UTC:** `2026-12-07T19:16:53Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C6
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `299b6b8d2f7359c7d3e460e84823e7115ff6417e`
- Engine source: `/srv/llm-cache/speedy/u2/fix-sparse-rs`
- Image tag: `localhost/speedy-nightly-base:47c790c8`
- Image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `117`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C6 | 48/48 | 582.2 | 117.7 | 171.5 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 9523/10483/10896 |
| 8000 | 8 | 14210/14282/14302 |
| 16000 | 8 | 14233/14363/14413 |
| 32000 | 8 | 14456/14516/14563 |
| 64000 | 8 | 14339/14421/14496 |
