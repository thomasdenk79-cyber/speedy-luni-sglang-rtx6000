# Benchmark Summary

- **Run:** `2026-12-09-u2-g2-final-38f758db-b1`
- **UTC:** `2026-12-09T22:24:44Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C2, C4, C6, C8
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `38f758db5c39a5b127227c6d03a8d7f749935ef5`
- Engine source: `/srv/community-repos/speedy-wt/U2-p18-r2`
- Image tag: `localhost/speedy-nightly-base:47c790c8`
- Image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `121`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C1 | 48/48 | 242.4 | 301.6 | 180.3 |
| C2 | 48/48 | 361.1 | 212.8 | 193.2 |
| C4 | 48/48 | 504.6 | 150.2 | 197.8 |
| C6 | 48/48 | 565.7 | 113.4 | 210.4 |
| C8 | 48/48 | 624.8 | 95.1 | 216.6 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 7142/7920/8287 |
| 8000 | 8 | 13770/13982/14096 |
| 16000 | 8 | 13947/14021/14128 |
| 32000 | 8 | 14168/14285/14307 |
| 64000 | 8 | 14058/14147/14338 |
