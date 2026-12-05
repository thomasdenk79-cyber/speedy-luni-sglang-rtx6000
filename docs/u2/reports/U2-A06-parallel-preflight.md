# U2-A06 (RUNTIME) — parallel execution preflight

Read-only preflight prepared 2026-12-05 by a local/Qwen subagent. No engine edits, no GPU,
no commits. Inputs verified against the live tree at `u2/wip` HEAD `a8745e71230` (A05 C1 PLE
`3be2a632e73` + C2 HC `a8745e71230` landed and pushed). Hand this card to the executor
directly once A05 C2 is the accepted head (it already is on the ref; A05 review can run in
parallel — see §9 gating).

Contents: §1 refs · §2 measured row inventory · §3 commit order · §4 A04 deps ·
§5 protected-file verdict · §6 CPU tests · §7 GPU-pending · §8 bundle/attribution ·
§9 readiness + open questions.

## 1. Refs and binding rules

| Item | Value |
|---|---|
| BASE | `2b71d22d6a0` upstream/main |
| REF (read-only) | `0bacb363cf5` (`u1/merge-20261205`) — hunk source only, never merged |
| U2 start / A00 | `09ce273be2d` (+`3f3def8be31`, `7f16c2d2cdb`, `be9012ade57`) |
| Worktree / branch | `/srv/community-repos/speedy-wt/U2` on `u2/wip` (ungated backup; push every commit; `u2/next` untouched) |
| Image (CPU gates) | `13a05020f335` = `speedy-nightly-base:47c790c8` — **present, verified this session** |
| Family trailer | `Family: QFN-U2-RUNTIME` (`patches/families.yaml` L102, `HOLD-REWORK`; `next_proof`: A06 scope/import/config tests + protected-fix check + G1/G2 graph/MTP/adaptive routes) |
| Card text | tasks.md §3 A06; porting guide `reviews-2026-12-05/u2-merge.md` (per-file resolutions + Risky spots) |
| Report file (executor) | `docs/u2/reports/U2-A06.md` (template §5; orchestrator commits it) |

Executor rules that bite: one feature = one commit; stage only card paths (`git add -- <paths>`);
per commit `git diff --cached --check` + `compileall` + `ruff --select F821,F401,F811,F841`;
no GPU/container/port 30000 except the read-only CPU container; unclear → Open questions, stop.

## 2. Measured row inventory (55 map rows, re-measured at `a8745e71230`)

Method: for every `families-u2.tsv` row with unit `A06`, compared `HEAD` vs `REF` and `HEAD`
vs `BASE` (`git diff --quiet`).

**Already complete — do not touch (2):**
- `python/sglang/kernels/triton_pdl.py` — EQ_REF (landed early by A04 `2e03d003ac2`). Verify only.
- `python/sglang/srt/layers/attention/flashinfer_backend.py` — ALREADY row (A00 byte-equal).

**COPY, absent at HEAD (13):** all straight `git checkout 0bacb363cf5 -- <path>` +
`git diff --exit-code 0bacb363cf5 -- <path>`:
`configs/pennyroyal/serve-flash-next.sh`, `configs/pennyroyal/serve-qwen38-27b-dflash2.sh`,
`python/sglang/kernels/ops/attention/fla/fused_sigmoid_gating_recurrent.py`,
`python/sglang/kernels/ops/elementwise/fast_topk.py`,
`python/sglang/kernels/ops/gemm/flashinfer_pr4266_dense_bf16_gemm_sm100_splitk.py`,
`python/sglang/srt/layers/mtp_entry.py`,
`scripts/pennyroyal/derive_namespace.py`, `scripts/pennyroyal/test_derive_namespace.py`,
`test/registered/unit/mem_cache/test_mamba_none_mode_sizing.py` (see §4 — A04-deferred),
`tools/build_hot_set.py`, `tools/build_venv_next.sh`,
`tools/thinkingcap_overlay/convert.py`, `tools/thinkingcap_overlay/overlay.py`.

