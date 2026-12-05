# U2-A05 C5 independent final review — verdict PASS

Reviewed: `u2/wip` at immutable bundle `7fc644bbf983c44` ("port MTP embed-table and GDN model paths"),
correction sequence `804167bfd30` → `2100fd76f06` → `7fc644bbf98` (parents intact, chain linear).
Reviewer: independent subagent (Qwen local), 2026-12-05. Read-only: no engine edit, no GPU, no
port 30000 traffic, no commit. All gates re-run independently, not copied from the executor report.

## 1. Verdict

**PASS.** All six review dimensions verified against REF `0bacb363cf5`, BASE `2b99edb9fef` and the
pinned image `13a05020f335` (`localhost/speedy-nightly-base:47c790c8`, `podman run --rm --network
none`, read-only `python`/`test` mounts, `PYTHONPATH=/work/python:/work/test`, no
`CUDA_VISIBLE_DEVICES`). No REWORK items. Two observations (§6) are non-blocking carry-notes.

## 2. Sparse-index incident — recovered in the final tree

- `804167bfd30` confirmed to be the 6-path-only tip: diff vs parent = 13,414 files / −4,444,334
  (13,408 deletions). `2100fd76f06` repairs it with **exactly 13,408 pure additions and zero other
  changes** (`git diff --name-status 804167bfd30 2100fd76f06` → all `A`) — no content was smuggled
  in with the restore.
- Net C5 range `2b99edb9fef..7fc644bbf98` = **exactly 14 paths, +2480/−82, no deletions**: C5a 6
  paths (verified `2b99edb..2100fd7` is exactly the C5a set) + C5b 8 paths (`2100fd7..7fc644b`).
- Remote tip verified: `git ls-remote origin refs/heads/u2/wip` = `7fc644bbf983c44706aa96b4ac747d33d9bf763b`;
  worktree clean at HEAD. The pushed bad tip is fully superseded on the ref.

## 3. Hunk ownership — complete, pure REF selection, both C5a and C5b

