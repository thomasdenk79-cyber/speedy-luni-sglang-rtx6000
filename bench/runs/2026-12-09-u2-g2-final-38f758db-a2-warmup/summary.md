# Benchmark Summary

- **Run:** `2026-12-09-u2-g2-final-38f758db-a2-warmup`
- **UTC:** `2026-12-09T23:05:04Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C2, C4, C8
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
| C1 | 48/48 | 236.1 | 292.6 | 182.3 |
| C2 | 48/48 | 348.8 | 209.9 | 207.6 |
| C4 | 48/48 | 484.9 | 144.7 | 210.6 |
| C8 | 48/48 | 620.2 | 92.3 | 229.8 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 7611/7740/7936 |
| 8000 | 8 | 12033/12449/12742 |
| 16000 | 8 | 12681/12966/13224 |
| 32000 | 8 | 13097/13315/13365 |
| 64000 | 8 | 13027/13102/13293 |
