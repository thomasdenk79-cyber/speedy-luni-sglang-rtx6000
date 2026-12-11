# Benchmark Summary

- **Run:** `2026-12-11-c0deb-1000m-stock-r2`
- **UTC:** `2026-12-11T09:43:31Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C4
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `c0deb365275464171a988dd492faeecf9029133c`
- Engine source: `/srv/community-repos/speedy-wt/U2-upstream-20261211`
- Image tag: `localhost/speedy-nightly-base:47c790c8`
- Image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `127`

## Concurrency results (all repeats pooled)

| Level | OK (sum) | Repeats | Aggregate tok/s min/med/max | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---|---:|---:|
| C1 | 144/144 | 3 | 232.1/232.4/234.5 | 283.8 | 177.3 |
| C4 | 144/144 | 3 | 402.7/436.9/481.0 | 143.0 | 202.7 |

## Prefill results (all repeats pooled)

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 24 | 5014/8338/8853 |
| 8000 | 24 | 9872/12768/13130 |
| 16000 | 24 | 11947/13696/13767 |
| 32000 | 24 | 12826/13691/13768 |
| 64000 | 24 | 13104/13524/13623 |
