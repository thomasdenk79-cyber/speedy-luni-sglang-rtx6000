# U2-A02 draft report

OPUS SIGN-OFF: ACCEPT — 2026-12-05, Opus 5.5; BASE `2b71d22d6a0`, REF `0bacb363cf5`, U2 start `09ce273be2d`.

Sign-off conditions (binding for A03–A09):
- The 93 former NEEDS-OPUS rows are signed **DEFER** with their later card: FI-OVERLAY/assembler/flashinfer-0.7.5-port → **A08**; SM120 MoE/expert_tier/topk/router/bulk-loader → **A07 (route off) then D card**; HiCache/NIXL → **HICACHE late card**; OEA/oea_prologue → **LOSSY opt-in card**; speculative dl/vt/ngram/context-vocab, hc_*_triton, w8a16_gemv → **post-G2 B/C ports**. DEFER is a valid disposition, not a blocker; none is required for G1.
- 7 upstream-shared `M` rows were COPY and are now **PORT** (hunk port of `git diff BASE REF -- path`): `launch_server.py`, `entrypoints/http_server.py`, `test/simple_eval_common.py`, and four modified upstream tests.
- All 113 missing test mappings are resolved: 93 map to concrete REF test paths (or the row is itself the test); 20 are `NEW-TEST-REQUIRED in <unit>: <exact path>` and are part of that unit's Done criterion.
- `.github/**` and the 5 `D` rows are KEEP-BASE (verified). Gates re-checked: 444 rows, 444 unique paths, set == `delta-u2.tsv`, no COPY on a U2-touched path, every COPY/PORT row has family/unit/feature/test/prereq.
- A06 holds 50 rows: executor must still assign each RUNTIME hunk to its first consumer per tasks.md; `loader.py`, `qwen4_exp.py`, `environ.py`, `model_runner.py`, `eagle_worker_v2.py` stay PORT split by hunk.

## Gates
- Rows: 444.
- Unique paths: 444.
- Path set mismatch vs `delta-u2.tsv`: empty.
- Header and required semantic fields: all nonempty (16/16 columns; blank source fields normalized to `NONE`).

## Counts by disposition

| Disposition | Count |
|---|---:|
| COPY | 127 |
| PORT | 92 |
| ALREADY | 11 |
| KEEP-BASE | 35 |
| DEFER | 93 |
| DROP | 86 |

## Counts by family

| Family | Count |
|---|---:|
| LOADER | 17 |
| QSA-KV | 33 |
| MODEL | 38 |
| RUNTIME | 63 |
| MOE | 21 |
| FI-OVERLAY | 42 |
| SPEC | 56 |
| LAUNCHER | 6 |
| STARTUP | 2 |
| LOSSY | 3 |
| HICACHE | 14 |
| TEST | 41 |
| KEEP | 27 |
| EXCLUDE | 81 |

## NEEDS-OPUS list

Resolved by Opus sign-off above: all 93 rows are signed DEFER with the later card named there (labels below kept for traceability).

