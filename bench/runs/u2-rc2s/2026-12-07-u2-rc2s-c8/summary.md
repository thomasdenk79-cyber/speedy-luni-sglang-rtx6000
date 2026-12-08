# Benchmark Summary

- **Run:** `2026-12-07-u2-rc2s-c8`
- **UTC:** `2026-12-07T23:57:20Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C8
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `b848f72ac89d97e9bbbd869e30031f59b56d321d`
- Engine source: `/srv/llm-cache/speedy/u2/parity-rc2`
- Image tag: `localhost/speedy-nightly-base:47c790c8`
- Image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `120`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C8 | 48/48 | 668.8 | 99.9 | 166.9 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 10751/10861/11151 |
| 8000 | 8 | 14216/14278/14290 |
| 16000 | 8 | 14352/14380/14397 |
| 32000 | 8 | 14516/14571/14589 |
| 64000 | 8 | 14432/14465/14491 |
