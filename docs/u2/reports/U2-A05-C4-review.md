# U2-A05 C4 (GDN backends/mamba) — independent read-only review

- Reviewer: local `qwen3.8` subagent, read-only; no engine edits, no staging, no commit, no GPU, no port 30000.
- Reviewed object: commit `5451e6fd778` "U2-A05: port GDN backends and mamba kernels (C4)" plus correction
  `2b99edb9fef` "U2-A05: publish runtime context in GDN flashinfer alignment test" on `u2/wip`
  at `/srv/community-repos/speedy-wt/U2`; local ref equals `origin/u2/wip` at `2b99edb9fef` (landing = commit
  on the ref, verified 2026-12-05).
- Final re-review (same reviewer, P0): re-ran the full battery at head `2b99edb9fef`; result in §8 —
  **verdict flipped REWORK → PASS**.
- Card: `docs/u2/reports/U2-A05-execution-plan.md` §1 C4. REF `0bacb363cf5`, BASE `2b71d22d6a0`.
- CPU/static battery run in pinned image `localhost/speedy-nightly-base:47c790c8` (`13a05020f335`) with
  `PYTHONPATH=/work/python`, scratch trees built by `git archive` (head and pre-C4 `0e434486a6d`).

## Verdict: **PASS** (initial review REWORK → closed by correction `2b99edb9fef`, re-review in §8)

Initial review found one blocking item: C4 broke three **already-green cpu_ci-registered** tests because the
REF-exact `gdn_flashinfer.py` hunk calls `get_exec()` on the `target_verify` path (line 1080) and the BASE
alignment test never published the `exec` config namespace. The landed correction fixes it exactly on the
test side (canonical `override_server_args` install/addCleanup-restore fixture), production stays REF-exact,
and the full battery is green at head — see §5 and §8. All card requirements are now proven.

## 1. Path set — matches the card exactly

Commit touches 10 files = the 8 card paths + 2 additional `test/` COPY rows from the card list
(`test_gdn_dsl_object_cache.py`, `test_gdn_prefill_warm.py` are at `test/` root per REF) — all card-sanctioned:

| Path | Card action | Verified |
|---|---|---|
| `python/sglang/srt/layers/attention/linear/gdn_backend.py` | PORT (14 hunks) | byte-identical to REF |
| `python/sglang/srt/layers/attention/linear/kernels/gdn_flashinfer.py` | PORT (9) | byte-identical to REF |
| `python/sglang/kernels/ops/mamba/causal_conv1d_triton.py` | PORT (8) | byte-identical to REF |
| `python/sglang/kernels/ops/mamba/mamba_state_scatter_triton.py` | PORT (2) | byte-identical to REF |
| `test/registered/unit/server_args/test_gdn_mtp_cache_mode.py` | COPY (CPU gate) | **modified**, see §2 |
| `test/registered/attention/unittests/gdn/test_recover_ssm_sm120.py` | COPY (cuda_ci, not a gate) | byte-identical; `register_cuda_ci` only |
| `test/registered/kernels/ops/mamba/test_causal_conv1d_chain_parallel.py` | COPY (GPU-pending) | **modified**, see §2 |
| `test/srt/layers/test_gdn_wy_t16_strided.py` | COPY (GPU-pending) | byte-identical; no CI registration |
| `test/test_gdn_dsl_object_cache.py` | COPY (GPU-pending) | byte-identical; no CI registration |
| `test/test_gdn_prefill_warm.py` | COPY (GPU-pending) | byte-identical; no CI registration |

Forbidden-boundary check: the commit touches **no** file outside the card set — no `model_runner.py`,
`memory_pool.py`, `kv_cache_configurator.py`, `server_args.py`, `arg_groups/fields/exec_.py`, `environ.py`,
`qsa/`, `hyperconnection.py` (confirmed via `git show --stat`). Note: card path name `gdn_backend.py` resolves
to `python/sglang/srt/layers/attention/linear/gdn_backend.py` (14 REF hunks verified at that path).

## 2. The two deviations are sound and honestly documented

