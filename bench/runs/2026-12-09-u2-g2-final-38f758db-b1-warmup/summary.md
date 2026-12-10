# Benchmark Summary

- **Run:** `2026-12-09-u2-g2-final-38f758db-b1-warmup`
- **UTC:** `2026-12-09T22:14:24Z`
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
| C1 | 48/48 | 242.6 | 299.5 | 182.5 |
| C2 | 48/48 | 361.8 | 213.5 | 190.2 |
| C4 | 48/48 | 502.7 | 149.0 | 197.2 |
| C8 | 48/48 | 634.6 | 95.8 | 215.6 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 7342/7843/8087 |
| 8000 | 8 | 13543/13912/14061 |
| 16000 | 8 | 13934/13992/14042 |
| 32000 | 8 | 14152/14222/14298 |
| 64000 | 8 | 14084/14126/14155 |