**PORT, still at BASE (39):** full `BASE..REF` hunk set applies:
`python/sglang/__init__.py`, `kernels/jit/utils/compile/{ninja,toolchain}.py`,
`kernels/ops/elementwise/elementwise.py`, `kernels/ops/gemm/sm120_nvfp4_moe.py`,
`arg_groups/{cuda_graph_hook,overrides}.py`, `arg_groups/fields/{exec_,model,spec}.py`,
`configs/{model_config,qwen3_5}.py`, `disaggregation/{decode,prefill}.py`,
`distributed/bootstrap.py`, `entrypoints/engine.py`,
`layers/attention/hybrid_linear_attn_backend.py`, `layers/layer_boundary/residual/gated.py`,
`layers/{linear,logits_processor}.py`, `managers/{data_parallel_controller,detokenizer_manager,
overlap_utils,scheduler,tokenizer_manager,utils}.py`,
`managers/scheduler_components/weight_updater.py`,
`model_executor/{forward_batch_info,forward_context,input_buffers}.py`,
`model_executor/runner/{base_cuda_graph_runner,decode_cuda_graph_runner,eager_runner,flashinfer_autotune}.py`,
`model_executor/model_runner.py` (shared row `A06[RUNTIME]+A09[SPEC]+A10+A11`: A06 takes only
runtime symbols `_boot_gc_setup`, `maybe_capture_gdn_recovery_graphs`, scope/GC/import hunks
from the cited hunk list; spec hunks belong to A09), `models/registry.py`, `server_args.py`,
`environ.py` (shared row `A03…A09+C06`: A06 takes only the RUNTIME first-consumer slices —
`BOOT_GC_TRACE`, `third_party_cache_defaults` hunks and remaining keys whose consumer is an
A06 file; **do not re-declare** keys landed by A00/A03/A04/A05 — verified present at HEAD:
the five A04 QSA switches (`e774eca1d73`), `SGLANG_OPT_PLE_PINNED_HUGEPAGE`,
`SGLANG_PLE_COPY_THREADS`, HC keys (`HC_GATE_EARLY`, `HC_MIX_CUDA`, …), CSF keys.
OEA keys `_OeaK0Env`/`SGLANG_OEA_*`: see Open question Q3).

**PORT, partial (1):** `python/sglang/srt/layers/attention/qwen_sparse_attn_backend.py` —
A04 landed its QSA-KV hunks; remaining work = exactly the 43 hunks of
`git diff a8745e71230 0bacb363cf5 -- <path>`; port into the U2 file, never revert A04 content.

## 3. Vertical commit order (binding for the executor)

One commit per bullet; commit only when its gate is green; push `u2/wip` after each.
REF hunk source per row: `git diff 2b71d22d6a0 0bacb363cf5 -- <path>`; REF context
`git show 0bacb363cf5:<path>`.

- **R0 — A04-deferred test:** COPY `test/registered/unit/mem_cache/test_mamba_none_mode_sizing.py`
  (trailer `Family: QFN-U2-QSA-KV`, per Opus ownership audit). Precondition re-check before
  COPY: A04 producers `9a3428cecd8`/`50bc24bca17`/`5adf2dd6e66` and both protected fixes present
  (they are, §5); gate = the test itself runs CPU-green.
- **R1 — args/env core:** PORT `environ.py` (A06 slices only), `server_args.py`,
  `arg_groups/fields/{exec_,model,spec}.py`, `arg_groups/overrides.py`,
  `arg_groups/cuda_graph_hook.py`. Gate: `unit/server_args/test_server_args.py` (exists at HEAD,
  EQ REF) + new `unit/arg_groups/test_u2_{model,spec}.py` (NEW-TEST-REQUIRED rows).