1. **`test_gdn_mtp_cache_mode.py` gate de-registration** — `register_cpu_ci` commented out with a DEFERRED
   note; `ServerArgs.__new__(ServerArgs)` → `ServerArgs(model_path="dummy")`. Both independently verified as
   necessary, and the note is accurate:
   - `_validate_gdn_mtp_cache_mode` has **no production definition at REF** (`git grep '_validate_gdn_mtp_cache_mode' 0bacb363cf5`
     → test file only; also absent from `h4-trims/patches/05-recovery-commit.patch`). The REF test is red at REF
     (AttributeError after construction is fixed — reproduced: `Ran 8 tests ... FAILED (errors=12)`, all
     `AttributeError: 'ServerArgs' object has no attribute '_validate_gdn_mtp_cache_mode'`).
   - The original `ServerArgs.__new__(ServerArgs)` hack is blocked by msgspec at this revision
     (`ServerArgs` mro = `Struct/_StructMixin`; call raises `TypeError: object.__new__(ServerArgs) is not safe`) —
     independently reproduced in the pinned image. The `make_server_args` fix is the codebase-canonical
     `ServerArgs(model_path="dummy")` idiom used by `test_server_args.py`.
   - The field/validator genuinely belongs to A06: the REF field lives in `arg_groups/fields/exec_.py`
     (`gdn_mtp_cache_mode`), an A06[RUNTIME] row. De-registering (with re-arm note) matches the A04 precedent
     `0e21d33605c`; the two `gdn_flashinfer` classes kept in the file are green on CPU (verified: OK).
2. **`test_causal_conv1d_chain_parallel.py`** — REF delta is the removal of two unused imports
   (`itertools`, `os`) only; no logic touched. F401-cleanliness fix, acceptable.

## 3. A06/A04 dependency hygiene — clean

- The four C4 files contain **no** `SGLANG_OPT_GDN_FRONT_OVERLAP`, no `vt_policy` import, no
  `gdn_qkvz_nvfp4 import prepare`, no QSA/dsa symbols (grep at landed blobs; card claim re-verified).
- Every `envs.*` key referenced by the REF versions of the four files (6 keys, incl.
  `SGLANG_GDN_PREFILL_GRAPH_MAX_SEQS`, `SGLANG_ENABLE_GDN_PREFILL_GRAPH_EXTEND`) is already declared in head
  `environ.py` ⇒ C4 correctly needs no environ hunk, and none landed.
- New top-level imports REF-vs-BASE for the four files are stdlib/typing only (`os`, `Dict`, `perf_counter`);
  all referenced modules (`runtime_context`, `speculative.ragged_verify`, `gdn_prefill_track`,
  `kda_prefill_track`, `gdn_flydsl`, `state_pool_io`, `ptr_table`, `batch_invariant_ops` package,
  `prefill_cuda_graph_runner.external_prefill_body`/`get_prefill_num_tokens_to_capture`) exist at head.
  The `ModelRunner` imports are BASE-carried typing-only usage, not A06 wiring.
- Plan §3 negative check: the `_QSA_INDEXER_OVERLAP_TOKEN_THRESHOLD` hits in `models/` are **BASE-carried
  upstream code** (2 occurrences already at `2b71d22d6a0` and at pre-C4 head; C4/C1 added none). The broad
  `dsa_` grep hits in models/ are upstream DeepSeek/Kimi code, all pre-BASE. Compliant.

## 4. CPU/static gate battery (pinned image, independent re-run on landed blobs)

| Check | Result |
|---|---|
| `git diff --check` | clean |
| Family trailer / single logical unit / pushed to `origin/u2/wip` | `Family: QFN-U2-MODEL` present; ref = `5451e6fd7789f01a…` |
| `python -m py_compile` (4 prod + all 6 tests) | OK |
| ruff `--select F821,F401,F811,F841` (all 10 landed files, host ruff; image has none) | All checks passed |
| Import closure: `gdn_backend`, `gdn_flashinfer`, `causal_conv1d_triton`, `mamba_state_scatter_triton` in image | OK |
| `test_gdn_mtp_cache_mode.TestFiRecoveryKernel` + `TestFlashInferTargetVerifyPolicy` (the retained CPU content) | **OK** (8 tests) |
| A05 own CPU gates (`ple_rows`, `gdn_qkvz_nvfp4`, `hc_combine_dispatch`, `qwen4_exp_nvfp4_ple`, `qwen4_exp_ple_table`, `qwen4_ple_verify`) | **OK** (Ran 60, skipped=3 — no A05 regression) |
| Adjacent cpu_ci tests re-run at C4 head | see §5 |