- `configs/pennyroyal/nixl-posix.toml` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `flashinfer-overlays/MANIFEST.json` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vt/LICENSE` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vt/flashinfer/data/csrc/fused_moe/cutlass_backend/cutlass_fused_moe_kernels.cuh` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vt/flashinfer/data/csrc/fused_moe/cutlass_backend/flashinfer_cutlass_fused_moe_binding.cu` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vt/flashinfer/data/csrc/nv_internal/tensorrt_llm/kernels/cutlass_kernels/include/moe_kernels.h` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vt/flashinfer/fused_moe/core.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vt/flashinfer/fused_moe/tactic_rows_policy.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vt/flashinfer/gdn_kernels/delta_rule_dsl/custom_compile_cache.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vt/flashinfer/gdn_kernels/gdn_aot_cache.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vt/flashinfer/gdn_kernels/gdn_decode_bf16_state.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vt/flashinfer/gdn_kernels/gdn_decode_bf16_wy_output_only.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vt/flashinfer/jit/core.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vt/flashinfer/jit/fused_moe.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/LICENSE` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/flashinfer/_pinned_workspace.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/flashinfer/data/csrc/fused_moe/cutlass_backend/cutlass_fused_moe_kernels.cuh` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/flashinfer/data/csrc/fused_moe/cutlass_backend/flashinfer_cutlass_fused_moe_binding.cu` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/flashinfer/data/csrc/nv_internal/tensorrt_llm/kernels/cutlass_kernels/include/moe_kernels.h` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/flashinfer/decode.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/flashinfer/fused_moe/core.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/flashinfer/gdn_kernels/delta_rule_dsl/custom_compile_cache.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/flashinfer/gdn_kernels/gdn_aot_cache.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/flashinfer/gdn_kernels/gdn_decode_bf16_state.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/flashinfer/gdn_kernels/gdn_decode_bf16_wy_output_only.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/flashinfer/jit/core.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/flashinfer/jit/fused_moe.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `flashinfer-overlays/vtoea/flashinfer/prefill.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `oea` — NEEDS-OPUS: DEFER because output-changing lossy edition must remain opt-in and is intentionally separate.
- `python/sglang/kernels/jit/csrc/gemm/sm120_nvfp4_moe_swiglu.cuh` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/kernels/ops/moe/moe_router_softmax_fast.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/kernels/ops/speculative/context_vocab.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/kernels/ops/speculative/sparse_rs.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/kernels/ops/speculative/sparse_verify.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/layers/hc_combine_fused_triton.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/layers/hc_fused_triton.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/layers/hc_mix2_triton.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/layers/moe/expert_tier/__init__.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/moe/expert_tier/integration.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/moe/expert_tier/keeper.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/moe/expert_tier/kernels.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/moe/expert_tier/predict.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/moe/expert_tier/reference.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/moe/expert_tier/source.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/moe/expert_tier/state.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/moe/expert_tier/trace.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/moe/fused_moe_triton/layer.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/moe/moe_runner/flashinfer_cutlass.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/moe/oea_prologue.py` — NEEDS-OPUS: DEFER because output-changing lossy edition must remain opt-in and is intentionally separate.
- `python/sglang/srt/layers/moe/prune_singleton.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/moe/router_gemv.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/moe/topk.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/layers/quantization/w8a16_gemv.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/managers/cache_controller.py` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `python/sglang/srt/mem_cache/hicache_storage.py` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `python/sglang/srt/mem_cache/hybrid_cache/hybrid_cache_controller.py` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `python/sglang/srt/mem_cache/pool_host/base.py` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `python/sglang/srt/mem_cache/pool_host/common.py` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `python/sglang/srt/mem_cache/pool_host/mamba.py` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `python/sglang/srt/mem_cache/pool_host/mha.py` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `python/sglang/srt/mem_cache/storage/mmap/mmap_allocator.py` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `python/sglang/srt/mem_cache/storage/nixl/hicache_nixl.py` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `python/sglang/srt/mem_cache/storage/nixl/nixl_registry.py` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `python/sglang/srt/model_loader/moe_bulk_loader.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `python/sglang/srt/speculative/NGRAM_CHAIN.md` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/speculative/dl_graph.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/speculative/dl_kernels.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/speculative/dl_policy.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/speculative/draft_context_vocab.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/speculative/draft_lru_vocab.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/speculative/hostw_policy.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/speculative/mtp_recur_head.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/speculative/ngram_chain_worker.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/speculative/vt_kernels.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `python/sglang/srt/speculative/vt_policy.py` — NEEDS-OPUS: DEFER because late qualification or ABI/numerics dependency is not established from this inventory alone.
- `test/registered/kernels/ops/gemm/test_sm120_nvfp4_moe_swiglu.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `test/registered/unit/layers/moe/test_donor_sm120_swiglu_gate.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `test/registered/unit/mem_cache/test_hicache_load_back_timing.py` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `test/registered/unit/mem_cache/test_qsa_nvfp4_hicache.py` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `test/srt/layers/test_oea_prologue.py` — NEEDS-OPUS: DEFER because output-changing lossy edition must remain opt-in and is intentionally separate.
- `test/test_expert_tier_interpreter.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `test/test_expert_tier_launcher.py` — NEEDS-OPUS: DEFER because SM120 MoE route/eligibility requires numeric and FI qualification.
- `test/test_hicache_prepin_launcher.py` — NEEDS-OPUS: DEFER because HiCache/NIXL is intentionally separate and scheduled after startup/launcher qualification.
- `tools/assemble_flashinfer.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `tools/flashinfer-0.7.5-port/binding.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `tools/flashinfer-0.7.5-port/check_imports.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `tools/flashinfer-0.7.5-port/cmds.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `tools/flashinfer-0.7.5-port/compile.sh` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `tools/flashinfer-0.7.5-port/compile_binding.sh` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `tools/flashinfer-0.7.5-port/core.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `tools/flashinfer-0.7.5-port/cuh.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `tools/flashinfer-0.7.5-port/imports.json` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.
- `tools/flashinfer-0.7.5-port/imports.py` — NEEDS-OPUS: DEFER because overlay equivalence to stock FlashInfer 0.7.5.post1 requires A08 ABI/source reconciliation.

