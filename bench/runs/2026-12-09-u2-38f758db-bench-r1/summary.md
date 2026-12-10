# Benchmark Summary

- **Run:** `2026-12-09-u2-38f758db-bench-r1`
- **UTC:** `2026-12-09T21:02:28Z`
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
| C1 | 48/48 | 235.7 | 296.3 | 237.9 |
| C2 | 48/48 | 340.3 | 199.9 | 244.2 |
| C4 | 48/48 | 482.0 | 144.4 | 246.5 |
| C6 | 48/48 | 530.4 | 107.0 | 264.6 |
| C8 | 48/48 | 582.9 | 89.8 | 275.8 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 4929/6167/6611 |
| 8000 | 8 | 13265/13548/13771 |
| 16000 | 8 | 13627/13785/13978 |
| 32000 | 8 | 13851/14005/14138 |
| 64000 | 8 | 13767/13910/13997 |
