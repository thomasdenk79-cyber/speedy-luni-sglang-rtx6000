# Accuracy harness (T003)

`tools/acc-run.sh [--label L]` runs GSM8K 250 (first 250 test items) + MMLU 250
(subject-stratified, seed 20261118) against `http://127.0.0.1:8001`, thinking ON
(`enable_thinking=true`, server-side chat template), greedy, max_tokens 8192, conc 8.
Output: `bench/runs/<date>-<label>/acc.json` (scores + identity), `acc.jsonl` (per item).
Data cache: `/srv/llm-cache/speedy/eval-data` (auto-fetched). Method derived from
`qwen38-flashnext-nvfp4-kv/scripts/acc-kv.py`, which ran with thinking OFF.

## Reference band (±4 items)
t15 campaigns (thinking OFF, same 250/250 subset method): gsm8k 240–245 /250,
mmlu 215–220 /250 (e.g. Q11 base 240/217, Q12 242/219).
A run passes if each score is within ±4 items of the reference for its task.
**No thinking-ON reference exists yet**: the first accepted thinking-ON run on the
G8 baseline sets the center; until then use 242 / 218 as provisional centers
(gsm8k 238–246, mmlu 214–222) and mark the run provisional.
Compare only same-method runs (never thinking ON vs OFF).
