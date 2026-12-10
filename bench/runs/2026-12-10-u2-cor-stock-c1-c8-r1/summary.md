# Benchmark Summary

- **Run:** `2026-12-10-u2-cor-stock-c1-c8-r1`
- **UTC:** `2026-12-10T18:35:20Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C2, C4, C6, C8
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
| C1 | 48/48 | 246.8 | 297.7 | 175.1 |
| C2 | 48/48 | 359.8 | 211.8 | 187.3 |
| C4 | 48/48 | 494.2 | 150.2 | 194.3 |
| C6 | 48/48 | 575.5 | 113.7 | 204.2 |
| C8 | 48/48 | 636.2 | 95.8 | 210.9 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 6984/8277/8609 |
| 8000 | 8 | 13589/14189/14267 |
| 16000 | 8 | 14047/14260/14313 |
| 32000 | 8 | 14374/14434/14457 |
| 64000 | 8 | 14305/14336/14365 |
