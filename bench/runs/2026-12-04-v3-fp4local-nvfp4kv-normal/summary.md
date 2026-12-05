# Benchmark Summary

- **Run:** `2026-12-04-v3-fp4local-nvfp4kv-normal`
- **UTC:** `2026-12-04T23:35:16Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `flash-next`
- **Mode:** `live`
- **Cache state:** `cold`
- **Concurrencies:** C1, C4, C8
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `a75b64d1002965560cc97b55b147ba3dec99ea0d`
- Engine source: `/srv/community-repos/speedy-wt/V3`
- Image tag: `localhost/speedy-sglang-base:latest`
- Image digest: `sha256:d5f6d1cccc90cba06558ba7d179d6594a00e036644e4da72a6a9b98363b0edee`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `136`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C1 | 48/48 | 260.9 | 317.7 | 148.8 |
| C4 | 48/48 | 485.7 | 165.7 | 168.0 |
| C8 | 48/48 | 554.0 | 103.9 | 184.8 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 6337/6507/10282 |
| 8000 | 8 | 10807/10999/12577 |
| 16000 | 8 | 2000/8275/13071 |
| 32000 | 8 | 12527/12567/12591 |
| 64000 | 8 | 6141/12730/12789 |
