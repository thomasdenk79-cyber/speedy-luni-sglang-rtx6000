# Benchmark Summary

- **Run:** `2026-12-11-2026-12-11-u2-arm-b-c88-1040m-chunk4096-silu-inplace-c1-c4-r3`
- **UTC:** `2026-12-11T00:43:08Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C4
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `c883073484e8ba2d85ace97de49c872dff2febbd`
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
| C1 | 48/48 | 241.9 | 295.1 | 176.4 |
| C4 | 48/48 | 488.2 | 145.8 | 194.4 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 4214/5746/7970 |
| 8000 | 8 | 8684/12092/12797 |
| 16000 | 8 | 13348/13647/13683 |
| 32000 | 8 | 13492/13665/13714 |
| 64000 | 8 | 13280/13545/13621 |
