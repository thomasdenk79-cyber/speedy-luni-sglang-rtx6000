# Benchmark Summary

- **Run:** `2026-12-06-u2-rc02-g2-b-c2-r1`
- **UTC:** `2026-12-06T20:28:59Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C2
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
| C2 | 2/48 | 0.0 | 20.5 | 11774.2 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 2519/4274/5673 |
| 8000 | 8 | 11452/12824/13429 |
| 16000 | 8 | 13916/14325/14353 |
| 32000 | 8 | 11737/14458/14548 |
| 64000 | 8 | 11835/12596/14424 |
