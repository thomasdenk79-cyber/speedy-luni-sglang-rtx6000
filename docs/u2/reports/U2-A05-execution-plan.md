# U2-A05 execution plan (MODEL: PLE + HC + GDN) — read-only prepared 2026-12-05

Revisits `U2-A05-preflight.md` against the actual current `u2/wip`.

- BASE `2b71d22d6a0`; REF `0bacb363cf5`; A00 PLE `09ce273be2d`; A03 head `f018975ef34`;
  A04 ACCEPT `0e21d33605c` (`aeee62eb4d4` + `test_mamba_none_mode_sizing.py` defer — A05 paths untouched by A04
  except `environ.py` +20 lines, all five QSA switches; A04 did not touch any `models/`, `layers/hyperconnection`,
  `kernels/ops` A05 path).
- All hunk counts below re-measured at `0e21d` (HEAD): identical to the preflight's `f018975e` numbers for every
  A05 path (17 NOT-TOUCHED files ⇒ `HEAD..REF == BASE..REF`; shared files below).
- Family trailer on every commit: `Family: QFN-U2-MODEL`. Land to `u2/wip` (ungated backup); `u2/next` gate comes
  with the A04-style review. Host checks per commit: `py_compile`, `ruff --select F821,F401,F811,F841`,
  `git diff --check`. CPU gates run in image `13a05020f335` with `PYTHONPATH=/work/python` via
  `python -m unittest` (A03 pytest-in-image blocker does not block unittest-style `register_cpu_ci` tests).

## 0. Register re-tags before commit 1 (families-u2.tsv, 40 A05 rows verified)

1. `test/srt/layers/test_hc_{combine_fused,fused,mix2}.py`: COPY→DEFER together with their DEFER modules
   (`hc_{combine_fused,fused,mix2}_triton.py` are DEFER). Otherwise the A05 pytest gate imports missing modules.
2. `python/sglang/kernels/ops/qwen4_ple.py` COPY: **decision = COPY** in commit 1 together with
   `test/registered/.../test_qwen4_ple_fusion.py` marked GPU-pending (G1 list, never a CPU gate). Verified dead
   code at REF (no importer; duplicates BASE split modules). Alternative KEEP-BASE-DEFER stays open for the judge.
3. `test/registered/unit/layers/quantization/test_gdn_qkvz_nvfp4.py`: COPY + NEW-TEST follow-up adding
   `register_cpu_ci` + env round-trip assertions for the A05 key groups (per A02 environ gate).

## 1. Five vertical commits (land order; each import-closed on the running head)

### C1 — PLE (model + table + keys + tests)

Paths:
- PORT `python/sglang/srt/models/qwen4_exp.py` — 74 REF hunks, A05 MODEL symbol groups only
  (PLE: `_ple_table_is_nvfp4`, `_ple_rows_full_holds`, `_quant_config_marks_ple_fp8`,
  `_gather_ple_nvfp4_embedding_kernel`, `check_nvfp4_ple_complete`, `_copy_ple_rows_threaded`,
  `_alloc_torch_pinned_weight`, `_wait_for_host_weight`, `weight_scale_loader`, PLEEarly wiring
  `ple_early_requests`/`make_deferred_ple_copier` (hooks into the A03 `model_loader/ple_early*.py`, which are
  byte-identical to REF — do not re-copy), `SGLANG_RND_PLE_SIDE*` inert hooks, PLE load/verify hunks in
  `Qwen4ExpForConditionalGeneration` (C9–C14 regions)).
  EXCLUDE (do not port): `_QSA_INDEXER_OVERLAP_TOKEN_THRESHOLD` hunk (`@@ -125,0 +183,3`, A04), scope/runtime
  hunks `@@ -112,0 +127 @@ from sglang.srt.runtime_context`, `@@ -451,+802,9 mtp_draft_prefetch_filter`,
  `_rnd_ple_side_*` runtime-stream hunks if their consumer is A06 (judge at merge), and **two top-level import
  lines** `qwen4_exp_dense_fp8_quant_config` (modelopt, lands C5) and `speculative.vt_policy.validate_environment`
  (module absent at head; A06/A09). Their call-site hunks are not in C1's set, so dropping the two import lines is
  ruff-F401-clean; the same hunk is re-ported when C5/A06 adds the symbol (documented deviation, revert to REF
  layout at that time).
