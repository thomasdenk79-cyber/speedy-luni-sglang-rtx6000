# U1 reference merge: upstream/main 2026-12-05 → U1 line

- **Branch:** `u1/merge-20261205` (pushed to origin), commit **`0bacb363cf5`**
  - parents: `54268da20e0` (u1/sm120) and `2b71d22d6a0` (upstream/main)
- **`u2/next`:** not pushed. It is still at `54268da20e0` locally and on origin. The U2 worktree is now on `u1/merge-20261205`.
- **Base:** `e06da2ed96f`, with 152 upstream commits.

## Resolutions per file (porting guide)
| File | Resolution |
|---|---|
| disaggregation/decode.py | Kept both imports: our `pb_recovery_fence` (`_PB_TRIM5`, `wait_for_pending_commit`) and upstream's `step_span_utils.detailed_annotations_enabled`. |
| environ.py | Kept our `SGLANG_MM_PREWARM_POOL` and upstream's `SGLANG_MM_RS_MAX_REQUEST_MB`. |
| layers/attention/linear/gdn_backend.py | Kept our `_GDN_AB_STASH_DIRECT`. Dropped `flashinfer_gdn_prefill_default`: upstream #55051 moved it to `linear/selection.py` with per-model resolution. U1 did not change this function. |
| managers/scheduler.py `init_all_cuda_graphs` | Kept our `validate_dl_length_storage` and `graph_capture_gc_phase()`. Inside them, added upstream's `refresh_deep_gemm_layout_memory_budget` between target and draft capture. Upstream's new `init_model_execution_configs` and the PP linker path merged automatically. |
| model_executor/model_runner.py | Imports: `functools` + `gc`. Kept `_boot_gc_setup` and added upstream's `_in_model_scope`. `initialize`: our early/late `prepin_host_arena` logic, then upstream's `self._prepare_loaded_model()` (the remainder runs inside `@_in_model_scope`). Kept `maybe_capture_gdn_recovery_graphs`. Upstream decorates `init_routed_experts_capturer` with `@_in_model_scope`. `forward`: removed `get_model().override(shared_experts=self.model.shared_experts_config)` (the model scope now provides it, #55050/#55052) and kept our `forward_batch_context(forward_batch)`. |
| model_loader/loader.py | Kept `_maybe_start_mtp_draft_prefetch` and added upstream's `model_build_quant_config` / `resolve_model_shared_experts`. `_initialize_model` keeps our `model_class=` kwarg but, as upstream now does, no longer resolves or sets `shared_experts_config`. The U1 MTP-index-plan / PLE-early-read block is kept and uses `self.model_quant_config(model_config)`. |
| speculative/eagle_worker_v2.py | Upstream #55054 removed `speculative_moe_backend_context`, `speculative_moe_a2a_backend_context` and `draft_model_build_scope`. Each use in our hostw draft / draft_extend path and in the adaptive extra-runtime-state capture (`_adaptive_split` path) now uses `draft_model_scope()`. Kept the `LogitsProcessorOutput` import, which our code uses. |

## Risky spots
- **Removed `model.shared_experts_config`:** shared-expert layout and MoE backend now come from the runner/role **model scope**. Any U1 code that builds or runs models outside `ModelRunner.model_context()` or `draft_model_scope()` will raise `_unscoped_model_value`. Examples: the PLE early read, MTP draft prefetch, weight_cache daemon, and adaptive extra states. This has to be exercised on a GPU.
- **Adaptive extra-state capture:** the target graph build in eagle_worker_v2 runs outside the draft scope. Check that upstream wraps the target in its own scope.
- **`maybe_capture_gdn_recovery_graphs`:** not decorated with `_in_model_scope`. It is called from graph capture, which probably already runs in scope. Verify.
- **GDN prefill default:** now decided by `selection.py`, which still covers only SM90/SM100. Behaviour on SM120 is unchanged (Triton).

## Checks
- `git diff --check`: clean. `python -m compileall python/sglang/srt`: OK.
- `ruff --select F821` on `python/sglang/srt`: clean. No references to removed symbols remain in `python/` or `test/`.
- The remaining F401/F811 hits (`kv_cache_configurator.py`, `qwen4_exp_mtp.py`) were already there before the merge.
- **No unit tests or import smoke run.** The host has no Python environment with torch/numpy, and containers were not allowed. Still to run: `test/registered/unit/models/test_qwen4_exp*.py`, `test_qwen4_ple_verify.py`, `unit/layers/moe`, gdn, spec.

## Upstream commits relevant to us
- `2b71d22d6a0` NVFP4 Beam on RTX PRO 6000 (SM120) #52910
- `e46ac094f67` Pi0.5 attention on SM120 (diffusion) #55092
- `f5fc5e26a30` NVFP4 quant overlap (minimax) #51596; `de816f4adb4` NVFP4 DiT load-time quant
- `7e0efb0c1cf` STANDALONE/multi-layer EAGLE drafts with their own MoE runner #55053
- `652b1cd65a4` / `bc223cc4315` / `70e11482364` / `49a73ae3b9a`: per-model scope refactor (MoE, shared experts, linear-attention kernels). **Main porting impact.**
- `e9fe51cf4be` overlap sampling barrier (scheduler); `4a8d6c47014` KDA MTP verify (SM107)
- Qwen4 cookbook/doc commits: `41b48d9d3fe`, `874127ea149`, `0f2576c7873`, `0179a48e23e`, `f05567e4cf5`
- **pyproject:** `python/pyproject.toml` does not change torch, flashinfer, triton or sgl-kernel versions in this range. Only the XPU kernel bump (`01e05f37a80`) touches a kernel version, and it does not apply to us.
