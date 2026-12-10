# Benchmark Summary

- **Run:** `2026-12-10-u2-31-v5-persistfix-c1-c8-r2`
- **UTC:** `2026-12-10T04:57:11Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C8
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `6d9696f0fd5c6fdc9a155e629edd367e7f1c326c`
- Engine source: `/srv/community-repos/speedy-wt/U2-hb31-v5`
- Image tag: `localhost/speedy-nightly-base:47c790c8`
- Image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `127`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C1 | 48/48 | 175.8 | 185.9 | 190.4 |
| C8 | 48/48 | 426.8 | 87.0 | 225.9 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 4701/4765/7533 |
| 8000 | 8 | 10197/11182/14172 |
| 16000 | 8 | 11983/12199/13979 |
| 32000 | 8 | 13041/13178/13332 |
| 64000 | 8 | 5074/13614/13656 |