Adjacent CPU regression set (every `register_cpu_ci` file in the tree touching the four C4 modules — broader
than the card's own list): green — `test_eagle_binding`, `test_gdn_prefill_backend_policy`,
`test_linear_state_pool_padding`, `test_linear_state_staging`, `test_mamba_track_state_dtype`,
`test_gdn_mis_metadata`, `test_mamba_state_scatter_triton`, `test_declared_parts`, `test_ptr_table`,
`test_gdn_replayssm_dflash_commit`, `test_ngram_mamba_verify_update` (96 tests, OK except the two items
below). Pre-existing, not C4: `test.registered.cpu.test_causal_conv1d` and
`test.registered.unit.mem_cache.kv.test_forward_state_slots` fail identically (`_FailedTest` import-time
errors) at pre-C4 `0e434486a6d` and at C4 head.

## 5. Blocking finding (initial review) — C4 regressed three green cpu_ci tests — **RESOLVED by `2b99edb9fef`**

`test/registered/unit/layers/attention/test_gdn_flashinfer_alignment.py` `TestFlashInferGDNAlignment`:

- `test_mtp_padded_capture_uses_stable_exact_batch_workspace_and_copies_back`
- `test_mtp_padded_workspace_is_reused_across_sequential_layer_pools`
- `test_mtp_pool_sized_batch_keeps_zero_copy_fast_path`

Evidence: **green at pre-C4** `0e434486a6d` (full module `OK`), **red at C4** `5451e6fd778` —
`ValueError: config namespace 'exec' not published` from
`gdn_flashinfer.py:1080` `getattr(get_exec().mamba, "gdn_mtp_cache_mode", "full") == "none":`
inside `target_verify`. The REF alignment test is byte-identical to BASE (never updated at REF) ⇒ the donor
REF tree carried the same red; the card's COPY set missed the required test-side companion hunk. Runtime
behaviour is unaffected (the real engine publishes the `exec` bag), so this is a CPU-harness gap, not a
correctness defect — but AGENTS gates require CPU/unit green **per commit** before the bundle ships.

**Required rework (test-side only, production blobs stay REF-exact):** publish a minimal stub `exec`
config bag with `mamba.gdn_mtp_cache_mode="full"` for the three calls, using the codebase-canonical fixture
pattern already present in the green sibling `test_gdn_prefill_backend_policy.py::_publish`
(`sglang.srt.runtime_context.publish` + cleanup). Keep the three tests otherwise untouched; re-run the
module to green in image `13a05020f335`. Alternative (judge's call, not recommended): wrap the `getattr` in
a context-missing fallback — deviates from REF and hides the CPU-publish gap.

## 6. Non-blocking recommendations

1. Add an explicit class-level skip to the deferred `TestValidateGdnMtpCacheMode` (e.g.
   `unittest.expectedFailure`-free `skipUnless(validator exists, "A06 validator pending")`) so a manual
   `python -m unittest` discovery run does not resurface it as an unexplained failure. The A04 precedent
   deleted the file; keeping it with the DEFERRED note is acceptable, the comment (re-arm at A06) is the
   right trail — mirror it in the A06 card/families row so the re-arm cannot be lost.
2. Pre-existing CPU failures `test.registered.cpu.test_causal_conv1d` and
   `test.registered.unit.mem_cache.kv.test_forward_state_slots` (loader errors, both revisions) deserve a
   tracked HOLD-REWORK entry — they are CI-registration gaps, unrelated to A05.

## 7. Judge summary

| Gate | State |
|---|---|
| Card path set + A06/A04 exclusions | PASS |
| REF fidelity (4 PORT + 4 COPY byte-exact; 2 documented minimal deviations) | PASS |
| Static (py_compile, ruff F*, import closure, git diff --check) | PASS |
| C4 own CPU content in pinned image | PASS (retained classes green; deferral reason verified at REF) |
| A05 regression battery (60 tests) | PASS |
| Whole-tree CPU CI touching C4 modules, re-run at corrected head `2b99edb9fef` | PASS — 3 regressions closed (§8) |

**Final verdict: PASS** (initially REWORK). The §5 test-side hunk landed as `2b99edb9fef`; the independent
re-review (§8) re-ran the full battery green at head. No engine edits, no staging, no commits, no GPU, no
port 30000 were performed by this review.

## 8. Independent final re-review at corrected head `2b99edb9fef` (P0, same reviewer, 2026-12-05)

An executor-side note had been appended here claiming the correction was verified by the executor's own
re-run; per review independence it is replaced by the reviewer's own evidence below.

- **Correction shape:** `2b99edb9fef` touches exactly one file
  (`test/registered/unit/layers/attention/test_gdn_flashinfer_alignment.py`, +12 lines), trailer
  `Family: QFN-U2-MODEL`, local ref == `origin/u2/wip` at `2b99edb9fef478253d18a86a20d942b20ec76237`.
  `git diff --name-only 5451e6fd778..2b99edb9fef` = that one test file — production untouched by the fix.
- **Production REF equality re-proven at head:** all four C4 prod files still byte-identical to REF
  (`git rev-parse` blob hash equality vs `0bacb363cf5`): `gdn_backend.py`, `gdn_flashinfer.py`,
  `causal_conv1d_triton.py`, `mamba_state_scatter_triton.py`. Combined card path set (10 files) + the one
  test-side companion = 11 files in `0e434486a6d..2b99edb9fef`; no forbidden A06 file touched
  (`model_runner`, `memory_pool`, `kv_cache_configurator`, `server_args`, `exec_.py`, `environ` absent).
- **The hunk is the suggested canonical fixture:** `TestFlashInferGDNAlignment.setUp` does
  `override = get_context().override_server_args(); override.install(); self.addCleanup(override.restore)`
  — same idiom as the green sibling `test_gdn_prefill_backend_policy.py::_publish`
  (`runtime_context.py:1221 def override_server_args`, `_ServerArgsOverride.install/restore`). No unknown
  leaf published: `exec.mamba` exists, `gdn_mtp_cache_mode` absent ⇒ the REF `getattr` default `"full"`
  keeps the WY none-mode branch off, so the three tests exercise the identical code path as pre-C4.
  (Note: §5's recommendation named the API loosely as `runtime_context.publish`; the exact canonical API
  is `override_server_args` as used — recommendation intent unchanged.)
- **Independent battery at `2b99edb9fef`** (pinned image `13a05020f335`, `git archive` scratch,
  `PYTHONPATH=/work/python`, cwd `/work`):
  | Check | Result |
  |---|---|
  | `test_gdn_flashinfer_alignment` module (was errors=3 at `5451e6fd778`) | **OK** — all 10 tests |
  | 68-test set = 60 A05 gates + 8 retained C4 classes (`TestFiRecoveryKernel`, `TestFlashInferTargetVerifyPolicy`) | **OK** (skipped=3 pre-existing cuda-gated) |
  | Combined run incl. alignment module in one process | OK (Ran 78, skipped=3) |
  | Shared-process leak check: 12 cpu_ci modules touching C4 modules | **OK** (Ran 139, skipped=8) — the new `setUp` override restores cleanly via `addCleanup` |
  | `git diff --check 5451..2b99` / py_compile / ruff `F821,F401,F811,F841` on the changed test | all clean |
  | A06 exclusions at head (4 prod files + fixed test): no `FRONT_OVERLAP`, no `vt_policy`, no `gdn_qkvz_nvfp4 import prepare` | clean |
  | Excluded from battery: `test_causal_conv1d`, `test_forward_state_slots` loader errors — identical at pre-C4 and both C4 revisions, untouched by the fix (pre-existing, §6.2) |
- **Verdict:** every §7 gate is green at the corrected head → **PASS**. §6 recommendations stand for the
  notes backlog (A06 re-arm of the commented `register_cpu_ci` must be tracked on the A06 card; the two
  pre-existing CPU loader failures deserve a HOLD-REWORK entry). The reviewer made no engine edits, no
  staging, no commits, no GPU, no port 30000 access; this report is written to the notes repo only
  (uncommitted, per dispatch).

