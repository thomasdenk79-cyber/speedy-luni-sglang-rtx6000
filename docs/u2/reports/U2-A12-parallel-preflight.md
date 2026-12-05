# U2-A12 parallel preflight — protected-fixes check (read-only, pre-G1)

- Executor/model: local/qwen3.8 (read-only preflight subagent; no edits, no GPU, no commit)
- Tree inspected: `/srv/community-repos/speedy-wt/U2`, branch `u2/wip`, HEAD `a8745e71230` (A05-C2 HC), dirty with in-flight A05 GDN-QKVZ work
- Refs: BASE `2b71d22d6a0`, REF `0bacb363cf5`, U2 start `09ce273be2d` (A00), CPU image `13a05020f335` (present)
- Engine state during preflight: UP on :30000 (control engine); only `/v1/models` probed, no inference traffic

## 1. Card and gate situation

- Card (tasks.md §U2-A12): verify both protected A00 fixes survive the A cards;
  `git diff 09ce273be2d -- <file>` must show **only intended REF hunks**; tests: QSA config +
  `--kv-cache-dtype nvfp4` parses; QSA NVFP4 pool sizing uses the QSA method.
- Needs conflict (orchestrator decision needed): tasks.md says Needs = **A04, A06**; `dag.tsv`
  rows 12–14 put A12 after **A09** (and A10 after A12). A04 is ACCEPT; A06–A09, A08 are `todo`;
  A05 is `running` (dirty tree). A12 must not start before A05 lands (one shared-tree writer).
  Effective start = A09 ACCEPT per DAG; the card's own obligations only hard-require A04+A06.
- Reviewer column is `—`; per `tools/dispatch.py:977-979` `reviewer: none` is upgraded to
  `cheap`, and `done`/`awaiting_review` unblock dependents only after independent review PASS
  (AGENTS engine-quality gates, fail-closed).

## 2. Protected fixes — current status (verified at HEAD)

| Fix | Path | A00 commit | Touched by A03/A03b/A04/A05? | REF relation | Status |
|---|---|---|---|---|---|
| QSA exemption for `--kv-cache-dtype nvfp4` (`_is_qwen_qsa_model`, `_check_qsa_kv4_compatibility`) | `python/sglang/srt/arg_groups/kv_cache_hook.py` | `be9012ade57` (in `09ce273be2d`) | **No** (git log/diff `09ce273be2d..HEAD` empty) | **REF == BASE** (no delta rows) | PRESENT, byte-equal to A00 |
| QSA NVFP4 pool sizing (factory select `get_qsa_kv_cache_quant_method` when `is_qwen_qsa`; no dequant workspace) | `python/sglang/srt/model_executor/pool_configurator.py` | `be9012ade57` | **No** | **REF == BASE** | PRESENT, byte-equal to A00 |

- Consequence for the A12 gate: since REF equals BASE on both paths, the correct
  `git diff 09ce273be2d -- <file>` outcome is **completely empty**, not "only REF hunks".
  Record `EMPTY` as intended result; any non-empty diff after A06/A09 land is a violation.
- Dependency symbols confirmed on HEAD:
  `get_qsa_kv_cache_quant_method` @ `fp4_kv_cache_quant_method.py:1085` (A00),
  `is_qwen_qsa` @ `qsa/config.py:91` (BASE stock, unchanged).
- A04 report confirms same ("Protected QSA files … remain untouched"); Opus hunk audit preserved
  "A00 protections, NVFP4 sizing, and deliberate store order".

## 3. Copy/port/drop dispositions (A12 scope)

| Item | Disposition | Proof |
|---|---|---|
| `kv_cache_hook.py` QSA exemption | **KEEP-protected** (U2-only; REF cannot supply it) | commit `be9012ade57`; REF==BASE diff |
| `pool_configurator.py` QSA sizing | **KEEP-protected / ALREADY** | commit `be9012ade57`; REF==BASE diff |
| REF hunks "to port into" these files | **none exist** | `git diff 2b71d22d6a0 0bacb363cf5 -- <both>` empty |
| `MAX_BLOCK_SCALE_FP8` import in `test_qsa_nvfp4_kv.py:549` | **REF source defect, DROP-or-REWORK** (see §6) | symbol absent in BASE/REF/U2 trees |

