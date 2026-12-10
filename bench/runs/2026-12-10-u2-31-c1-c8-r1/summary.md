# Benchmark Summary

- **Run:** `2026-12-10-u2-31-c1-c8-r1`
- **UTC:** `2026-12-10T01:27:31Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C8
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `fde4f4ffd0ad0f77733a774f2d1a4fb77ec6ee01`
- Engine source: `/srv/community-repos/speedy-wt/U2-hb31`
- Image tag: `localhost/speedy-nightly-base:47c790c8`
- Image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `123`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C1 | 48/48 | 40.8 | 44.4 | 247.2 |
| C8 | 48/48 | 61.7 | 9.0 | 854.8 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 3784/3906/5567 |
| 8000 | 8 | 9021/9559/12666 |
| 16000 | 8 | 11479/12045/13725 |
| 32000 | 8 | 12687/13107/13239 |
| 64000 | 8 | 4809/13567/13639 |
