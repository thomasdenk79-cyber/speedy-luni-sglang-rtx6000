# Benchmark Summary

- **Run:** `2026-12-11-2026-12-11-u2-arm-b-c88-1160m-chunk4096-silu-inplace-c1-c4-r3`
- **UTC:** `2026-12-11T01:32:45Z`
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

## Concurrency results (all repeats pooled)

| Level | OK (sum) | Repeats | Aggregate tok/s min/med/max | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---|---:|---:|
| C1 | 144/144 | 3 | 242.1/242.5/243.0 | 295.9 | 173.7 |
| C4 | 144/144 | 3 | 498.4/499.5/504.5 | 147.8 | 193.2 |

## Prefill results (all repeats pooled)

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 24 | 7448/8543/8854 |
| 8000 | 24 | 11441/12282/13189 |
| 16000 | 24 | 9691/10731/11112 |
| 32000 | 24 | 8483/9253/9457 |
| 64000 | 24 | 1847/8491/8743 |
