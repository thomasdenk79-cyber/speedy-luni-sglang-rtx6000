# longcode — C4 long-context coding A/B

Decision A/B for Speedy vs a finished HyperBurst build at concurrency 4
(owner directive `astra-review.md`, `review-independent.md` §4). Four anonymized long code
contexts (150–200K tokens each), each with a bug-fix task and a continuation task, all four
running concurrently against one OpenAI-compatible endpoint.

## Build (CPU only, deterministic)

```bash
uv run --no-project --with tokenizers python bench/longcode/build_tasks.py
```

Builds `tasks/t1..t4/` from host packages in `/usr/lib/python3/dist-packages`:
`repo/` (anonymized `.py` snapshot with the injected bug), `check.py`/`check2.py` (hidden plain
asserts, `python check.py <repo>`), `solution{1,2}.diff` (reference, used only by `--dry-run`),
and `task.json` (sources, versions, licenses, bug original/injected, prompt token count).
The builder self-checks the oracle: bug fails `check.py`, fix passes, `check2.py` fails before
and passes after the reference feature. Without `tokenizers` it falls back to chars/3.6
(`token_method` in `task.json`).

| task | primary (renamed) | fillers | prompt tokens (Qwen3.8 tokenizer) |
|---|---|---|---|
| t1 | click 8.1.6 BSD-3 (`cmdtool`) | typer 0.9.0 MIT, colorama 0.4.6 BSD-3, pathspec 0.12.1 MPL-2.0 | 153.6K |
| t2 | pyparsing 3.1.1 MIT (`grammarlib`) | packaging 24.0, toml, tomli, PyYAML (MIT/Apache/BSD) | 169.8K |
| t3 | Jinja2 3.1.2 BSD-3 (`tmplengine`) | MarkupSafe 2.1.5 BSD-3, Babel 2.10.3 BSD-3 | 168.5K |
| t4 | markdown-it-py 3.0.0 MIT (`mdparse`) | mdurl, python-dateutil, idna, html5lib | 170.0K |

## Run (A/B/B/A)

```bash
# only during an agreed quiet window on the measured engine
python3 bench/longcode/run_ab.py --url http://HOST:PORT --model M --label speedy-A1 --out runs/lc/A1
python3 bench/longcode/run_ab.py --url ... --label hb-B1 --out runs/lc/B1
python3 bench/longcode/run_ab.py --url ... --label hb-B2 --out runs/lc/B2
python3 bench/longcode/run_ab.py --url ... --label speedy-A2 --out runs/lc/A2
python3 bench/longcode/run_ab.py --dry-run --label dry --out /tmp/opencode/lc-dry   # offline self-test
```

Both arms: `temperature 0`, `seed 0`, `stream`, `chat_template_kwargs.enable_thinking=false`,
`--max-tokens 8192`. Optional bearer from env `LONGCODE_API_KEY` (never logged). Restart the
engine (cold cache) before each run so A and B start equal.

Per task: turn 1 (issue) → apply ```diff with `patch -p1` in a temp copy → `check.py`; turn 2
appends the answer + follow-up issue (same prefix, cache reuse) → `check2.py`. Each stage has one
retry turn that feeds back the patch/test error.

## Metrics (`results.json`, `summary.md`, `metrics.jsonl`, `answers/`)

- `time_to_tested_patch_{1,2}_s`: client wall time from stage start until a patch passed its check
  (incl. retry); `null` on failure.
- `ttft_s`: request start → first non-empty `content`/`reasoning_content` delta.
- `prompt_tokens`, `completion_tokens`, `cached_tokens` (`usage.prompt_tokens_details.cached_tokens`;
  `null` if the server does not report it).
- `http_status`, `error`, `patch_applied`, `check_pass` per turn.
- Aggregate: `aggregate_tok_s` = Σ completion tokens / C4 batch wall; `cache_ratio` = Σ cached / Σ prompt;
  `errors`; `tasks_ok`.
- `metrics.jsonl`: `GET URL/metrics` sampled every 5 s (best effort).

## Limitations

- Bugs and features are small and single-function; tasks measure long-context serving more than
  deep reasoning. Quality differences show mostly as retries/failures.
- Anonymization renames package identifiers and strips author/URL/email text from comments and
  docstrings; URLs inside ordinary string literals are kept so code stays valid.
