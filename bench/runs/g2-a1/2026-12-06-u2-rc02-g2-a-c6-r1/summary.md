# Benchmark Summary

- **Run:** `2026-12-06-u2-rc02-g2-a-c6-r1`
- **UTC:** `2026-12-06T19:49:52Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C6
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `071fe46a3c547d8813c89f9b7c2ef2cc6a19560d`
- Engine source: `/srv/community-repos/speedy-wt/A05`
- Image tag: `localhost/speedy-sglang-base:latest`
- Image digest: `sha256:d5f6d1cccc90cba06558ba7d179d6594a00e036644e4da72a6a9b98363b0edee`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `116`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C6 | 48/48 | 598.8 | 120.9 | 175.1 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 8992/9392/9865 |
| 8000 | 8 | 12753/13047/13343 |
| 16000 | 8 | 13145/13392/13526 |
| 32000 | 8 | 13429/13591/13657 |
| 64000 | 8 | 13363/13481/13516 |