Line-set verification (stronger than hunk counting): every `+` line added by C5 in the five PORT
files is present **verbatim in REF** (0 hand-written lines in
`modelopt_quant.py`, `qwen2_moe.py`, `qwen4_exp.py`, `environ.py`, `arg_groups/fields/model.py`);
every removed line is a REF-side replacement (checked per-hunk: the `_get_excluded_linear_method`
/ `_qwen4_exp_dense_fp8_or_unquantized` hook swaps, the `shared_expert_gate_fp8` if/else wraps,
and the qwen3_5 `_in_proj_ba_skinny`/split restructures are REF's own text).

- `modelopt_quant.py`: C5-side 13 hunks; head..REF residue = exactly the 10 documented A06/A07/A09
  tail hunks (`import os`, TYPE_CHECKING `DraftMoeGemvRunner`, H14 DG1 attr, H15–H19 expert-tier,
  H20 DG1 apply-path, H21 expert-tier 4 lines). Kept content present at head
  (`Qwen4ExpDenseFp8LinearMethod`, `qwen4_exp_dense_fp8_quant_config`, `mtp_dense` machinery).
- `qwen2_moe.py`: C5-side exactly 7 hunks (H01 + H08 line-split + H09–H13); gate FP8 +
  shared_expert_gate FP8 wiring at head (380–441); residue (20 hunks) is gate-early/dual-stream/
  W8A16-GEMV/router-GEMV/DG1 only; the dropped H08 blocks (draft-moe-GEMV 3 stmts, `_router_gemv_enabled`)
  absent at head. Post-C5 negative greps empty, incl. top-level `w8a16_gemv` import (A07 H04,
  import-fatal → correctly excluded).
- `qwen4_exp.py`: exactly 4 hunks; import at :70, `_can_defer_hc_to_next_layer` at :2029, both
  GatedResidual dense-FP8 sites at :2195/:2206 and mixer at :2708, inert `_hc_defer_to_next_layer`
  at :2183. Residue 58 hunks = 57 bookkeeping + 1 split from the documented `_rnd_ple_side`
  line-drop; `vt_policy` TODO stays deferred. `prewarm_fused_hc` (2723) resolves via C2.
- `environ.py`: residue 18 hunks (slices shrink, never remove, hunks — consistent with preflight
  §4); exactly the 4 taken keys at head, all `EnvBool(False)`:
  `SGLANG_MTP_ENTRY_FUSED`:373, `SGLANG_STARTUP_MTP_EMBED_TABLE_CACHE`:1607,
  `SGLANG_OPT_GDN_FRONT_OVERLAP`:1719, pre-landed `SGLANG_DRAFT_SKIP_VOCAB_WEIGHTS`:2143
  (C2 `SGLANG_SHARED_GATE_EARLY` precedent accepted — needed by
  `qwen4_exp_mtp._draft_vocab_weights_are_shared` at draft build; no behavior change at default).
  Raw `SGLANG_MTP_EMBED_TABLE*` correctly **not** declared.
- `arg_groups/fields/model.py`: byte-REF identity (the A06-row pull, preflight §5 rationale upheld —
  it is the dense-FP8 test and consumer's true field host).

## 4. A06/A07/A09 forbidden consumers/imports — none

- Whole-tree `git grep` at head over `models/`, `layers/quantization/`, `arg_groups/`: zero C5-path
  hits for `vt_policy|expert_tier|SGLANG_EXPERT_TIER_K|DraftMoeGemvRunner|draft_moe_gemv|router_gemv|w8a16_gemv|mtp_entry`.
  Remaining hits are pre-existing BASE files (A03 `nvfp4_dense`/`w4a16_nvfp4_gemv` series) and
  unrelated upstream kernel names (`sglang.kernels.ops.gemm.router_gemv` in `beam`/`minimax_m3` —
  distinct from the donor `layers/moe/router_gemv`), none touched by C5.
- Absent modules verified absent: `w8a16_gemv.py`, `mtp_entry.py`, `draft_moe_gemv.py`,
  `router_gemv.py`, `vt_policy.py`, `expert_tier/`. Every head reference to them is function-local
  **and** default-off gated: `mtp_entry_fused` behind `envs.SGLANG_MTP_ENTRY_FUSED.get()`
  (qwen4_exp_mtp:314/323); the four `bf16_gemv*` sites behind `_MTP_FC_GEMV` (:38, default "0");
  qwen3_5:1084 behind `_GDN_BA_TRITON_GEMV` (default off); qwen3_5:1354 `bf16_gemv_chunked`
  reachable only via `_forward_input_proj_direct`, called under `_GDN_PROJ_DIRECT_LAYOUT`
  (default "0") and further requiring `_GDN_BA_TRITON_GEMV` inside `_direct_layout_ok()`.
  `_PB_TRIM3` default off + draft-extend-only (qwen4_exp_mtp:34/724). Boot-safety holds.
- `server_args.py`, `nvfp4_online.py`, `arg_groups/fields/exec_.py`, `model_runner.py` untouched by C5 ✓.
- `qwen4_exp_dense_fp8.py` imports: `__future__` + `typing` only (stdlib-only, verified).
- `docs/docs/advanced_features/qwen4_exp_dense_fp8.mdx` absent at head (KEEP-BASE respected).

## 5. Gates re-run independently

- Static (host, worktree at `7fc644bbf98`): `py_compile` + `compileall` OK on all 14 paths;
  `ruff check --select F821,F401,F811,F841` clean; `git diff --check 2b99edb..7fc644bbf98` clean;
  tree clean.
- Pinned image `13a05020f335` re-runs (read-only mounts, `--network none`):
  - Import closure across all 9 C5 modules: **OK**.
  - C5 gates: `test_qwen4_exp_dense_fp8` + `test_qwen4_exp_mtp` + `test_mtp_embed_table_cache`
    → **Ran 16, OK** (6+7+3, matches card).
  - Regression (A05 C1–C4 + neighbours): `test_qwen4_exp_ple_table`, `test_qwen4_exp_nvfp4_ple`,
    `test_qwen4_ple_verify`, `layer_boundary.test_qwen4_exp_ple_rows`, `test_hc_combine_dispatch`,
    `test_gdn_qkvz_nvfp4`, `test_modelopt_nvfp4_csf`, `test_gdn_flashinfer_alignment` (the C4
    corrected suite), `test_qwen3_5_mtp_quant_config`, `test_qwen3_5_pipeline_parallel`
    → **Ran 89, OK (skipped=3 GPU)**. No C1–C4 regression.
  - A03 loader regression (`test_default_model_loader`, the `SGLANG_STARTUP_WEIGHT_SHARD_FILTER`
    / `checkpoint_weight_name_filter` consumer completed by qwen3_5_mtp H04): **Ran 3, OK**.
  - Documented blockers reproduce with exact expected signatures (both files CI-quiescent, no gate
    breakage): `test_gdn_mtp_cache_mode` → Ran 16, 12 errors all
    `AttributeError: _validate_gdn_mtp_cache_mode` (de-registered class: register call commented out
    with A06 re-arm note, verified in-file; the other 8 tests green);
    `test_qwen3_5_gdn_direct_layout_observability` → Ran 15, 5 errors all missing
    `w8a16_gemv` (10 green; file unregistered at REF and at head). HOLD-REWORK → A06 / A03
    dispositions stand.

## 6. Production/TEST REF fidelity and deviations

Full REF byte identity confirmed (`git diff 0bacb363cf5 7fc644bbf98 -- <f>` empty) for
`qwen3_5.py`, `qwen3_5_mtp.py`, `qwen3_next.py`, `qwen4_exp_dense_fp8.py`,
`test_qwen4_exp_dense_fp8.py`, `test_mtp_embed_table_cache.py`,
`test_qwen3_5_gdn_direct_layout_observability.py`. Non-empty deltas are exactly the five documented
deviations, each independently confirmed justified:

1. `qwen4_exp_mtp.py` −1 line: drops REF-unused `_mtp_quant_config` import (REF is red on our
   fail-closed F401 gate; unused at REF).
2. `test_qwen4_exp_mtp.py` −`from sglang.srt.models import qwen4_exp_mtp` (REF-unused; patch targets
   are strings).
3. `test_qwen4_exp_mtp.py` ±: removed two `patch(...get_pp_group)` and moved `pp_group` /
   `enable_dp_lm_head` onto the `get_parallel` mock. Independently validated: the module (REF-exact)
   has **0** occurrences of `get_pp_group` and reads `get_parallel().pp_group` (:198) /
   `.enable_dp_lm_head` (:224) — the REF test was stale against its own module; our fix is the
   upstream pattern and all 7 tests pass.
4. `qwen4_exp.py` H47 line-drop: the two `_rnd_ple_side` statements (A06 methods absent → would crash
   `Qwen4ExpModel.__init__`); residue carries them for A06.
5. Register-tag deviations as per plan §0.3/A04 precedent.

Observations (non-blocking):
- **A03 pre-existing finding:** `python/sglang/srt/layers/quantization/w4a16_nvfp4_gemv.py:254`
  (A03 series, NOT C5-touched) has a *top-level* import from the absent `w8a16_gemv`; only
  function-local callers keep it quiescent at head. Owner note for the A03 `w8a16_gemv` row.
- Executor hunk *counts* (modelopt "13/21", qwen2_moe "7/25 / 21 excluded") drift ±1–2 against
  actual head..REF residue (10/20) because line-splits fragment hunks; the content verification in
  §3 is the authoritative check and passes. No action; future cards should cite line-set identity,
  not hunk counts.

## 7. Carry-forward (unchanged, owned by later cards)

A06: modelopt H14/H20 + qwen2_moe gate-early/dual-stream residue (incl. the
`not shared_expert_gate_fp8` guard — it depends on C5-retained head state, so A06 must apply on
this tree), `server_args.py` arch allow-list + `exec_.py` `gdn_mtp_cache_mode` field/validator (then
re-arm the de-registered CPU gate, expect 16/16), `mtp_entry.py` COPY, environ WEIGHT_*/MOE_BULK
block with paired CSF move, qwen4_exp donor residue; `model_runner` consumers for
`gdn_qkvz_nvfp4.prepare` and `fused_commit_glue_scatter`. A07: H15–H19 + H21 4 lines, W8A16/router-GEMV
qwen2_moe fusion, `SGLANG_ROUTER_GEMV`. A09: H14 minus pre-landed line incl.
`SGLANG_OPT_QSA_DRAFT_META_BATCH` move pair, DG1 lines, `vt_policy`, spec residue. A03: `w8a16_gemv`
COPY → re-run observability suite (expect 15/15) + fix §6 observation. G1 GPU-pending: direct-layout,
`SGLANG_MTP_ENTRY_FUSED`, `_MTP_FC_GEMV`, embed-table CUDA build/cache, `test_qwen4_ple_fusion`,
dense-FP8 serve boot. §0.3/A02: `test_gdn_qkvz_nvfp4` register + env round-trip for the four new
A05 keys in the follow-up environ-gate commit.

## 8. Bundle gate record

Hypothesis: C5 closes A05's model layer (dense-FP8 consumers + MTP embed-table + GDN model paths)
without importing A06/A07/A09 runtime. Sources: per-commit attribution verified
(REF commits `9cbca14`/`770ef`/`877fefd`/`5c3c0b` modelopt+qwen2_moe parts, `090dc4e` HC-defer helper,
`6241d13`/`b3048f` mtp closure). Identity: family `QFN-U2-MODEL`, tip `7fc644bbf98`, image
`13a05020f335`. Exactness: line-set REF-verbatim identity on all PORT files, byte identity on COPY
files and 4 full-identity model files. Failure modes checked: absent-module import crash (none —
all gated), CI-gate pollution (none — blockers de-registered/unregistered), C1–C4 regression (none,
89/89). Decision: **ACCEPT / PASS**, proceed to bundle boot + G1 measurement (orchestrator
procedure: this PASS is the independent-review leg; the orchestrator's own PASS is the second).
Next proof: G1 GPU suite + serve boot of the newest candidate after the remaining U2 cards.

## 9. Orchestrator/MAI independent gate

**PASS.** The orchestrator independently verified immutable head `7fc644bbf98` against the
local A05 range and re-ran the gates rather than accepting §8 as self-verification:

- local and remote `u2/wip` both resolved to `7fc644bbf983c44706aa96b4ac747d33d9bf763b`;
- worktree clean; `git diff --check 0e21d33605c 7fc644bbf98` empty;
- `ruff --select F821,F401,F811,F841` and `compileall` passed on all changed Python paths;
- pinned image `13a05020f335` ran the A05 C1-C5 CPU regression set plus the A03 loader bridge:
  **Ran 108, OK (skipped=3 GPU)**;
- the documented de-registrations remain fail-closed carry-forward ownership, not silent green
  tests: the GDN cache validator belongs to A06 and the absent `w8a16_gemv` suite belongs to its
  existing A03 owner row;
- no GPU switch was made: A05 is CPU-ACCEPT at this card gate; G1 remains blocked on the later
  required cards and a future immutable-bundle dual review.

Decision: set A05 `ACCEPT`; start A06 only. Reviewer: orchestrator, `github-copilot/mai-code-2`
medium, 2026-12-05.
