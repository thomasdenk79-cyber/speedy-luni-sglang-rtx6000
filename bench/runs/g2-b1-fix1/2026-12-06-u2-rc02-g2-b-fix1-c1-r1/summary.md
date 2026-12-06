# Benchmark Summary

- **Run:** `2026-12-06-u2-rc02-g2-b-fix1-c1-r1`
- **UTC:** `2026-12-06T22:34:17Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `bcf1edc287f515fd91b841a01028cd0256a4327f`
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
| C1 | 0/48 | 0.0 | unknown | unknown |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 6277/6578/10915 |
| 8000 | 8 | 11489/11911/14235 |
| 16000 | 0 | unknown |
| 32000 | 0 | unknown |
| 64000 | 0 | unknown |
