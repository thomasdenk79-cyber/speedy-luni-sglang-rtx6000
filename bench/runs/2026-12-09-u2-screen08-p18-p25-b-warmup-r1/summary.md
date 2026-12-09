# Benchmark Summary

- **Run:** `2026-12-09-u2-screen08-p18-p25-b-warmup-r1`
- **UTC:** `2026-12-09T10:23:32Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C2, C4, C8
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `eb9965565357c43c81540c9237c3adb7995ffb13`
- Engine source: `/srv/community-repos/speedy-wt/U2-p18-r2`
- Image tag: `localhost/speedy-nightly-base:47c790c8`
- Image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `120`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C1 | 48/48 | 237.4 | 304.9 | 209.5 |
| C2 | 48/48 | 271.6 | 197.9 | 284.0 |
| C4 | 48/48 | 396.0 | 131.3 | 296.2 |
| C8 | 48/48 | 528.7 | 80.2 | 356.0 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 3051/3927/4660 |
| 8000 | 8 | 9022/10599/13763 |
| 16000 | 8 | 11614/12080/13839 |
| 32000 | 8 | 12723/12895/13148 |
| 64000 | 8 | 4607/13334/13874 |
