# Benchmark Summary

- **Run:** `2026-12-07-u2-rc2s-c2`
- **UTC:** `2026-12-07T23:35:54Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C2
- **Requests per level:** `48`
- **Qualification:** `qualified`

## Identity

- Engine SHA: `b848f72ac89d97e9bbbd869e30031f59b56d321d`
- Engine source: `/srv/llm-cache/speedy/u2/parity-rc2`
- Image tag: `localhost/speedy-nightly-base:47c790c8`
- Image digest: `sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a`
- Checkpoint: `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`
- Checkpoint source: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Podman container: `speedy-prod`
- SGLANG_* variables: `120`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C2 | 48/48 | 358.1 | 213.6 | 156.2 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 8872/10425/10816 |
| 8000 | 8 | 14096/14289/14334 |
| 16000 | 8 | 14247/14313/14358 |
| 32000 | 8 | 14507/14539/14545 |
| 64000 | 8 | 14402/14436/14444 |
