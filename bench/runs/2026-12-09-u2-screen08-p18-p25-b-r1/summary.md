# Benchmark Summary

- **Run:** `2026-12-09-u2-screen08-p18-p25-b-r1`
- **UTC:** `2026-12-09T10:34:28Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:30000`
- **Model:** `qwen3.8-flash-next`
- **Mode:** `live`
- **Cache state:** `warm`
- **Concurrencies:** C1, C2, C4, C6, C8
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
| C1 | 48/48 | 246.4 | 305.3 | 172.2 |
| C2 | 48/48 | 351.1 | 208.8 | 186.2 |
| C4 | 48/48 | 419.1 | 134.4 | 368.0 |
| C6 | 48/48 | 517.3 | 108.5 | 279.9 |
| C8 | 48/48 | 580.8 | 87.1 | 269.2 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 7183/8594/8849 |
| 8000 | 8 | 14125/14181/14244 |
| 16000 | 8 | 13369/13935/14167 |
| 32000 | 8 | 13890/14363/14469 |
| 64000 | 8 | 14083/14273/14318 |