## 4. Overlap risk assessment

- Neither protected file has a row in `delta-u2.tsv`/`families-u2.tsv`; **no card owns them**,
  so A12 is the sole guardian. The realistic revert vector is an executor copying an entire
  `arg_groups/` or `model_executor/` file from REF (`git checkout REF -- …`); A06's real rows
  are adjacent, never these files.
- REF hunk overlap check (performed): `arg_groups/overrides.py`, `fields/model.py`, `fields/exec_`
  REF diffs contain no `kv_cache`/`qsa` hunks (one unrelated NVFP4-*checkpoint* help string);
  `model_runner.py` REF hunks keep `init_kv_cache_configurator`/`memory_pool_config` as **context
  only** — they do not touch the configurator factory path.
- `qwen_sparse_attn_backend.py` stays A06 (A04 boundary note); `test_server_args.py` is shared
  with A06 rows — A12 tests must be additive classes/methods, no rewrites.
- Family rows: `QFN-U2-QSA-KV` and `QFN-U2-RUNTIME` (`patches/families.yaml:90,103`) are
  `HOLD-REWORK`; RUNTIME `next_proof` explicitly names "the protected-fix check" and
  QSA-KV `next_proof` requires the A06 scope/import/config tests — A12 CPU PASS alone must not
  flip either row to `ACCEPT` (measured G1/G2 evidence required; `family_gate` refuses `ACCEPT`
  without identity matching the family head).
- Live-tree caution: A05 in-flight files (`triton_gdn_fused_proj.py` modified,
  `gdn_qkvz_nvfp4.py` + test untracked) do not include the protected files (verified via
  `git status --short`).

## 5. CPU gates (validated this preflight)

- tasks.md rule-7 command is **broken** for image `13a05020f335`: venv has no `pytest`, and
  `-v U2:/opt/sglang -e PYTHONPATH=/opt/sglang/python` cannot import `test/` modules.
