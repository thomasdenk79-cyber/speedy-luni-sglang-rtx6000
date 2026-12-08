# Benchmark Summary

- **Run:** `2026-12-07-u2-rc2s-c4`
- **UTC:** `2026-12-07T23:43:07Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C4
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
| C4 | 48/48 | 514.8 | 154.2 | 159.8 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 9272/10426/10605 |
| 8000 | 8 | 14239/14298/14349 |
| 16000 | 8 | 14298/14351/14365 |
| 32000 | 8 | 14473/14528/14558 |
| 64000 | 8 | 14384/14440/14478 |
