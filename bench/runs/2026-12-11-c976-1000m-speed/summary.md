# Benchmark Summary

- **Run:** `2026-12-11-c976-1000m-speed`
- **UTC:** `2026-12-11T06:39:46Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `flash-next`
- **Mode:** `live`
- **Cache state:** `cold`
- **Concurrencies:** C1, C4
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `c9761b7670736e6bc6528d5b6bf2236b257f18e7`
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
| C1 | 144/144 | 3 | 229.9/230.7/231.7 | 283.8 | 183.7 |
| C4 | 144/144 | 3 | 373.4/477.9/478.4 | 142.8 | 201.7 |

## Prefill results (all repeats pooled)

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 24 | 4865/7747/8211 |
| 8000 | 24 | 9999/12328/12737 |
| 16000 | 24 | 11900/13733/13878 |
| 32000 | 24 | 12743/13666/13892 |
| 64000 | 24 | 13180/13633/13757 |
