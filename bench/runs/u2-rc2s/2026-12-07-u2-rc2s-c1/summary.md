# Benchmark Summary

- **Run:** `2026-12-07-u2-rc2s-c1`
- **UTC:** `2026-12-07T23:28:19Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1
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
| C1 | 48/48 | 229.7 | 284.6 | 141.4 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 10216/10527/10669 |
| 8000 | 8 | 14148/14314/14336 |
| 16000 | 8 | 14226/14352/14386 |
| 32000 | 8 | 14472/14532/14579 |
| 64000 | 8 | 14422/14444/14470 |