- PORT `python/sglang/srt/models/qwen4_exp_ple_table.py` — all 4 hunks (`@@ -128,2 +188,2`, `@@ -132,3 +192,2`,
  `@@ -141 +200`, plus THP/RSS hunk `@@ -144,0 +204,256`-family per tsv; HEAD==BASE for this file).
- PORT `python/sglang/srt/environ.py` — line-slice of hunk `@@ -385,15 +416,45 @@` only:
  `SGLANG_OPT_PLE_PINNED_HUGEPAGE` (+4 comment lines, consumer `qwen4_exp_ple_table.py`) and
  `SGLANG_PLE_COPY_THREADS` (consumer `qwen4_exp.py`). Do not take the whole hunk: `WEIGHT_READAHEAD*`,
  `WEIGHT_DIRECT_READ*`, `EXPERT_MAP_INDEX`, `MOE_BULK_LOAD*`, `LOAD_CHECKSUM*`, `LOAD_GC_FREEZE`,
  `BOOT_GC_TRACE`, `SWIZZLE_ON_DEVICE` are A06[RUNTIME]/A03; `SGLANG_STARTUP_CSF_FAST_DECODE` already at head
  (A00 `3f3def8`) — skip to avoid a duplicate declaration.
- COPY `python/sglang/kernels/ops/qwen4_ple.py` (REF bytes) + its GPU-pending test per §0.2.
- COPY tests: `test/registered/unit/models/test_qwen4_exp_ple_table.py`,
  `test/registered/unit/models/test_qwen4_exp_nvfp4_ple.py`.

CPU gates: `test_qwen4_exp_ple_table` (34 CPU), `test_qwen4_exp_nvfp4_ple`, plus already-live
`test_qwen4_ple_verify.py` and `test_qwen4_exp_ple_rows.py` (must stay green after the rewrite).
G1/GPU-pending (not gates): `test_qwen4_ple_fusion.py` (cuda_ci b200).

### C2 — HC (kernels + layer + keys + dispatch test)

- COPY `python/sglang/kernels/ops/elementwise/hc_mix.py` (118 L, new file; `kernels/ops/gemm/hc_mix.py` is
  BASE-upstream and has **zero** BASE..REF diff — do not touch), `python/sglang/srt/layers/hc_mix_triton.py`
  (290 L; its DEFER siblings import *it*, not the other way — safe),
  `test/registered/unit/layers/test_hc_combine_dispatch.py`, `test/registered/kernels/test_hc_mix_triton.py`
  (cuda_ci, ship with file, not a gate), `test/registered/kernels/benchmark/elementwise/bench_hc_combine.py`
  (bench, not a gate).
- PORT `python/sglang/kernels/ops/elementwise/hc_combine.py` (3), `python/sglang/kernels/jit/csrc/elementwise/hc_combine.cuh`
  (3, host-check syntax only; compile proof is G1), `python/sglang/srt/layers/hyperconnection.py` (19; new defs
  `HyperConnectionBase`, `GatedResidual`, `_dispatch_hc_combine`, `_hc_gate_early_mode`, `_hc_apply_mix_fused`,
  `_hc_layer_apply_fused`, `_combine_{single,split,fused,fused_supported}`).
  The DEFER-module imports (`hc_combine_fused_triton`) are function-local in REF (verified at 67/73) — C2 boots
  without the DEFER files.
