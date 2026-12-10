# Benchmark Summary

- **Run:** `2026-12-09-u2-g2-final-38f758db-a1-warmup`
- **UTC:** `2026-12-09T21:46:42Z`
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
| C1 | 48/48 | 238.4 | 298.6 | 190.1 |
| C2 | 48/48 | 350.2 | 202.2 | 203.3 |
| C4 | 48/48 | 476.5 | 138.2 | 210.2 |
| C8 | 48/48 | 616.3 | 93.9 | 234.3 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 7121/7274/7577 |
| 8000 | 8 | 11798/12450/12552 |
| 16000 | 8 | 12735/12887/12972 |
| 32000 | 8 | 13030/13134/13228 |
| 64000 | 8 | 12913/13038/13081 |
