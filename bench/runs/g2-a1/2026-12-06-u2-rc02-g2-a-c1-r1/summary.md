# Benchmark Summary

- **Run:** `2026-12-06-u2-rc02-g2-a-c1-r1`
- **UTC:** `2026-12-06T19:28:11Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1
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
| C1 | 48/48 | 245.5 | 293.3 | 142.1 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 8863/9328/9516 |
| 8000 | 8 | 12583/12882/13278 |
| 16000 | 8 | 13254/13373/13459 |
| 32000 | 8 | 13517/13551/13600 |
| 64000 | 8 | 13397/13455/13518 |
