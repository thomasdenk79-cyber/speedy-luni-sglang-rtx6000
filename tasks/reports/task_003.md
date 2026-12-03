TASK: T003  STATUS: PARTIAL
COMMITS: speedy-luni-sglang-rtx6000 main edd582e tools/acc-run.sh tools/acc_eval.py bench/ACCURACY.md tasks/reports/task_003.md
EVIDENCE: no live run; mock plumbing run /tmp/opencode/runs/2026-12-03-t003-mock/acc.json (3+3 items, all request errors, mock has no non-stream chat)
CHECKS: tools/acc-run.sh --help -> ok; item builder -> 250 gsm8k + 250 mmlu (seed 20261118) -> ok; mock run -> acc.json written with scores + identity; live run against :8001 -> NOT DONE (no server on 8001, GPU lock not taken)
NUMBERS: none live. Reference (t15, thinking OFF, same method): gsm8k 240-245/250, mmlu 215-220/250. Provisional band +-4 items documented; no thinking-ON reference yet.
OPEN / HYPOTHESIS: Acceptance needs one live run: start speedy-8001 under flock /srv/llm-cache/speedy/gpu.lock, then `tools/acc-run.sh --label <x>`. Method source acc-kv.py (from ~/orapg-lab-backup, read only) was thinking OFF; here enable_thinking=true, max_tokens 8192, final answer after </think>. Eval data auto-fetched to /srv/llm-cache/speedy/eval-data (gsm8k github raw, MMLU hendrycks data.tar). repo_index.sh helper was missing, so a private index was built manually.
RECHECK 2026-12-03: files present in HEAD edd582e (not yet pushed, origin/main differs); --help ok; no server on :8001 and speedy-8001 not running, so live acceptance run still NOT DONE. No tickets dispatched.
