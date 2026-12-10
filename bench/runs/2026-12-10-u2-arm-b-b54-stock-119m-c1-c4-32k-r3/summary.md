# Benchmark Summary

- **Run:** `2026-12-10-u2-arm-b-b54-stock-119m-c1-c4-32k-r3`
- **UTC:** `2026-12-10T22:10:20Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C4
- **Requests per level:** `48`
- **Qualification:** `failed`

## Identity

- Engine SHA: `b54ab2ad8b6d30fbf73803441638d1138e832734`
- Engine source: `/srv/community-repos/speedy-wt/U2-u31c`
- Image tag: `localhost/speedy-nightly-base:47c790c8`
- Image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `127`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C1 | 0/48 | 0.0 | unknown | unknown |
| C4 | 0/48 | 0.0 | unknown | unknown |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 0 | unknown |
| 8000 | 0 | unknown |
| 16000 | 0 | unknown |
| 32000 | 0 | unknown |
| 64000 | 0 | unknown |
