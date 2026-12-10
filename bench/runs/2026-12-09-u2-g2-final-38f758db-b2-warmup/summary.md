# Benchmark Summary

- **Run:** `2026-12-09-u2-g2-final-38f758db-b2-warmup`
- **UTC:** `2026-12-09T22:41:41Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C2, C4, C8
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
| C1 | 48/48 | 244.5 | 304.9 | 183.2 |
| C2 | 48/48 | 360.4 | 211.8 | 193.4 |
| C4 | 48/48 | 501.1 | 148.6 | 197.4 |
| C8 | 48/48 | 635.6 | 97.0 | 214.3 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 7869/8057/8372 |
| 8000 | 8 | 13712/13870/14059 |
| 16000 | 8 | 13907/13955/14058 |
| 32000 | 8 | 14200/14227/14246 |
| 64000 | 8 | 14046/14147/14172 |
