# U2-A05 C5 preflight (dense-FP8 + model consumers) — read-only, prepared 2026-12-05

Verified against: `u2/wip` head = C4 **`5451e6fd778`**, REF **`0bacb363cf5`**, BASE `2b71d22d6a0`,
A04 head `0e21d33605c`. Engine untouched, no GPU, no port 30000 traffic, nothing committed.
Method: per-file `git diff 5451e6fd778..0bacb363cf5` hunk enumeration + per-hunk
`git blame --line-porcelain` origin-commit attribution + head-symbol checks.

## 0. Head state (re-measured, matches the execution plan where noted)

| C5 path | head..REF hunks | head vs BASE | note |
|---|---|---|---|
| `models/qwen3_5.py` | 18 (597+/17−) | NOT-TOUCHED | full-file REF identity possible |
| `models/qwen3_5_mtp.py` | 5 (59+/1−) | NOT-TOUCHED | full-file REF identity |
| `models/qwen3_next.py` | 2 (24+/2−) | NOT-TOUCHED | full-file REF identity |
| `models/qwen4_exp_mtp.py` | 6 (583+/44−) | NOT-TOUCHED | full-file REF identity |
| `models/qwen2_moe.py` | 25 (265+/32−) | NOT-TOUCHED | **must be split** — see §2 |
| `layers/quantization/modelopt_quant.py` | 21 (243+/9−) | DIFF (A03 CSF landed at `3f3def8`) | **must be split** — see §1 |
| `models/qwen4_exp.py` | 61 | DIFF (C1 PLE subset) | C5 takes exactly 4 hunks — see §3 |
| `qwen4_exp_dense_fp8.py` | COPY (116 L) | absent | stdlib-only module, verified |
| `environ.py` | 18 remaining | DIFF (C1/C2/C3 slices taken) | C5 takes 4 line-slices — §4 |
| `arg_groups/fields/model.py` | 17 L field hunk | absent `qwen4_exp_dense_fp8` | **A06 row, must be pulled into C5** — §5 |
| `server_args.py` | 3 (+3) | A06 (`front_phase`, arch allow-list) | NOT C5 (boot test needs allow-list only at serve time) |
| `nvfp4_online.py` | 2 (+27) | A06[RUNTIME] (`mtp_dense` online path) | NOT C5 — unreachable without arg field + flag; flag-off safe |

Key negative findings at C4 head (all verified):
- `qwen4_exp_dense_fp8` arg field exists at REF **only** in `arg_groups/fields/model.py` (modular
  server args), not in `server_args.py`.
- `w8a16_gemv.py`, `mtp_entry.py`, `router_gemv.py`, `draft_moe_gemv.py`, `expert_tier/`,
  `vt_policy.py` are **absent** at head (A03-DEFER / A06 / A07-DEFER / A09 / A09-DEFER rows).
- environ at head lacks `SGLANG_MTP_ENTRY_FUSED`, `SGLANG_STARTUP_MTP_EMBED_TABLE_CACHE`,
  `SGLANG_OPT_GDN_FRONT_OVERLAP`, `SGLANG_DRAFT_SKIP_VOCAB_WEIGHTS`, `SGLANG_ROUTER_GEMV`,
  `SGLANG_OPT_DRAFT_MOE_GEMV`; has `SGLANG_SHARED_GATE_EARLY` (declared by C2 commit `a8745e7`),
  `SGLANG_STARTUP_WEIGHT_SHARD_FILTER`, `SGLANG_CACHE_DIR`, all C1/C2/C3 keys.
