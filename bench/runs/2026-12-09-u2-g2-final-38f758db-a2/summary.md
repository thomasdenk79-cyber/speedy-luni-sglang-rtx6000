# Benchmark Summary

- **Run:** `2026-12-09-u2-g2-final-38f758db-a2`
- **UTC:** `2026-12-09T23:15:35Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C2, C4, C6, C8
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
| C1 | 48/48 | 239.6 | 297.7 | 183.2 |
| C2 | 48/48 | 350.0 | 205.9 | 195.7 |
| C4 | 48/48 | 489.0 | 142.4 | 205.8 |
| C6 | 48/48 | 561.0 | 115.3 | 215.5 |
| C8 | 48/48 | 622.8 | 93.2 | 226.4 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 7195/7725/8239 |
| 8000 | 8 | 12643/12871/13179 |
| 16000 | 8 | 13008/13184/13258 |
| 32000 | 8 | 13296/13414/13457 |
| 64000 | 8 | 13241/13294/13321 |