- Working recipe (matches A05's evidence, reproduced today):
  ```bash
  podman run --rm --network none \
    -v /srv/community-repos/speedy-wt/U2/python:/work/python:ro \
    -v /srv/community-repos/speedy-wt/U2/test:/work/test:ro \
    -w /work -e PYTHONPATH=/work/python:/work/test 13a05020f335 \
    python -m unittest -v registered.unit.layers.attention.test_qsa_nvfp4_kv.<Class> \
                        registered.unit.server_args.test_server_args.<Class>
  ```
  Never set an empty `CUDA_VISIBLE_DEVICES` (breaks `test_utils.py`, per A05).
- Gate run executed by this preflight:
  `TestQSANVFP4Recipe` (6) + `TestKV4Compatibility` (21) = **27 tests, 26 OK, 1 ERROR** in
  623 s (`TestKV4Compatibility` fully green on CPU).

## 6. Gate defect found (must be resolved by A12 or an A04 rework)

- `test/registered/unit/layers/attention/test_qsa_nvfp4_kv.py::TestQSANVFP4Recipe.test_block_format_constants_match_the_quantizer`
  fails: `ImportError: cannot import name 'MAX_BLOCK_SCALE_FP8' from
  'sglang.srt.layers.quantization.kvfp4_tensor'`.
- `MAX_BLOCK_SCALE_FP8` exists in **no** tree (grep over BASE, REF `0bacb363cf5`, U2 HEAD):
  the copied REF test references a never-existing symbol — same defect class as the rejected
  A04 `QSA_VARIANT_TOKENWISE` DSA row. Expected value is already local:
  `nvfp4_kv.FP8_E4M3_MAX = 448.0`, and `kvfp4_tensor.E2M1_MAX = 6.0` matches.
- Fix options (semantic decision, cheap): (a) correct the test to compare against
  `nvfp4_kv.FP8_E4M3_MAX` and `kvfp4_tensor`'s real constants; (b) `DROP`-with-evidence the one
  assertion with a family-register note. Do not deselect silently.
- Efficiency note: `CustomTestCase` wraps methods in `retry()`; an ImportError re-runs the body
  several times (623 s vs 5 s when the class runs isolated) — fix the import or expect minute-scale
  stalls per broken test.

## 7. Coverage gaps A12 must close (new additive CPU tests)

1. **QSA exemption branch** (untested today): drive `handle_kv4_compatibility` with
   `kv_cache_hook.model_config_of` patched to a QSA hf_config (pattern exists at
   `test_server_args.py:3877`); assert: `nvfp4` passes silently; `fp4_mx_block16` raises
   `ValueError`; CUDA non-SM100/SM120 raises; `--disaggregation-mode`, `--enable-lmcache`,
   `attn_cp_size>1`, `--enable-hierarchical-cache` each raise (fail-closed list).
2. **Pool sizing uses the QSA method** (untested at the wiring level): today
   `TestQSANVFP4Recipe` covers the QSA method itself (576 B/layer cell, no dq workspace) and
   `test_qsa.py` covers `is_qwen_qsa` detection, but **nothing exercises the
   `DefaultPoolConfigurator` factory selection**. Add a test patching `is_qwen_qsa` and asserting
   the QSA factory is selected for QSA hf_config and the generic one otherwise (FP4 branch,
   `pool_configurator.py:660-684` region).
3. Regression anchor: keep `TestKV4Compatibility` (non-QSA path) green — it already is.

## 8. GPU-pending checks (carry into G1)

- Boot `--kv-cache-dtype nvfp4` on the QSA profile via `run-u2.sh`: the exemption + pool sizing
  are the suspected U1 no-log-boot / OOM guards — first-boot proof is A12's binding evidence
  (`/health` 200, no silent `ValueError` from `_check_qsa_kv4_compatibility`, KV capacity sane,
  no OOM; ties to `QFN-R01-MEMACCT`).
- Full `test_qsa_nvfp4_kv.py` `TestQSANVFP4Gathers`/`TestQSANVFP4FP8Scratch` (CUDA-conditional;
  `DEVICE="cuda"` when available).
- From A04 report: G1 boot of the whole QSA-KV stack (eager/captured/D16 metadata already CPU-proven).
- From A05 report: `test_qwen4_ple_fusion.py`, 3 skipped GPU PLE-table tests, boot with NVFP4 PLE +
  `SGLANG_PLE_HOST_ALLOC*`/`SGLANG_PLE_EARLY_READ`; HC: `test_hc_mix_triton.py` (9 cases) + CUDA JIT
  combine.
- G1 needs A08 + A11 + C01 additionally; A12 cannot gate G1 alone.

## 9. Landing / review obligations before G1

- Expected A12 landing: **no engine commit** if the verification stays green (mirrors A03b
  `no A03b source delta` precedent); if a re-port is needed: one commit per fix,
  `Source: <sha> <path>` lines, `Family: QFN-U2-QSA-KV` (pool side) or `QFN-U2-RUNTIME`
  (arg-hook side), pushed to `u2/wip` per commit, landing recorded via `bin/alog` + report.
- Independent review before `done` (dispatch upgrade to `cheap`); parent judge decides on
  evidence. Per current AGENTS rules, the GPU bundle that includes A12's families needs the
  double independent review (MAI orchestrator + `local/qwen3.8`) with **PASS/PASS** before any
  boot switch, and the bundle manifest must carry hypothesis, source hunk/commit,
  shape/dtype/profile, metrics, exactness, failure mode, decision, next proof, reviewer per family.
- Report file: `docs/u2/reports/U2-A12.md` (this preflight is the parallel preparation for it);
  orchestrator lands notes via `tools/u2-notes-commit.sh`. No plans/results stay in `/tmp`.

## 10. Open questions for the orchestrator (not guessed)

1. Needs source of truth: tasks.md (A04+A06) vs dag.tsv (A09). Recommend DAG until G1, then A12
   runs once after A06/A09 as the last protected-fix guard before A10/A11/C01.
2. Disposition of the dangling `MAX_BLOCK_SCALE_FP8` test: test fix (a) vs drop-with-evidence (b).
3. Whether A12's two new test classes are committed under `QFN-U2-QSA-KV` or get their own
   `QFN-U2-STARTUP`-adjacent family row (they guard both files simultaneously).
4. A08 (`todo`, Opus card outstanding) gates A09 and therefore the DAG-ordered A12 start — confirm
   the A08 design dispatch so the chain does not idle.
