# U2-A03b final report

- Executor/model: `mai-code-2#medium` (preceded by local/qwen3.8 triage)
- `u2/wip`: `f018975ef34` → `4055fbae1a6` (remote matches at final verification)
- Commits:
  - `1ac48464a3c` `U2-A03b: add generic indexed shard filtering`
  - `5949e8bf805` `U2-A03b: wire generic shard filtering`
  - `4055fbae1a6` `U2-A03b: reconcile staged H2D loading`
- Family: `QFN-U2-LOADER` on every commit
- Paths: `environ.py`; `model_loader/weight_utils.py`, `loader.py`; unit tests `test_weight_utils.py`, `test_default_model_loader.py`, `test_u2_h2d_stager.py`.

## Result
- Added fail-open indexed shard filtering and the generic `checkpoint_weight_name_filter` bridge.
- Rebased the shared loader through `_resolve_source`, preserving the legacy `_prepare_weights` tuple API and updating `QuantizedRLModelLoader` atomically.
- Added staged-H2D environment declarations and wrapped the existing CSF/monokernel load path with `staged_h2d`; MTP, QSA, PLE consumer, BF16 diagnostic and MoE bulk branches remain owned by later cards.

## Gates
- `git diff --check` passed on every commit and at `4055fbae1a6`.
- `python3 -m py_compile` passed for every changed Python file.
- `ruff check --select F821` passed for every changed Python file.
- Pinned image `13a05020f335`, read-only mount, `--network none`, `SPEEDY_SKIP_EXT_CHECK=1`:
  - `TestFilterDuplicateSafetensorsFiles::test_generic_shard_filters` passed (direct test invocation, rc 0).
  - `TestDefaultModelLoader::test_weight_name_filter_shard_bridge` passed (direct test invocation, rc 0).
  - `test_staged_h2d_environment_defaults` and `test_stager_copies_cpu_tensor_through_staging_buffer` passed (direct test invocation, rc 0).
- Pytest remains unavailable in the pinned image; no skip-all pass was claimed.
- Worktree is clean; `origin/u2/wip` matches HEAD.

## GPU pending
- A03/A03b's boot gate: load the FP4-Local checkpoint with the newest U2 candidate and make one inference. This belongs to G1, not CPU acceptance.

## Open questions
- None; all 11 A03b inventory items were completed. Later-card exclusions were preserved.
