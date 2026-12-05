# U2 task cards — executor-proof plan

Architect/judge: Opus (parent session). Executor: cheap agent (`mai-code-2`). Plan rationale: `plan.md`. Sources: `reports/u2-gap.md`, `reports/u2-startup.md`, `reviews-2026-12-05/*`.

## Contents
- [0. Rules every executor must follow](#0-rules-every-executor-must-follow)
- [1. Key refs](#1-key-refs)
- [2. Method R: reference checkout](#2-method-r-reference-checkout)
- [3. Task cards](#3-task-cards)
- [4. Parent-only GPU cards](#4-parent-only-gpu-cards)
- [5. Report template](#5-report-template)

## 0. Rules every executor must follow
1. Work **only** in `/srv/community-repos/speedy-wt/U2` on branch `u2/next`. Check first: `git -C /srv/community-repos/speedy-wt/U2 branch --show-current` must print `u2/next`. Otherwise stop and report.
2. **Never:** `git push --force`, `git rebase`, `git reset --hard`, `git clean`, `git checkout .`, `git add -A`, `git add .`, edit another worktree, touch tags `freeze-20261205/*`, touch branches other than `u2/next`.
3. **Never** start/stop/restart containers, use the GPU, or touch port 30000 / `speedy-prod`. GPU cards (section 4) are parent-only.
4. Stage only paths named in your card: `git add -- <path> ...`. Before each commit: `git diff --cached --check` must be empty and `git diff --cached --stat` must list only your card's paths.
5. **One patch/feature = one commit** (owner rule). Never bundle unrelated features. Commit subject: `U2-<card>: <feature>` in English. Body: source ref/SHA. **Push after every commit** (backup): `git push origin u2/next` (plain push; if rejected: `git pull --ff-only` then push again; if that fails stop and report).
6. CPU tests: run with the engine image, no GPU, no network:
   ```bash
   podman run --rm --network none -v /srv/community-repos/speedy-wt/U2:/w:ro -w /w \
     -e PYTHONPATH=/w/python localhost/speedy-nightly-base:47c790c8 \
     python -m pytest -q -x -p no:cacheprovider <test paths>
   ```
   If the image tag is missing: `podman images | grep speedy` and use the nightly base image; note it in the report. Tests needing CUDA: skip them (`-m "not gpu"` or `-k`), list them in the report as "GPU-pending".
7. Static gate for every card: `python3 -m compileall -q python/sglang` (no output = pass) and `ruff check --select F821,F401 <changed .py files>` if ruff exists.
8. Unclear? **Do not guess.** Write the question into the report under "Open questions", finish what is unambiguous, stop.
9. Report file: `/srv/community-repos/speedy-luni-sglang-rtx6000/docs/u2/reports/<card>.md` (template section 5). Do not commit it; the parent commits reports. Nothing in `/tmp` except throwaway files.
10. OOM/memory: never remove or disable a path because it allocates a lot; note it as "memory hotspot" in the report.

## 0a. Model per card (cost-binding)
Every card runs on the **cheapest model that can do it reliably**. Escalate only after a documented failure (report "Open questions" / failed gate), one step at a time: `mai-code-2-flash` → `mai-code-2` → `claude-opus-5.5` → (`gpt-6.2-astra` / Fable 5.2 only for architecture or destructive special cases, never for routine gates).
| Card | Executor model | Reviewer | Why |
|---|---|---|---|
| A00 inventory | mai-code-2-flash | — | read + list |
| A01 path map | mai-code-2-flash | Opus judges in A02 | rule table, mechanical |
| A02 map review | **claude-opus-5.5** (parent) | — | architecture decision |
| A03–A09 Method R families | mai-code-2-flash | mai-code-2 (diff-vs-REF check) | `git checkout REF -- paths`, mechanical, self-verifying |
| A10 exact defaults | mai-code-2-flash | mai-code-2 | small shell edit |
| A11 boot timing + bench log | mai-code-2 | mai-code-2-flash | touches runtime code + bench tool |
| A12 protected fixes over REF | mai-code-2 | Opus if hunks do not fit | semantic re-port |
| B01–B06 cherry-picks | mai-code-2 | mai-code-2-flash | possible conflicts; >30 conflict lines → Opus |
| C01 launcher/caches | mai-code-2-flash | mai-code-2 | config |
| C02 shard filter (dedupe) | mai-code-2 | Opus spot-check | loader semantics |
| C03, C04, C06 | mai-code-2-flash | mai-code-2 | cherry-pick / grep |
| C05 GC hunks | mai-code-2 | mai-code-2-flash | partial hunk port |
| G1–G4 GPU/prod | **claude-opus-5.5** (parent) | — | prod ownership, judgment |
| D: ports of existing patches | mai-code-2 | mai-code-2-flash | |
| D: new kernels (wide-verify, small-M MXFP8, low-M MoE split from squash, qfuse) | **claude-opus-5.5** designs card + exactness test; mai-code-2 implements | Opus judge | numerics risk |
| Concept/plan review | **gpt-6.2-astra** (once per phase, not per card) | — | architecture only |

## 1. Key refs
| Name | SHA | Meaning |
|---|---|---|
| `upstream/main` base | `2b71d22d6a0` | U2 base (2026-12-05) |
| `REF` = `u1/merge-20261205` | `0bacb363cf5` | U1 merged onto 2b71d22; the **tree to reproduce** for F1/F2-U1 parts |
| `freeze-20261205/u1-sm120` | `54268da20e0` | U1 tip (history/blame only) |
| `freeze-20261205/t1-next` | `8230dfbfb6f` | T1: 4 Penny QSA/min_p commits |
| `freeze-20261205/t1-f-hyperboost-v3-exact` | `643e21d998f` | GDN AOT `6c0ed8d1bdc`, clone gate `643e21d998f` |
| `freeze-20261205/t1-f-wide-verify` | `82f68d91f50` | wide-verify |
| `freeze-20261205/t1-f-qfuse` | `35214f13171` | qfuse |
| `freeze-20261205/feat-v3-upstream-fixes` | `3982efcf070` | contains #55385 `23274b37674` |
| donor v3 | `6398fe0a08c`, squash `1e281be60db` | HyperBurst 04.12 |
| Penny 3.2 | `pennyroyal/pennyroyal-main-sm120-final` | Penny |

## 2. Method R: reference checkout
U1 code is already adapted to upstream inside `REF`. Instead of re-porting by hand, family commits copy **whole files** from `REF`:
```bash
cd /srv/community-repos/speedy-wt/U2
git checkout 0bacb363cf5 -- <path list of the family>
git add -- <same path list>
```
Verification per family: `git diff 0bacb363cf5 -- <path list>` must be **empty**. Files deleted in REF vs base: `git rm -- <path>` only if the card lists it.
Excluded from U2 (never copy): `.github/**`, root-level `*.md` of the donor (`FLASH_NEXT_FAST.md`, `RESULTS.md`, …), generated FlashInfer artifacts that fail `git diff --check`, anything the family map marks `EXCLUDE`.
Lossy switches stay in the code but **default OFF** (card U2-A10 fixes defaults).

**Protected U2 fixes (Method R would undo them; found in A00):** REF lacks two boot/memory fixes that exist on u2/next `09ce273be2d`:
1. `python/sglang/srt/arg_groups/kv_cache_hook.py`: QSA exemption for `--kv-cache-dtype nvfp4` (upstream moved the KV4 check; U1 lost it → most likely cause of U1's 0/48 no-log boot failure).
2. `python/sglang/srt/model_executor/pool_configurator.py`: QSA-specific NVFP4 pool sizing (REF over-counts dequant workspace/scales → likely OOM source).
Method R overwrites them; card **A12** re-applies them on top of REF. Never skip A12 before G1.

## 3. Task cards
Order is binding. A card starts only when its "Needs" are done (report exists and parent marked it ACCEPT in `docs/u2/status.md`).

### U2-A00 Stop hand-port, inventory current state (executor)
- Needs: —
- Do: `git log --oneline 2b71d22d6a0..u2/next`; for each commit list files. `git status --short`. Commit+push any already-made, compile-clean work as is; do not continue hand-porting.
- Done: report lists commits on u2/next and whether each file equals REF (`git diff --quiet 0bacb363cf5 -- <file> && echo SAME`).

### U2-A01 Family path map (executor, read-only)
- Needs: A00
- Do: `git diff --name-status 2b71d22d6a0 0bacb363cf5 > /tmp/opencode/u2-delta.txt` (throwaway). Classify **every** path into exactly one family by these rules (first match wins):

| Family | Path rules |
|---|---|
| EXCLUDE | `.github/**`; root `*.md`; `docs/**` of donor; files failing `git diff --check` in REF (`git diff --check 2b71d22d6a0 0bacb363cf5 -- <f>`) |
| F2-OVERLAY | `flashinfer-overlays/**` |
| F2-KERNELS | `python/sglang/kernels/**`, `sgl-kernel/**`, `python/sglang/jit*/**`, `**/csrc/**` |
| F2-MOE | `python/sglang/srt/layers/moe/**` |
| F2-SPEC | `python/sglang/srt/speculative/**` |
| F1-ATTN-KV | `python/sglang/srt/layers/attention/**`, `python/sglang/srt/mem_cache/**` |
| F1-LOADER | `python/sglang/srt/model_loader/**`, `python/sglang/srt/layers/quantization/**` |
| F1-MODEL | `python/sglang/srt/models/**`, `python/sglang/srt/configs/**`, other `python/sglang/srt/layers/**` |
| F1-RUNTIME | `python/sglang/srt/managers/**`, `model_executor/**`, `arg_groups/**`, `environ.py`, `server_args*.py`, `entrypoints/**`, `disaggregation/**`, `multimodal/**`, `utils/**`, other `python/sglang/srt/*` |
| LAUNCHER | `serve-fast.sh`, `docker/**`, `scripts/**` |
| TEST-<family> | `test/**`: assign to the family whose source it imports (grep the import); if unclear `TEST-UNSURE` |
| UNSURE | anything else |
- Output: `docs/u2/families-u2.tsv` in the **notes repo** working tree (columns: `status<TAB>path<TAB>family<TAB>feature<TAB>reason`; `feature` = short slug of the U1 feature the file belongs to, suggested from `git log --format=%s 2b71d22d6a0..0bacb363cf5 -- <path> | grep -v '^Merge' | head -3` (QFN/T0xx tags, subject keywords). A file touched by several features goes to the feature of its **largest** change; note the others in `reason`) + report with counts per family and the full UNSURE list.
- Done: every delta path appears exactly once (`wc -l` equals delta line count).

### U2-A02 Architect review of the map (parent)
- Parent resolves UNSURE/TEST-UNSURE, moves shared cross-cutting files, sets ACCEPT in `status.md`.

### U2-A03..A09 Apply families via Method R (executor, one card per family)
| Card | Family | Commit subject |
|---|---|---|
| A03 | F1-LOADER + its tests | `U2-A03: FP4-Local/ModelOpt mixed loader, CSF, PLE (from U1 REF)` |
| A04 | F1-ATTN-KV + tests | `U2-A04: QSA NVFP4 KV, Cake decode, FP8 scratch (from U1 REF)` |
| A05 | F1-MODEL + tests | `U2-A05: Qwen4Exp model paths, HC/GDN/PLE layers (from U1 REF)` |
| A06 | F1-RUNTIME + tests | `U2-A06: scheduler/runner/args/env (from U1 REF)` |
| A07 | F2-MOE + F2-KERNELS + tests | `U2-A07: SM120 NVFP4 MoE + kernels (from U1 REF)` |
| A08 | F2-OVERLAY | `U2-A08: FlashInfer overlays vt/vtoea (from U1 REF)` |
| A09 | F2-SPEC + LAUNCHER + tests | `U2-A09: adaptive MTP/spec + serve-fast (from U1 REF)` |
- For each family: **one commit per `feature`** of that family (Method R on that feature's paths only; subject `U2-A0x: <feature>`), compileall, push after each commit; CPU tests of the family at the end.
- Intermediate cards may not import cleanly (cross-family deps) — that is expected; record import errors, do not fix by editing code. After A09 the whole tree must import.
- Done (after A09): `git diff --stat 0bacb363cf5 u2/next -- python test sgl-kernel flashinfer-overlays` lists only EXCLUDE paths. CPU test suite `test/registered/unit/models/test_qwen4_exp*.py test/registered/unit/layers test/registered/unit/spec test/registered/unit/mem_cache` result recorded.

### U2-A12 Re-apply protected U2 fixes (executor: mai-code-2; Opus if hunks don't fit)
- Needs: A09
- Do: `git -C /srv/community-repos/speedy-sglang diff 0bacb363cf5 09ce273be2d -- python/sglang/srt/arg_groups/kv_cache_hook.py python/sglang/srt/model_executor/pool_configurator.py` → read it; port **only** the QSA-NVFP4 exemption and the QSA-specific pool sizing into the current files (now equal to REF, with more U1 code). Do not revert other REF content. Two commits (one per fix). Add/keep unit tests: arg parsing with QSA config + `--kv-cache-dtype nvfp4` does not raise; QSA NVFP4 pool sizing uses the QSA method.
- Done: CPU tests pass; report shows final hunks.

### U2-A10 Exact defaults + single mem-fraction (executor)
- Needs: A09
- Do in `serve-fast.sh` (path from A09): defaults `SGLANG_MOE_PRUNE_SINGLETON_TAU=${PRUNE_TAU:-0}`, `SGLANG_GDN_QKVZ_NVFP4=${GDN_QKVZ_NVFP4:-0}`, `SGLANG_HC_MIX2_FP8=${HC_MIX2_FP8:-0}`, `SGLANG_MOE_PRUNE_IN_PROLOGUE=${PRUNE_IN_PROLOGUE:-0}`. Mem fraction: one variable `WA_MEM_FRACTION`, default `0.85` (reduced test value until U2-4), no other `--mem-fraction-static` anywhere (grep and list). Print effective values at startup (`echo` of each to stderr).
- Reference for the lossy switch names: donor `37afa37` / `6398fe0` serve-fast `normal` edition (`git show 6398fe0a08c:<path to serve-fast.sh>`).
- Done: `grep -n 'PRUNE_SINGLETON_TAU\|GDN_QKVZ_NVFP4\|HC_MIX2_FP8\|mem-fraction' serve-fast.sh` shows only the new defaults; `bash -n serve-fast.sh` passes.

### U2-A11 Boot-phase timing + server log (executor)
- Needs: A10
- Do: ensure startup logs carry timestamps for: process start, target weights loaded, draft loaded, KV alloc, graph capture end, ready. Reuse donor `SGLANG_FRONT_TIMING` (`b3048f4361e`) if present in REF; else add `logger.info("U2-BOOT <phase> t=%.1f", time.monotonic()-T0)` at those points (one line each, no other change). In the notes repo `tools/bench-run.sh`: copy the server log into the run dir (`server.log`) and extract `U2-BOOT` lines into `boot.tsv`.
- Done: unit/grep proof of 6 marks; bench-run dry-run (`bash -n`).

### U2-B01..B06 Missing exact ports (executor; small, cherry-pick first)
For each: `git cherry-pick -x <sha>`; on conflict: resolve **only** by keeping both sides' intent, run tests; if conflict touches more than 30 lines → `git cherry-pick --abort`, report "needs architect".
| Card | Commit(s) | What |
|---|---|---|
| B01 | `356404c066b`, `3a07b99ff3b`, `2e7434e33d9`, `8230dfbfb6f` (in this order) | Penny 3.2 QSA syncs, graph page table, grouped MQA (flag), NEXTN min_p |
| B02 | `23274b37674` | #55385 NVFP4 KV no pool dequant |
| B03 | `d63dd6dd154` | FlashInfer #10149 scale stride (overlay) |
| B04 | `237ed6bc109`, `d1fb9784809` | adaptive MTP 3..15 fixes |
| B05 | `16d021db95d`..`0f562b16668` (4 commits, `git log --reverse --format=%H 16d021db95d^..0f562b16668`) | MTP embed table mapping fixes |
| B06 | `0248b5a15ec` | donor mixed draft-head LRU |

### U2-C01..C06 Startup (executor; exact, S)
| Card | Source | What | Note |
|---|---|---|---|
| C01 | launcher only | persistent cache mounts: `SGLANG_JIT_CACHE_DIR`, FlashInfer, Triton, `CUTE_DSL_CACHE_DIR`, inductor → `/srv/llm-cache/speedy/u2/` ; `--cuda-graph-bs` = 1..8 | in notes repo `container/run-u2.sh` (copy of `run-fast.sh`, engine `speedy-wt/U2`, container name `speedy-u2`, **port 30001**, never 30000) |
| C02 | Penny `47377f1` | MTP draft header-based shard filter | if A-cards already have `SGLANG_STARTUP_WEIGHT_SHARD_FILTER`, keep one implementation: Penny's, behind the same env name; report |
| C03 | `6c0ed8d1bdc` | GDN WY CuTe AOT cache | cherry-pick |
| C04 | `643e21d998f` | MoE shared-input clone gate | cherry-pick (runtime, exact) |
| C05 | HB `b3048f4361e` GC parts only | `SGLANG_LOAD_GC_FREEZE`, `SGLANG_IMPORT_GC_OFF`, `SGLANG_GRAPH_GC_COLLECT=once` | copy only GC hunks; list them |
| C06 | check presence | `SGLANG_STARTUP_CSF_FAST_DECODE`, `SGLANG_STARTUP_MTP_EMBED_TABLE_CACHE`, `SGLANG_STARTUP_AUTOTUNE_REPLAY` enabled in serve-fast | grep only; enable defaults =1 |

### U2-D cards (after first live bulk passes; parent writes them then)
Penny 3.2 rest (#189/#190/#197 loader, mamba guards, EOS guard flag), Lesilva 0005/0006 exact parts, HotRS, dynamic draft vocab, wide-verify, small-M MXFP8, low-M MoE from squash, qfuse, Penny SM12x runner, FI 0.7.5 bump, then lossy editions, then HiCache. Each new kernel gets its own microbench+exactness card.

## 4. Parent-only GPU cards
Executed by the parent, one GPU window each; prod is stopped only for the window and restored to T1/A05 afterwards (`/health` 200 check).
| Card | Needs | What | Gate |
|---|---|---|---|
| G1 | A11, A12, C01 | Boot `u2/next` via `run-u2.sh` (port 30001, prod stopped), FP4-Local, NVFP4 KV, MTP, graphs, `WA_MEM_FRACTION=0.85`. On failure: fix root cause from `server.log` (new executor card) and retry | `/health` 200, 20-request smoke, boot.tsv |
| G2 | G1 | Same boot: exact T1 ref ×3 (T1 with PRUNE_TAU=0, GDN_QKVZ_NVFP4=0, HC_MIX2_FP8=0, mem 0.85) and U2 ×3, ABBA order, C1–C8, accuracy (GSM8K subset), exactness diff | U2 ≥ T1 −1 %, no output diff beyond E1, CV recorded |
| G3 | B-cards, C-cards | one bulk live test of all B+C cards; bisect via flags on regression | no regression, boot time ↓ |
| G4 | G3 + owner OK | switch prod to U2 LKG tag `lkg/u2-<date>` | owner |

## 5. Report template
```markdown
# U2-<card> report
- Executor/model:
- Start/end SHA on u2/next:
- Commits: <sha> <subject> (source sha)
- Paths changed (count + list or tsv ref):
- Gates: diff --check / compileall / ruff / pytest (cmd + result)
- GPU-pending tests:
- Memory hotspots:
- Open questions (did not guess):
```
