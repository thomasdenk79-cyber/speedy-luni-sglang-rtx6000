# Benchmark Summary

- **Run:** `2026-12-10-u2-cor-stock-warmup-r1`
- **UTC:** `2026-12-10T18:24:45Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C2, C4, C8
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `a4751e2bbffdd25e260f444c28fed07b37fbc122`
- Engine source: `/srv/community-repos/speedy-wt/U2-cor`
- Image tag: `localhost/speedy-nightly-base:47c790c8`
- Image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `127`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C1 | 48/48 | 245.1 | 304.5 | 176.4 |
| C2 | 48/48 | 323.1 | 218.9 | 186.4 |
| C4 | 48/48 | 446.5 | 145.8 | 195.1 |
| C8 | 48/48 | 621.5 | 95.0 | 209.5 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 4943/5280/8239 |
| 8000 | 8 | 10946/11300/14289 |
| 16000 | 8 | 12482/12623/14215 |
| 32000 | 8 | 13519/13549/13582 |
| 64000 | 8 | 5281/13843/13895 |
