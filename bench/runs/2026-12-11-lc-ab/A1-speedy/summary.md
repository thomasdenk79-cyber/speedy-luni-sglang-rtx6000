# longcode A/B — speedy-A1

model `qwen3.8-flash-next`, conc 4, url http://127.0.0.1:30000

| task | ok1 | ttp1 s | ok2 | ttp2 s | turns | TTFT s (per turn) | prompt | cached | out | errors |
|---|---|---|---|---|---|---|---|---|---|---|
| t1 | True | 52.81 | True | 3.05 | 2 | 13.39 / 1.19 | 307438 | 0 | 487 | 0 |
| t2 | True | 52.95 | False | - | 3 | 52.10 / 1.05 / 0.63 | 510128 | 0 | 283 | 0 |
| t3 | True | 52.77 | True | 2.08 | 2 | 39.57 / 1.03 | 337240 | 0 | 237 | 0 |
| t4 | True | 53.24 | True | 2.06 | 2 | 26.62 / 0.77 | 340393 | 0 | 418 | 0 |

## Aggregate

- label: speedy-A1
- model: qwen3.8-flash-next
- conc: 4
- batch_wall_s: 55.91
- completion_tokens: 1425
- aggregate_tok_s: 25.49
- prompt_tokens: 1495199
- cached_tokens: 0
- cache_ratio: 0.00
- errors: 0
- tasks_ok: 3
- tasks: 4
