# Benchmark Summary

- **Run:** `2026-12-03-t002-mock-final`
- **UTC:** `2026-12-03T11:08:41Z`
- **Host:** `P16`
- **Target:** `http://127.0.0.1:39129`
- **Model:** `flash-next`
- **Mode:** `mock`
- **Cache state:** `cold`
- **Concurrencies:** C1, C2, C4, C6, C8, C10, C12
- **Requests per level:** `48`
- **Qualification:** `unqualified`

## Identity

- Engine SHA: `mock-engine`
- Engine source: `/home/z000g9hu/srv/community-repos/speedy-luni-sglang-rtx6000`
- Image tag: `mock`
- Image digest: `unknown`
- Checkpoint: `unknown`
- Checkpoint source: `unknown`
- Podman container: `mock`
- SGLANG_* variables: `0`

## Concurrency results

| Level | OK | Aggregate tok/s | Decode med tok/s | TTFT p50 ms |
|---:|---:|---:|---:|---:|
| C1 | 48/48 | 225.2 | 232.8 | 2.0 |
| C2 | 48/48 | 449.1 | 233.0 | 1.9 |
| C4 | 48/48 | 896.0 | 233.9 | 1.9 |
| C6 | 48/48 | 1345.9 | 236.4 | 1.7 |
| C8 | 48/48 | 1750.6 | 234.1 | 2.4 |
| C10 | 48/48 | 2039.0 | 231.9 | 3.1 |
| C12 | 48/48 | 2501.4 | 235.1 | 4.1 |

## Prefill results

| Target depth | Samples | pp tok/s min/med/max |
|---:|---:|---:|
| 2000 | 8 | 739243/990617/1241306 |
| 8000 | 8 | 2201140/2909483/4432875 |
| 16000 | 8 | 3429014/4478454/5412994 |
| 32000 | 8 | 6006470/7407295/12151801 |
| 64000 | 8 | 8810365/11481217/17765462 |