- **R2 — model scope + graph runtime:** PORT `model_runner.py` (A06 hunks),
  `model_executor/runner/{base_cuda_graph_runner,decode_cuda_graph_runner,eager_runner,flashinfer_autotune}.py`,
  `forward_context.py` (adds `forward_batch_context` — absent at HEAD, verified),
  `forward_batch_info.py`, `input_buffers.py`; COPY
  `kernels/ops/gemm/flashinfer_pr4266_dense_bf16_gemm_sm100_splitk.py` +
  `unit/model_executor/test_flashinfer_autotune_replay.py`. Gate: the new autotune-replay test
  + import smoke of every touched runner.
  Soft ordering: the `gdn_qkvz_nvfp4 import prepare` consumer hunk in `model_runner.py` needs
  A05-C3 (`gdn_qkvz_nvfp4.py`, COPY'd by A05). If A05 C3 is not yet at head, **hold that single
  hunk** (import-closure rule 5) and land the rest; the import guard (§6) proves closure.
- **R3 — scheduler/managers/disagg:** PORT `managers/scheduler.py`
  (`init_all_cuda_graphs` per u2-merge resolution: keep `validate_dl_length_storage` +
  `graph_capture_gc_phase()`, insert upstream `refresh_deep_gemm_layout_memory_budget` between
  target and draft capture), `tokenizer_manager.py`, `detokenizer_manager.py`, `managers/utils.py`,
  `data_parallel_controller.py`, `scheduler_components/weight_updater.py`, `overlap_utils.py`,
  `entrypoints/engine.py`, `distributed/bootstrap.py`, `disaggregation/{decode,prefill}.py`
  (keep both `pb_recovery_fence` imports — A04 file `python/sglang/srt/mem_cache/pb_recovery_fence.py`
  is at head — and upstream `step_span_utils.detailed_annotations_enabled`).
  Gate: manager unit tests that import the touched modules (CPU), collect-only otherwise.
- **R4 — kernel/runtime support:** COPY `kernels/ops/elementwise/fast_topk.py`,
  `kernels/ops/attention/fla/fused_sigmoid_gating_recurrent.py`; PORT
  `kernels/ops/elementwise/elementwise.py`, `kernels/jit/utils/compile/{ninja,toolchain}.py`,
  `python/sglang/__init__.py`, `models/registry.py`, `configs/model_config.py`,
  `layers/{linear,logits_processor}.py`, `layers/layer_boundary/residual/gated.py`,
  `layers/attention/hybrid_linear_attn_backend.py`,
  `layers/attention/qwen_sparse_attn_backend.py` (the 43 remaining hunks),
  `kernels/ops/gemm/sm120_nvfp4_moe.py` (SM120 route must stay default-off — its `.cuh` and
  test rows are A07 DEFER; keep stock fallback testable).
  Gate: `test_qsa.py` (present at HEAD, imports `fast_topk`) + compileall/ruff + import smoke.
- **R5 — MTP prefetch scope:** COPY `layers/mtp_entry.py` (its only REF consumer is
  `qwen4_exp_mtp.py`; adding the module is import-closed — verify it imports alone CPU-side),
  plus the scope-safe hunk set that puts the MTP draft-prefetch path behind
  `draft_model_scope()` inside A06-owned files only. **Do not touch `loader.py`** (its unit is
  `A03b+A04+A09+C02`; see Q1).
- **R6 — launcher/tools/scripts (low risk):** COPY the 8 remaining scripts/tools files
  (`configs/pennyroyal/*.sh`, `scripts/pennyroyal/derive_namespace.py` + its test,
  `tools/build_hot_set.py`, `build_venv_next.sh`, `thinkingcap_overlay/{convert,overlay}.py`).
  Gates: `scripts/pennyroyal/test_derive_namespace.py` (self-test), bash `--print`/dry-run
  assertions for the two serve scripts, NEW-TEST-REQUIRED `unit/misc/test_u2_*` rows.
- **R7 — qwen3_5.py: DEFER this session** (see Q2: double-owned with A05 PORT row; A05 plan
  routes `SGLANG_OPT_GDN_FRONT_OVERLAP` consumer through A05-C5).

## 4. A04 dependencies (landed, must not regress or duplicate)

- A04 = 16 commits `2e03d003ac2..0e21d33605c`; A06 shares files with it:
  `triton_pdl.py` (EQ — skip), `qwen_sparse_attn_backend.py` (PARTIAL — R4 above),
  `environ.py` (five QSA switches — do not re-declare), and the deferred
  `test_mamba_none_mode_sizing.py` (R0, trailer QSA-KV).
- The test was deleted by `0e21d33605c` precisely because its producer hunks
  (none-mode/GDN memory sizing) are A06-owned; R0 may only land after the CPU producer gate
  (test green against current pool configurator + QSA metadata) — copy-then-delete is the
  documented fallback if the producer turns out missing: record HOLD-REWORK, do not fake green.

## 5. Protected A00/A12 conflict verdict (verified this session)

- `arg_groups/kv_cache_hook.py` and `model_executor/pool_configurator.py`:
  **REF did not modify them** (`BASE..REF` diff empty; HEAD-vs-REF diff == HEAD-vs-BASE diff:
  +50/−0 and +11/−1 are exactly the A00 fixes). Consequences:
  1. No COPY/PORT in A06 may write either file (they are not A06 rows).
  2. Invariant to prove at every A06 commit and re-check at A12:
     `git diff 09ce273be2d..HEAD -- <both files>` stays byte-identical to the A00 landing.
  3. Real conflict surface is indirect: R1 `arg_groups/*` + `server_args.py` must keep the
     QSA exemption for `--kv-cache-dtype nvfp4` reachable (no new global validator may reject
     it first) and must not force the generic NVFP4 pool path for QSA models. CPU check:
     QSA config + `--kv-cache-dtype nvfp4` parses, QSA NVFP4 pool sizing uses the QSA method
     (same assertions A12 will run).
- A00 import guard passes at HEAD in the pinned image (`IMPORT-GUARD-OK`, this session).

## 6. CPU tests (executor, pinned image, no GPU)

Known blocker (A03/A05 precedent): **pytest is not importable in the image venv** (verified:
`No module named pytest`); use the A05-proven `python -m unittest` pattern instead of tasks.md
rule 7 verbatim. **Verified this session** on the current head (variant with the full
PYTHONPATH): 394/394 OK, 626 s, `test_server_args`:

```bash
podman run --rm --network none -v /srv/community-repos/speedy-wt/U2:/opt/sglang:ro \
  -w /opt/sglang 13a05020f335 \
  bash -c 'PYTHONPATH=/opt/sglang/python:/work/python:/opt/sglang python -c \
           "import sglang; assert sglang.__file__.startswith(\"/opt/sglang/python\")" && \
           PYTHONPATH=/opt/sglang/python:/work/python:/opt/sglang python -m unittest -v \
           test.registered.unit.<path>.<module>'
```

(`PYTHONPATH=/work/python` alone fails to import the test package; the three-entry path above
is the working recipe. Budget ~10 min for `test_server_args`; run the per-commit gate set as
one container invocation.)

Per-commit CPU gate set: static gates (§1) + the per-R node listed above; regression set that
must stay green across A06: A05 C1/C2 suites (`test_qwen4_exp_ple_table` 34/3skipped,
`test_qwen4_exp_nvfp4_ple` 6, `test_qwen4_ple_verify` 4, `test_qwen4_exp_ple_rows` 2,
HC 7/7) and A04 QSA unit suites. Collection errors, missing test files or all-skipped = not PASS.
`test_qsa.py` is present at HEAD and is the CPU smoke for `fast_topk` (R4).

## 7. GPU-pending (list in report; proven at G1/G2, never CPU-faked)

From A06: `maybe_capture_gdn_recovery_graphs` under graph capture (u2-merge Risky spot —
verify it runs inside `_in_model_scope` or add the decorator), CUDA-graph target/draft capture
in the touched runners, MTP draft prefetch and PLE early read inside
`model_context()`/`draft_model_scope()` (the `_unscoped_model_value` risk from #55050–55054:
PLE early read, MTP prefetch, weight_cache daemon, adaptive extra states), adaptive extra-state
activation (`_adaptive_split` target graph outside draft scope), triton PDL decode path,
FlashInfer autotune replay hit, `flashinfer_pr4266` split-K GEMM, GDN graph capture end-to-end.
Carried A05 GPU-pending that must appear in the same G1 bundle: `test_qwen4_ple_fusion.py`,
3 skipped GPU table tests, `test_hc_mix_triton.py` (9 cases).

## 8. Bundle and attribution (new AGENTS rule, 2026-12-05)

Every A06 commit carries CPU/static gates + `Family: QFN-U2-RUNTIME` + `Source:` lines; the
commits are batched into one GPU **test bundle** for G1 (with A05 C3–C5 when they land).
Manifest per bundle row: hypothesis, source hunk/commit, shape/dtype/profile, baseline/current
metric, uncertainty, exactness, failure mode, decision, next proof, reviewer. For the G1 bundle
also retain hybrid-capacity evidence (Mamba pool headroom vs free KV, eviction/prefill
compute/cache-hit counts) next to the R0 none-mode sizing result — low Mamba headroom with
ample KV is a candidate radix-cache/parallelism bottleneck, not a KV problem. Before the
bundle's GPU boot: independent double review (MAI orchestrator + one `local/qwen3.8`) →
**PASS/PASS** required, else HOLD-REWORK. One shared-tree writer at a time; this preflight and
parallel read-only reviews may run concurrently.

## 9. Readiness verdict and open questions

**READY to dispatch after A05 C2** (current head): rows R0–R6 are independent of A05 C3/C4
except the one `model_runner.py` gdn-prepare hunk (hold until C3) and qwen3_5.py (R7 deferral).
Executor must not start until the orchestrator marks A05 C2 reviewed `awaiting_review→done`
per dispatch rules; A06 `done` requires independent review PASS before status flip.

Open questions (do not guess; orchestrator decides):
- **Q1:** `qwen4_exp.py` `mtp_draft_prefetch_filter` hunk (excluded from A05 C1 as "later card")
  and the loader-side `_maybe_start_mtp_draft_prefetch` are NOT in A06's map rows
  (`loader.py` unit = A03b+A04+A09+C02). A06 R5 must stay inside A06-owned files; confirm the
  prefetch hunk is claimed by A09/C02 explicitly in `families-u2.tsv`.
- **Q2:** `configs/qwen3_5.py` appears twice (A05 PORT MODEL + A06 PORT RUNTIME); A05 plan
  assigns its `SGLANG_OPT_GDN_FRONT_OVERLAP` consumer to A05-C5. R7 deferral assumes A05-C5
  takes the whole file — confirm or re-tag the A06 row.
- **Q3:** OEA environ keys (`_OeaK0Env`, `SGLANG_OEA_*`): sole consumer `oea_prologue.py` is
  DEFER(LOSSY). First-consumer rule ⇒ defer the keys with the consumer; A10 sets `OEA=0`
  regardless. Confirm the keys are excluded from A06's environ slices.
- **Q4:** the two import lines excluded in A05 C1 (`vt_policy.validate_environment` DEFER-A09,
  `qwen4_exp_dense_fp8_quant_config` C5) stay out of A06; the "revert to REF layout" re-port
  belongs to A09/C5. Confirm ownership.
- **Q5:** Pennyroyal serve scripts are COPY-mandated but are not the canonical A10 launcher
  chain; A10 must audit them against the single-fraction rule before G1 (no second
  `--mem-fraction-static` source).