- PORT `environ.py`: `class HCGateEarly(IntEnum)` (hunk `@@ -266,0 +274,14 @@`, needed by
  `SGLANG_HC_GATE_EARLY = EnvInt(HCGateEarly.OFF)`) + the five HC key lines with their comments from hunk
  `@@ -1666,6 +1747,37 @@`: `SGLANG_HC_MIX_CUDA`, `SGLANG_HC_COMBINE_SPLIT`, `SGLANG_HC_GATE_EARLY`,
  `SGLANG_HC_APPLY_MIX_FUSED`, `SGLANG_HC_LAYER_APPLY_FUSED`. Same hunk's `SGLANG_ENABLE_BF16_SPLITK_GEMM`,
  `SGLANG_BF16_GEMM_LOG_SHAPES`, `SGLANG_SHARED_GATE_EARLY` stay out (A06 GEMM/scopes);
  `SGLANG_OPT_GDN_FRONT_OVERLAP` goes to C5 (its only REF consumer is `qwen3_5.py:303`, an A05 file — this
  **amends the preflight's "all SGLANG_MTP/FRONT to A06" rule**, evidence: import-time `envs.…FRONT_OVERLAP.get()`).

CPU gate: `test_hc_combine_dispatch.py` (cpu_ci, base-a). py_compile covers the layer.

### C3 — GDN NVFP4 projection (quant module + fused proj + keys)

- COPY `python/sglang/srt/layers/quantization/gdn_qkvz_nvfp4.py` (235 L),
  `test/registered/unit/layers/quantization/test_gdn_qkvz_nvfp4.py` (manual CPU run; add `register_cpu_ci` in the
  §0.3 follow-up commit).
- PORT `python/sglang/kernels/ops/attention/triton_gdn_fused_proj.py` (8 hunks).
- PORT `environ.py` hunk `@@ -1465,6 +1529,8 @@`: both `SGLANG_GDN_QKVZ_NVFP4` and `SGLANG_GDN_QKVZ_NVFP4_CHECK`
  (pure 2-line add, default OFF).
  The only REF consumer `model_executor/model_runner.py` (hunk with `gdn_qkvz_nvfp4 import prepare`) is an
  A06[RUNTIME]+A09 row — **not** in A05; module stands unconsumed until then (flag default off).
- CPU gate: `test_gdn_qkvz_nvfp4.py`.

### C4 — GDN backends/mamba

- PORT `gdn_backend.py` (14), `linear/kernels/gdn_flashinfer.py` (9),
  `kernels/ops/mamba/causal_conv1d_triton.py` (8), `kernels/ops/mamba/mamba_state_scatter_triton.py` (2).
  GDN hunk filter: drop any hunk whose only consumer is A06's `model_runner`/front-overlap runtime wiring;
  `SGLANG_OPT_GDN_FRONT_OVERLAP` is **not** referenced in these four files (verified), so no key dependency here.
- COPY tests: `test/registered/unit/server_args/test_gdn_mtp_cache_mode.py` (cpu_ci — CPU gate),
  `test/registered/attention/unittests/gdn/test_recover_ssm_sm120.py`,
  `test/registered/kernels/ops/mamba/test_causal_conv1d_chain_parallel.py`,
  `test/srt/layers/test_gdn_wy_t16_strided.py`, `test/test_gdn_dsl_object_cache.py`,
  `test/test_gdn_prefill_warm.py` (all GPU-pending except mtp_cache_mode).

### C5 — model paths + dense-FP8 (closes the C1 import deviation)

- PORT `models/qwen3_5.py` (18), `qwen3_5_mtp.py` (5), `qwen3_next.py` (2), `qwen4_exp_mtp.py` (6),
  `qwen2_moe.py` (25), `layers/quantization/modelopt_quant.py` — only the 21 remaining dense-FP8/QAD hunks
  (`Qwen4ExpDenseFp8LinearMethod`, `_qwen4_exp_dense_fp8_*`, `_get_excluded_linear_method`,
  `qwen4_exp_dense_fp8_quant_config`; A03's CSF subset already landed at `3f3def8`; re-verify absent first).
- Re-port the two import lines into `qwen4_exp.py` (`qwen4_exp_dense_fp8_quant_config`; keep the `vt_policy`
  import deferred — its module is A06/A09, so that deviation stays open with a TODO marker at the C1 hunk).
- COPY `python/sglang/srt/qwen4_exp_dense_fp8.py` (116 L — required in the same commit: modelopt imports
  `QWEN4_EXP_DENSE_FP8_CATEGORIES/parse_*/select_*`), tests `test_qwen4_exp_mtp.py`,
  `test_qwen4_exp_dense_fp8.py` (cpu_ci), `test_qwen3_5_gdn_direct_layout_observability.py` (GPU-pending).
- PORT `environ.py`: from hunk `@@ -358,0 +385,27 @@`-group @+370 take only `SGLANG_MTP_ENTRY_FUSED`
  (REF consumer `qwen4_exp_mtp.py` — **amends** the blanket "all SGLANG_MTP_* = A06" rule; `SGLANG_MTP_PREFETCH*`,
  `SGLANG_MTP_INDEX_PLAN` stay A06, consumer = loader/weight_utils), plus `SGLANG_MTP_EMBED_TABLE`,
  `SGLANG_STARTUP_MTP_EMBED_TABLE_CACHE`, `SGLANG_OPT_GDN_FRONT_OVERLAP` (hunk @+1650/@+1747 slices; consumers
  `qwen4_exp_mtp.py` and `qwen3_5.py:303`, both A05).
- CPU gates: `test_qwen4_exp_mtp` (7), `test_qwen4_exp_dense_fp8`, and the A02 environ consumer assertions
  (flag-off default + one env round-trip per A05 key group, §0.3).

## 2. A00 `qwen4_exp.py` PLE conflict split (the only real conflict file)

A00 (`09ce273be2d`) = **18** hunks vs BASE (preflight said 17 — corrected). 3-way merge A00⊕BASE⊕REF yields
**exactly 14 conflict regions**; all resolve **take-REF** (REF is the semantic superset, verified line-by-line —
no A00-only content survives except formatting):

| # | Region (merged lines) | Resolution |
|---|---|---|
| C1 | 15 imports | take REF (`islice`, `Lock`, typing superset) |
| C2 | 206 `_ple_table_is_fp8` FP8-algo tuple | take REF (same set `{FP8, FP8_PB_WO, FP8_BLOCK_SCALES}` single-line) |
| C3 | 220 A00 `_ple_table_is_nvfp4` vs REF 256-L block | take REF (RND_PLE_SIDE switches + nvfp4 detection + `_quant_config_marks_ple_fp8` + gather kernel) |
| C4 | 1112 offload-embedding `NotImplementedError` guard | take REF (guard relocated into the meta-build branch below) |
| C5 | 1140 NVFP4 meta-build block | take REF (A00 block verbatim inside + guard) |
| C6 | 1281 nvfp4 scale-skip guard | take REF (A00-only line is the comment; keep comment if free) |
| C7 | 1735 host scale alloc | take REF (`allocate_ple_host_table` for scales) |
| C8 | 1800 `weight_scale_loader` | take REF (adds `_alloc_torch_pinned_weight`, `_wait_for_host_weight`, `weight_loader`) |
| C9 | 3859 `weight_scale_2` global-scale load | take REF (`ple_modules` lookup replaces A00 `buffers.get`; same finite>0 validation) |
| C10–C14 | 4131–4287 `copy_ple_rows` region | take REF (`weight` local + pinned-host path + threaded copy; A00 lines are the BASE-shaped subset) |

Residual-risk guard (A00 report finding stands): after C1 lands, run A12 review `git diff 09ce273be2d -- 
python/sglang/srt/models/qwen4_exp.py` and check that the removed lines are exactly the 14 conflict ours-sides;
plus negative greens at head: `_ple_table_is_nvfp4`, `check_nvfp4_ple_complete`,
`_gather_ple_nvfp4_embedding_kernel` exist today (2,2,2 occurrences, A00 subset) and must each be ≥ REF count
(3,2,2) afterwards. The protected A00 divergences (`pool_configurator.py`, `kv_cache_hook.py`) live in other
files and are **not** touched by any A05 path (verified: A05 file list excludes them).

## 3. No-DSA / no-A04 guarantee

- `families-u2.tsv` A05 rows contain **zero** dsa/qsa paths (scanned). The DSA tokenwise row is DEFER by A04
  (source defect: `dsa_indexer.py` imports undefined `QSA_VARIANT_TOKENWISE`); do not import it.
- Post-C1 negative check must be empty in the landed tree: `git grep -nE '_QSA_INDEXER_OVERLAP_TOKEN_THRESHOLD|QSA_VARIANT|dsa_' python/sglang/srt/models/`.
- A04's five landed QSA env switches and all `qsa/` + `mem_cache/` QSA code stay as landed; A05 does not edit
  `qwen_sparse_attn_backend.py` (A06), `memory_pool.py`, `kv_cache_configurator.py` (A04 residual audit owns them),
  `model_runner.py` (A06[A09]).

## 4. Blockers carried

- A03 pytest-in-image blocker (shared): unittest invocation works (A04 proved 7/7 via image `13a05020f335`);
  resolve pytest once for CI parity — same fix serves A05.
- Row re-tags §0.1 must be committed before C2's test-copy lands (gate import safety).

Report prepared read-only; no engine edits, no GPU, no container, nothing committed here.