## Missing tests

Resolved: see `test_node_ids` in the TSV (93 concrete REF paths, 20 `NEW-TEST-REQUIRED` with exact path). List below is historical.

- `configs/pennyroyal/serve-flash-next.sh` (A06)
- `configs/pennyroyal/serve-qwen38-27b-dflash2.sh` (A06)
- `python/sglang/__init__.py` (A06)
- `python/sglang/_front_timing.py` (C01-C06)
- `python/sglang/kernels/jit/csrc/elementwise/hc_combine.cuh` (A05)
- `python/sglang/kernels/jit/cute_dsl_cache.py` (C01-C06)
- `python/sglang/kernels/jit/utils/compile/ninja.py` (A06)
- `python/sglang/kernels/jit/utils/compile/toolchain.py` (A06)
- `python/sglang/kernels/ops/attention/fla/fused_sigmoid_gating_recurrent.py` (A06)
- `python/sglang/kernels/ops/attention/triton_gdn_fused_proj.py` (A05)
- `python/sglang/kernels/ops/elementwise/elementwise.py` (A06)
- `python/sglang/kernels/ops/elementwise/fast_topk.py` (A06)
- `python/sglang/kernels/ops/elementwise/hc_combine.py` (A05)
- `python/sglang/kernels/ops/elementwise/hc_mix.py` (A05)
- `python/sglang/kernels/ops/mamba/causal_conv1d_triton.py` (A05)
- `python/sglang/kernels/ops/mamba/mamba_state_scatter_triton.py` (A05)
- `python/sglang/kernels/ops/speculative/__init__.py` (A09)
- `python/sglang/kernels/ops/speculative/eagle.py` (A09)
- `python/sglang/kernels/ops/speculative/pb_dl.py` (A09)
- `python/sglang/kernels/ops/speculative/reject_sampling.py` (A09)
- `python/sglang/kernels/ops/speculative/topk1.py` (A09)
- `python/sglang/kernels/triton_pdl.py` (A06)
- `python/sglang/launch_server.py` (A10)
- `python/sglang/srt/arg_groups/cuda_graph_hook.py` (A06)
- `python/sglang/srt/arg_groups/fields/exec_.py` (A06)
- `python/sglang/srt/arg_groups/fields/model.py` (A06)
- `python/sglang/srt/arg_groups/fields/spec.py` (A06)
- `python/sglang/srt/arg_groups/overrides.py` (A06)
- `python/sglang/srt/arg_groups/speculative_hook.py` (A09)
- `python/sglang/srt/configs/model_config.py` (A06)
- `python/sglang/srt/configs/qwen3_5.py` (A06)
- `python/sglang/srt/disaggregation/decode.py` (A06)
- `python/sglang/srt/disaggregation/prefill.py` (A06)
- `python/sglang/srt/distributed/bootstrap.py` (A06)
- `python/sglang/srt/entrypoints/engine.py` (A06)
- `python/sglang/srt/entrypoints/http_server.py` (A10)
- `python/sglang/srt/layers/attention/hybrid_linear_attn_backend.py` (A06)
- `python/sglang/srt/layers/attention/linear/gdn_backend.py` (A05)
- `python/sglang/srt/layers/attention/qsa/decode_attn.py` (A04)
- `python/sglang/srt/layers/attention/qsa/dsa_indexer.py` (A04)
- `python/sglang/srt/layers/attention/qsa/graph_metadata.py` (A04)
- `python/sglang/srt/layers/attention/qsa/metadata.py` (A04)
- `python/sglang/srt/layers/attention/qsa/mqa.py` (A04)
- `python/sglang/srt/layers/attention/qsa/qsa_indexer.py` (A04)
- `python/sglang/srt/layers/attention/qsa/sparse_attn.py` (A04)
- `python/sglang/srt/layers/attention/qwen_sparse_attn_backend.py` (A06)
- `python/sglang/srt/layers/hc_mix_triton.py` (A05)
- `python/sglang/srt/layers/hyperconnection.py` (A05)
- `python/sglang/srt/layers/layer_boundary/residual/gated.py` (A06)
- `python/sglang/srt/layers/linear.py` (A06)
- `python/sglang/srt/layers/logits_processor.py` (A06)
- `python/sglang/srt/layers/mtp_entry.py` (A06)
- `python/sglang/srt/layers/quantization/fp8.py` (A03)
- `python/sglang/srt/layers/quantization/nvfp4_dense.py` (A03)
- `python/sglang/srt/layers/quantization/nvfp4_online.py` (A03)
- `python/sglang/srt/layers/quantization/unquant.py` (A03)
- `python/sglang/srt/layers/quantization/utils.py` (A03)
- `python/sglang/srt/layers/quantization/w4a16_nvfp4_gemv.py` (A03)
- `python/sglang/srt/managers/data_parallel_controller.py` (A06)
- `python/sglang/srt/managers/detokenizer_manager.py` (A06)
- `python/sglang/srt/managers/overlap_utils.py` (A06)
- `python/sglang/srt/managers/scheduler.py` (A06)
- `python/sglang/srt/managers/scheduler_components/weight_updater.py` (A06)
- `python/sglang/srt/managers/tokenizer_manager.py` (A06)
- `python/sglang/srt/managers/utils.py` (A06)
- `python/sglang/srt/mem_cache/allocator/base.py` (A04)
- `python/sglang/srt/mem_cache/fp8_kv_store.py` (A04)
- `python/sglang/srt/mem_cache/hybrid_cache/hybrid_pool_assembler.py` (A04)
- `python/sglang/srt/mem_cache/kv_cache_configurator.py` (A04)
- `python/sglang/srt/mem_cache/l2_transfer.py` (A04)
- `python/sglang/srt/mem_cache/mamba_checkpoint_pool.py` (A04)
- `python/sglang/srt/mem_cache/memory_pool.py` (A04)
- `python/sglang/srt/mem_cache/pb_recovery_fence.py` (A04)
- `python/sglang/srt/mem_cache/qsa_kv_pool.py` (A04)
- `python/sglang/srt/model_executor/forward_batch_info.py` (A06)
- `python/sglang/srt/model_executor/forward_context.py` (A06)
- `python/sglang/srt/model_executor/input_buffers.py` (A06)
- `python/sglang/srt/model_executor/runner/base_cuda_graph_runner.py` (A06)
- `python/sglang/srt/model_executor/runner/decode_cuda_graph_runner.py` (A06)
- `python/sglang/srt/model_executor/runner/eager_runner.py` (A06)
- `python/sglang/srt/model_loader/h2d_stager.py` (A03)
- `python/sglang/srt/model_loader/utils.py` (A03)
- `python/sglang/srt/model_loader/weight_utils.py` (A03)
- `python/sglang/srt/models/qwen3_5.py` (A05)
- `python/sglang/srt/models/qwen3_5_mtp.py` (A05)
- `python/sglang/srt/models/qwen3_next.py` (A05)
- `python/sglang/srt/models/qwen4_exp_mtp.py` (A05)
- `python/sglang/srt/models/registry.py` (A06)
- `python/sglang/srt/server_args.py` (A06)
- `python/sglang/srt/speculative/base_spec_worker.py` (A09)
- `python/sglang/srt/speculative/dspark_components/dspark_config.py` (A09)
- `python/sglang/srt/speculative/eagle_draft_cuda_graph_runner.py` (A09)
- `python/sglang/srt/speculative/eagle_draft_extend_cuda_graph_runner.py` (A09)
- `python/sglang/srt/speculative/eagle_info.py` (A09)
- `python/sglang/srt/speculative/eagle_utils.py` (A09)
- `python/sglang/srt/speculative/eagle_worker_common.py` (A09)
- `python/sglang/srt/speculative/rs_dump.py` (A09)
- `python/sglang/srt/speculative/spec_info.py` (A09)
- `python/sglang/srt/speculative/spec_utils.py` (A09)
- `scripts/pennyroyal/derive_namespace.py` (A06)
- `scripts/pennyroyal/test_derive_namespace.py` (A06)
- `serve-fast.sh` (A10)
- `serve-local.sh` (A10)
- `server.py` (A10)
- `tokenmaps/public_32768.pt` (A09)
- `tokenmaps/public_32768.sources.json` (A09)
- `tokenmaps/public_49152.pt` (A09)
- `tokenmaps/public_49152.sources.json` (A09)
- `tools/build_hot_set.py` (A06)
- `tools/build_venv_next.sh` (A06)
- `tools/thinkingcap_overlay/convert.py` (A06)
- `tools/thinkingcap_overlay/overlay.py` (A06)
- `tr_compat.py` (A10)

