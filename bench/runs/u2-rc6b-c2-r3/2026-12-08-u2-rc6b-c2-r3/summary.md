# Benchmark Summary

- **Run:** `2026-12-08-u2-rc6b-c2-r3`
- **UTC:** `2026-12-08T19:03:54Z`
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
| C2 | 48/48 | 370.4 | 213.0 | 150.5 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 9852/10341/10858 |
| 8000 | 8 | 13929/13989/14024 |
| 16000 | 8 | 14054/14114/14157 |
| 32000 | 8 | 14294/14319/14331 |
| 64000 | 8 | 14189/14225/14247 |
