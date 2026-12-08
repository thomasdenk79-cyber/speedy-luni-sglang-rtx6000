# Benchmark Summary

- **Run:** `2026-12-08-u2-rc6b-c2-r2`
- **UTC:** `2026-12-08T18:56:48Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C2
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
| C2 | 48/48 | 361.5 | 211.9 | 159.4 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 9740/10324/10825 |
| 8000 | 8 | 13989/14096/14160 |
| 16000 | 8 | 14150/14177/14211 |
| 32000 | 8 | 14301/14333/14370 |
| 64000 | 8 | 10420/14117/14244 |