- head `qwen4_exp.py` already imports `get_parallel` (runtime_context block) and `GatedResidual` —
  the §3 dense-FP8 hunks need **no** extra runtime_context import (plan's C1 exclusion stays valid).
- `SGEAM`-style raw envs (`SGLANG_MTP_EMBED_TABLE`, `SGLANG_MTP_EMBED_TABLE_CHUNK/CHECK/RESERVE_GB/BATCH`,
  `SGLANG_GDN_BA_TRITON_GEMV`, `SGLANG_NORM_INTO_GEMV`, `SGLANG_MTP_FC_GEMV`, `SGLANG_GDN_ALT_STREAM`,
  `SGLANG_FP8_W8A16_GEMV*`, `HBMTP_PB_TRIM3`) are read via `os.environ` at REF and are **not**
  `Envs` keys — **do not declare them in environ** (fixes the plan's C5 line "PORT environ
  SGLANG_MTP_EMBED_TABLE": it is not an `Envs` key; only the *comment* mentioning it belongs to H8).

## 1. modelopt_quant.py — 21 remaining hunks split by blame attribution

Plan claimed "only the 21 remaining dense-FP8/QAD hunks". **Corrected**: the 21 remaining contain
A07/A09 foreign content. Blame-attributed split (H# = head..REF order):

| H | head..REF hunk | majority commit | C5? | content |
|---|---|---|---|---|
| H01 | `@@ -1,3 +1,5 @@` | d21289/734f65 (headers) | YES | MODIFICATIONS/license header (C5a) |
| H02 | `@@ -5,6 +7,7 @@` | 8a1e6e4e461 | IF-USED | `import os`; keep only if a kept hunk uses `os` (ruff-F401 decides) |
| H03 | `@@ -71,12 +74,18 @@` | 9cbca14×5 | YES−lines | take: `qwen4_exp_dense_fp8` top-level import + `get_model` in runtime_context list. **Drop**: `TYPE_CHECKING DraftMoeGemvRunner` (A09) |
| H04 | `@@ -317,6 +326,11 @@` | 9cbca14 | YES | base `_get_excluded_linear_method` hook |
| H05 | `@@ -333,7 +347 @@` | 9cbca14 | YES | |
| H06 | `@@ -692,6 +706,58 @@` | 9cbca14×52 | YES | `Qwen4ExpDenseFp8LinearMethod` |
| H07 | `@@ -1029,7 +1095,6 @@` | — | YES | pure comment deletion |
| H08 | `@@ -1086,6 +1151,14 @@` | QAD 5c3c0b×8 | YES | QAD |
| H09 | `@@ -1147,6 +1220,25 @@` | 877fefd×19 | YES | excluded-module wiring |
| H10 | `@@ -1163,7 +1255 @@` | 877fefd | YES | |
| H11 | `@@ -1628,6 +1720,94 @@` | 9cbca14×60 + 770ef×28 | YES | category machinery + `mtp_dense` |
| H12 | `@@ -1817,7 +1997,17 @@` | 770ef×11 | YES | `_qwen4_exp_mtp_dense_category` |
| H13 | `@@ -1837,6 +2027,17 @@` | 9cbca14×11 | YES | `qwen4_exp_dense_fp8_quant_config()` |
| H14 | `@@ -2579,6 +2780,8 @@` | 72de55 (DG1)×2 | **NO** | `draft_moe_gemv` attr → A09 |
| H15–H19 | `@@ -2737…-3334` | 089550a (expert tier) | **NO** | expert-tier integration → A07 (module DEFER; gated by `SGLANG_EXPERT_TIER_K` env, function-local import) |
| H20 | `@@ -3562,6 +3776,13 @@` | 72de55×7 | **NO** | DG1 apply-path → A09 |
| H21 | `@@ -3584,9 +3805,22 @@` | 877fefd×9 + 089550a×4 | SPLIT | take 877fefd draft-ctx-vocab diagnostic lines; drop the 4 expert-tier lines → A07 |

C5 modelopt subset = **H01–H13 (with H03 line split) + H21 partial**. Kept added lines ≈129+36+26+13
(matching the four dense-FP8/QAD commits `9cbca1499e7`, `770ef1ed437`, `877fefd7e40`, `5c3c0b65d54`
modelopt portions; `a6d703ffe69` is subsumed). After C5, head..REF for modelopt must equal exactly
H14–H21-minus-kept (≈10 hunks, expert-tier + DG1 + `import os` if unused) — that residue is the
A06/A07/A09 tail. **Verify CSF absent first** (plan §C5): head still contains 2 `csf` sites from
`3f3def8`; the remaining CSF-expert content is inside the excluded/A03 tail — do not re-land.

## 2. qwen2_moe.py — 25 remaining hunks split (plan's "PORT (25)" is wrong)

Blame attribution (full table recomputed): the 25 hunks are the dense-FP8 subset **plus** the
shared-gate-early / dual-stream / W8A16-GEMV series (`b4f6a555fd5`, `d06078af134`, `c0502875eb4`,
`cf2c08f1ce2`, `2a0f3ed7cb6`, `8a1e6e4e461`, `564a898ad97`, `a982abf3a4a`, DG1 `72de55fad9e`,
mega `d21289fb923`).

- **C5 keeps**: H01 (header), **H08 line-split**, H09, H10, H11, H12, H13 (9cbca14 lines from
  `9cbca1499e7`'s qwen2_moe portion — gate FP8 quant wiring + shared_expert_gate FP8 + forward-side use).
  - H08 (`@@ -375,13 +490,32 @@`): **take** `gate_prefix`/`gate_quant_config` block +
    `self.gate = ReplicatedLinear(quant_config=gate_quant_config, prefix=gate_prefix)` rebind.
    **Drop**: `if is_nextn and envs.SGLANG_OPT_DRAFT_MOE_GEMV...` (3 stmts → A09; `envs` key absent,
    would crash draft build) and `self._router_gemv_enabled = (...)` block (→ A07, key absent).
    Kept code is self-contained: local `from ...modelopt_quant import qwen4_exp_dense_fp8_quant_config`
    stays in scope for H09 (same `__init__`, same `qwen4_exp_text` guard) — verified at REF 486–525.
  - H09 (`@@ -414,13 +548,20 @@`): whole (`shared_expert_gate` FP8 wiring; `add_prefix` at head ✓).
- **Excluded (21 hunks)**: H02–H07, H14–H25 → A06 (gate-early/dual-stream/dense-GEMV runtime series)
  / A07 (H04 top-level `w8a16_gemv import scratch_slot` is **import-fatal** — proves exclusion;
  H05/H06 cf2c08 FP8 HC-mix + fused silu; router-gemv) / A09 (DG1 H08-lines).
  Post-C5 negative greps in qwen2_moe: no `_gemv_scratch_slot`, `w8a16_gemv`, `router_gemv`,
  `draft_moe_gemv`, `_router_gemv_enabled`, `_shared_expert_gate_early`, `flashinfer` additions.

## 3. qwen4_exp.py — exactly 4 hunks close the C1 deviation (plan under-specified)

Plan said only "re-port the two import lines". That is **insufficient**: the import would be
ruff-F401 unused, and REF call sites sit in three regions that additionally reference
`_can_defer_hc_to_next_layer` (absent at head; defined in REF qwen4_exp:2490). C5 subset:

1. `@@ -66,6 +73,9 @@` region: add `from sglang.srt.layers.quantization.modelopt_quant import (qwen4_exp_dense_fp8_quant_config,)` (REF lines 76–78 layout).
2. **H30** `@@ … +2487,2495 @@`: `def _can_defer_hc_to_next_layer(...)` (blame 090dc4efa8c — deviation: an A06-adjacent HC line pulled for dense-FP8 hunk closure; pure config logic, CPU-safe).
3. **H32** `@@ -2151,15 +2626,52 @@`: `Qwen4ExpLayerExtensionMixin` GatedResidual builds with
   `qwen4_exp_dense_fp8_quant_config(..., "hyper_connection")` — port whole (needs 1+2;
   `get_parallel` already at head ✓; sets inert `_hc_defer_to_next_layer` attribute — consumers
   H34/H36 stay A06).
4. **H47** `@@ -2647,11 +3301,30 @@`: `hyper_connection_mixer` GatedResidual same pattern.

Keep the `vt_policy` import **deferred** (A09 DEFER row; TODO marker at the C1-excluded hunk — plan rule stands).
All other 57 remaining qwen4_exp hunks are **not C5**; blame shows them split into donor runtime
(d21289/b3048f/097455/4a8854/090dc4/44302c/79bd3ed → A06/A09) **and upstream evolution**
(`52fecfdf090` #37500, `eef42710c45` #37570, `0eb24e7d5b0` #42175, `f07c1a398ef` #42478 — post-BASE
upstream PRs carried only by the REF merge). Judge decision recorded here: route upstream-sourced
hunks to the next upstream sync, donor-sourced to A06/A09; do not hand-port upstream shapes now.

## 4. environ.py — 4 exact line slices (from 18 remaining hunks)

| slice | REF lines | lines to take |
|---|---|---|
| H3 `@@ -363,35 +370,45 @@` | @+385-block | `# Fuse the W16 Qwen4-Exp MTP entry norms, projections, and residual add.` + `SGLANG_MTP_ENTRY_FUSED = EnvBool(False)` |
| H8 `@@ -1596,10 +1650,17 @@` | 1661–1663 | the 2-line comment `# Startup: persist the Qwen4-Exp MTP fc_embed_table (SGLANG_MTP_EMBED_TABLE) …` + `SGLANG_STARTUP_MTP_EMBED_TABLE_CACHE = EnvBool(False)` |
| H10 `@@ -1709,6 +1775,9 @@` | 1779–1781 | 2-line `# GDN verify front, stream placement only …` comment + `SGLANG_OPT_GDN_FRONT_OVERLAP = EnvBool(False)` (insert after head's `SGLANG_HC_LAYER_APPLY_FUSED` ✓ present) |
| H14 (A09 block) | @+2242 | **judgment call:** single line `SGLANG_DRAFT_SKIP_VOCAB_WEIGHTS = EnvBool(False)` pre-landed (mirrors C2's precedent of declaring `SGLANG_SHARED_GATE_EARLY` early in `a8745e7`). Reason: `qwen4_exp_mtp._draft_vocab_weights_are_shared()` calls `envs.…get()` at draft-load time; without the key an A09-less MTP build attempt dies on AttributeError. Default False = no behavior change. Rest of H14 stays A09. |

Everything else in the 18 remaining environ hunks (WEIGHT_READAHEAD/DIRECT_READ/MOE_BULK_LOAD group
including the **moved** `SGLANG_STARTUP_CSF_FAST_DECODE` line — apply only with its paired deletion,
HICACHE_MAMBA (A04-residual audit), OEA (A06), BF16_SPLITK/LOG_SHAPES (A06), DRAFT_MOE_GEMV (A09),
RS_*/SPEC_* (A09), `SGLANG_OPT_QSA_DRAFT_META_BATCH` **deletion-move** — must land paired with A09's
H14 block, QSA_ROUTER… no: MTP_INDEX_PLAN/PREFETCH* (A06 loader/weight_utils), ROUTER_GEMV (A07),
`SGLANG_ENABLE_QWEN4_PLE_FUSION` (G1 GPU-pending, already at head) all stay out of C5.

## 5. Copy/port identities and commit boundaries (recommend 2 commits, both `Family: QFN-U2-MODEL`)

Split C5 into two gated commits (plan listed one; split preserves per-feature attribution,
one-feature-per-commit rule from AGENTS.md, and independent rollback; order **C5a → C5b** —
C5b's `qwen3_5_mtp` mtp_dense hunk imports the C5a module):

**C5a — dense-FP8 consumer closure** (`U2-A05: wire dense-FP8 modelopt consumers`):
- COPY (REF-byte identity): `python/sglang/srt/qwen4_exp_dense_fp8.py` (116 L; stdlib-only,
  exports verified: `DEFAULT_/QWEN4_EXP_DENSE_FP8_CATEGORIES`, `..._DEFAULT`, `normalize_/parse_/select_`),
  `test/registered/unit/layers/quantization/test_qwen4_exp_dense_fp8.py` (`register_cpu_ci base-a`, est 5).
- PORT (subset hunks, per §1/§2/§3): `modelopt_quant.py` (H01–H13 minus A09 TYPE_CHECKING line, + H21 877fefd part),
  `qwen2_moe.py` (H01 + H08 subset + H09–H13), `qwen4_exp.py` (4 hunks §3),
  `arg_groups/fields/model.py` (the full 17-L `qwen4_exp_dense_fp8` field + its 2-line
  `qwen4_exp_dense_fp8` import block — **deviation from the A06 row, judge-approved rationale:**
  `test_qwen4_exp_dense_fp8` constructs `ServerArgs(fields=["model_path","qwen4_exp_dense_fp8"])`
  and every `get_model().qwen4_exp_dense_fp8` access needs the field ⇒ C5 is the true consumer).
- CPU gate: `test_qwen4_exp_dense_fp8` (+ regression greens: `test_qwen3_5_mtp_quant_config`,
  `test_modelopt_nvfp4_csf`, `test_hc_combine_dispatch`).
- **Not copied:** `docs/docs/advanced_features/qwen4_exp_dense_fp8.mdx` (tsv binding row = KEEP-BASE).

**C5b — MTP + GDN model paths** (`U2-A05: port MTP embed-table and GDN model paths`):
- Full REF-identity PORT (file is NOT-TOUCHED at head, so `git diff REF..HEAD -- <file>` must be
  empty after the commit): `models/qwen3_5.py` (18), `qwen3_5_mtp.py` (5), `qwen3_next.py` (2),
  `qwen4_exp_mtp.py` (6) — includes MODIFICATIONS header hunks.
  `qwen3_5_mtp` H02 (`is_mtp_draft_weight`/`_is_mtp_checkpoint_weight`) is **required in this
  commit**: `qwen4_exp_mtp` imports it plus `Qwen3_5ForCausalLMMTP`, `_mtp_quant_config` (blame
  shows it mostly from `6241d13`/`b3048f4361e` — documented closure deviation, C5 is first viable card).
- COPY tests: `test_qwen4_exp_mtp.py` (cpu_ci base-a, 7 tests; uses only raw `SGLANG_MTP_EMBED_TABLE`),
  **`test_mtp_embed_table_cache.py` (cpu_ci base-a — plan missed this; it is the CPU gate for the
  embed-table cache, uses `envs.SGLANG_CACHE_DIR` + `envs.SGLANG_STARTUP_MTP_EMBED_TABLE_CACHE`)**,
  `test_qwen3_5_gdn_direct_layout_observability.py` (no `register_*_ci` line at REF → unregistered
  mock-CPU test; **recommend manual CPU run** in image `13a05020f335` via `python -m unittest`
  instead of the plan's "GPU-pending" — it only patches `_is_cuda`).
- PORT `environ.py` 4 slices (§4).
- CPU gate: `test_qwen4_exp_mtp`, `test_mtp_embed_table_cache`, manual observability run;
  regression: `test_qwen3_5_pipeline_parallel`, `test_qwen3_5_mtp_quant_config` (qwen3_5_mtp H05
  touches `_mtp_quant_config` region), A03 `test_weight_shard_filter` (qwen3_5_mtp H04
  `checkpoint_weight_name_filter` completes the head loader's getattr hook at `loader.py:533` —
  getattr-defaulted, so A03b completion riding C5 is safe and documented).
- §0.3 follow-up (separate commit, per A02 environ gate): extend the env round-trip assertions to
  cover the new A05 key groups (`MTP_ENTRY_FUSED`, `STARTUP_MTP_EMBED_TABLE_CACHE`,
  `OPT_GDN_FRONT_OVERLAP`, pre-landed `DRAFT_SKIP_VOCAB_WEIGHTS`), mirroring the QSA pattern
  (`test_qsa_cake_nvfp4_decode.py` style) already used for A04.

Per commit: `py_compile` + `ruff --select F821,F401,F811,F841` + `git diff --check`;
import closure in image `13a05020f335` (`PYTHONPATH=/work/python`):
`python -c "import sglang.srt.qwen4_exp_dense_fp8, sglang.srt.layers.quantization.modelopt_quant,
sglang.srt.arg_groups.fields.model, sglang.srt.models.qwen2_moe, sglang.srt.models.qwen3_5,
sglang.srt.models.qwen3_5_mtp, sglang.srt.models.qwen3_next, sglang.srt.models.qwen4_exp_mtp,
sglang.srt.models.qwen4_exp"`.
Boot-safety invariants (verified at REF, executor must preserve): every reference to an absent
module (`w8a16_gemv`, `mtp_entry`, `draft_moe_gemv`, `router_gemv`, `expert_tier.integration`) is
either function-local **and** default-off-gated, or in an excluded hunk; no C5 file gains a
top-level import of a missing module. Negative post-C5 grep (must stay empty):
`git grep -nE 'vt_policy|expert_tier|SGLANG_EXPERT_TIER_K' python/sglang/srt/{models,layers/quantization,arg_groups}/`
plus the qwen2_moe/modelopt-specific greps of §1/§2.

## 6. A06/A09 exclusions carried forward (checklist for the later cards)

- A06: modelopt H14 tail after expert-tier/DG1 land; `mtp_entry.py` (COPY row); `nvfp4_online.py`
  2 hunks; `server_args.py` 3 hunks (`sglang._front_timing.front_phase`, Qwen4Exp arch allow-list —
  **required before any serve boot of `Qwen4ExpForConditionalGeneration`**);
  `arg_groups/fields/exec_.py`; environ WEIGHT_*/MOE_BULK/READAHEAD block incl. paired CSF-key move;
  qwen2_moe gate-early/dual-stream residue; donor runtime qwen4_exp residue (b3048f/d21289/4a8854).
- A07: modelopt H15–H19 + H21 4 lines (`expert_tier/__init__` DEFER row); qwen2_moe H04–H06 W8A16/
  router-gemv fusion; `SGLANG_ROUTER_GEMV` key.
- A09: modelopt H14/H20 + H03 TYPE_CHECKING line; qwen2_moe DG1 lines; environ H13/H14 (minus the
  pre-landed single line) incl. the `SGLANG_OPT_QSA_DRAFT_META_BATCH` move pair; `vt_policy.py`
  (C1 deviation stays open with TODO); qwen4_exp spec residue.
- Upstream-sourced qwen4_exp residue (PR #37500/#37570/#42175/#42478 lines): next upstream merge,
  not hand-ported.

## 7. Blockers and risks

- A03 pytest-in-image blocker (shared): unittest invocation only, per plan §4.
- qwen2_moe H08 line split is the only genuinely line-level (not hunk-level) edit in C5; reviewer
  should diff the result against `0bacb363cf5:python/sglang/srt/models/qwen2_moe.py` 490–525 and
  confirm the two dropped blocks are the sole delta.
- `test_qwen3_5_mtp_quant_config` (live cpu_ci) exercises `_mtp_quant_config` — run it after C5b to
  catch the mtp_dense wrap (`try/except Exception` at REF keeps it tolerant, but assert behavior).
- Register re-tags: none new for C5; §0.1 re-tags already committed with C2; the two `A03-A09-test`
  rows used here are COPY-permitted per tsv.

Executor summary: **C5a** = {dense_fp8 module+test, modelopt subset H01–H13+H21part, qwen2_moe
{H01,H08sub,H09–H13}, qwen4_exp 4 hunks, arg field} → **C5b** = {qwen3_5, qwen3_5_mtp,
qwen3_next, qwen4_exp_mtp full REF, 3 tests, environ 4 slices}. No engine edit, no GPU here;
this file is the preflight artifact.