## Cross-file dependencies

126 executable rows name prerequisites. High-risk chains:
- `serve-fast.sh → serve-local.sh → server.py → tr_compat.py` plus `adaptive/w16_c8.json`, token maps, and `_front_timing.py` is one launcher/startup unit.
- Loader `loader.py` depends on shard filtering, ModelOpt/CSF code, and quantization tests; C02 must reconcile index selectors.
- `qwen4_exp.py` depends on `python/sglang/kernels/ops/qwen4_ple.py`, PLE table/offload helpers, runtime context, quantization, and A05 tests.
- `environ.py` declarations must be split to each first consumer across A03-A09; do not land orphan flags.
- `model_runner.py` and `eagle_worker_v2.py` must remain coordinated with adaptive state, graph runners, scheduler scopes, QSA share state, and token-map consumers.
- QSA/Cake rows require the A00 equivalents and protected `kv_cache_hook.py` / pool sizing fixes; A12 verifies they were not overwritten.
- FI overlay rows are held until A08 proves equivalence/portability against FlashInfer 0.7.5.post1.

## Binding preservation notes
- `.github/` and all five deletion rows are `KEEP-BASE`.
- `MODIFICATIONS.md`, `THIRD_PARTY_NOTICES.md`, and `third_party_licenses/` are `COPY` for retained code provenance.
- `nvfp4_dense.py` and `expert_tier/kernels.py` are not excluded for formatting; the latter is deferred for route qualification, not diff-check.
- Startup, lossy, and HiCache are mapped to separate families.
- Shared `loader.py`, `qwen4_exp.py`, `environ.py`, `model_runner.py`, and `eagle_worker_v2.py` are `PORT`; their exact BASE→REF hunk headers and added symbols are embedded in TSV.

## Sign-off
NONE. This is a draft and must not be signed as Opus.
