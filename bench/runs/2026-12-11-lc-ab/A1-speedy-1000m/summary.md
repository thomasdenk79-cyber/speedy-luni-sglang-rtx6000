# longcode A/B — speedy-A1-1000m

model `qwen3.8-flash-next`, conc 4, url http://127.0.0.1:30000

| task | ok1 | ttp1 s | ok2 | ttp2 s | turns | TTFT s (per turn) | prompt | cached | out | errors |
|---|---|---|---|---|---|---|---|---|---|---|
| t1 | False | - | False | - | 4 | 29.84 / 1.18 / 1.02 / 0.62 | 615842 | 0 | 842 | 0 |
| t2 | True | 57.80 | False | - | 3 | 18.13 / 1.10 / 0.71 | 510416 | 0 | 769 | 0 |
| t3 | False | - | False | - | 4 | 43.17 / 1.48 / 1.17 / 0.68 | 675116 | 0 | 455 | 0 |
| t4 | True | 59.01 | True | 2.97 | 2 | 55.72 / 1.05 | 340417 | 0 | 466 | 0 |

## Aggregate

- label: speedy-A1-1000m
- model: qwen3.8-flash-next
- conc: 4
- batch_wall_s: 64.01
- completion_tokens: 2532
- aggregate_tok_s: 39.55
- prompt_tokens: 2141791
- cached_tokens: 0
- cache_ratio: 0.00
- errors: 0
- tasks_ok: 1
- tasks: 4
