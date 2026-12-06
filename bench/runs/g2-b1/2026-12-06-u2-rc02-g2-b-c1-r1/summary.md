# Benchmark Summary

- **Run:** `2026-12-06-u2-rc02-g2-b-c1-r1`
- **UTC:** `2026-12-06T20:20:16Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `64728c8b62052ebfc6d288d0ce3ea722efb7c8da`
- Engine source: `/srv/llm-cache/speedy/u2/worktree-64728c8b620`
- Image tag: `localhost/speedy-nightly-base:47c790c8`
- Image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `117`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C1 | 48/48 | 200.8 | 251.7 | 169.7 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 2397/3843/5960 |
| 8000 | 8 | 8204/9471/13298 |
| 16000 | 8 | 10041/10925/13819 |
| 32000 | 8 | 11727/12418/12745 |
| 64000 | 8 | 6211/14029/14113 |
