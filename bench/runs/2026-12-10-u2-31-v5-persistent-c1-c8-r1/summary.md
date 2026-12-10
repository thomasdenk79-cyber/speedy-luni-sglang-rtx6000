# Benchmark Summary

- **Run:** `2026-12-10-u2-31-v5-persistent-c1-c8-r1`
- **UTC:** `2026-12-10T03:23:57Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C8
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `a2bb0b9d542f0d0eae7559125f844953b3d86f34`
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
| C1 | 48/48 | 80.4 | 122.6 | 231.4 |
| C8 | 48/48 | 66.0 | 9.1 | 859.4 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 3434/4094/7104 |
| 8000 | 8 | 9948/10313/13735 |
| 16000 | 8 | 11325/11642/13844 |
| 32000 | 8 | 12579/12950/13111 |
| 64000 | 8 | 4865/13479/13536 |
