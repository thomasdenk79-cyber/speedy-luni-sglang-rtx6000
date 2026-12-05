# U2-A03 remaining hunk plan

- Scope is read-only analysis of `git diff 2b71d22d6a0 0bacb363cf5 -- <five paths>` at U2 `u2/wip` HEAD `f018975ef345f91a6800a4fbbd2f713084f521df`.
- BASE: `2b71d22d6a0`; REF: `0bacb363cf5`; preserve all A00 and subsequent U2 content. Do not overwrite a shared file from REF.
- `A03` means port the stated BASE..REF hunk into the current U2 file. `already` means the effective hunk is already present at `f018`; verify and do not reapply. Header numbers below are the BASE..REF **zero-context** coordinates requested.
- Donor modification headers are not functional hunks: do not port them.
- A03 status at `f018`: **REWORK, not ACCEPT**. The loader/quantization scope is not complete at this HEAD; accept only after the A03 rows marked PORT are reconciled and their listed gates pass.

## Ownership and dependency summary

| Path | PORT A03 | DEFER owner | Main symbols | Dependent files |
|---|---|---|---|---|
| `python/sglang/srt/model_loader/utils.py` | No remaining functional loader hunk required by A03 at `f018` | `@@ -224,3 +226 @@`: A06 (`ModelRegistry.has_native_arch`) | `get_model_architecture` | `models/registry.py`, `loader.py` |
| `python/sglang/srt/layers/quantization/utils.py` | No remaining loader hunk; file remains unchanged by A03 | A06 unused env import | none | `environ.py` |
| `python/sglang/srt/layers/quantization/unquant.py` | No required loader work at `f018` | BF16 split-K/logging hunks: A06/runtime | `initialize_bf16_gemm_config`, `_bf16_gemm_dispatch_impl`, `UnquantizedLinearMethod.apply_into`, `_log_bf16_gemm_shape` | `environ.py`, BF16 GEMM/backend consumers |
| `python/sglang/srt/model_loader/weight_utils.py` | Nested-index/shard-filter helper portions and their generic compatibility wrapper | MTP index/prefetch C02; read-ahead/direct-read/startup A06 | `safetensors_files_in_index`, `safetensors_files_holding`, `_find_local_hf_snapshot_dir_unlocked`, `filter_safetensors_files_by_weight_name`, `resolve_safetensors_files`, `filter_duplicate_safetensors_files` | `loader.py`, checkpoint index, `environ.py` |
| `python/sglang/srt/model_loader/loader.py` | Generic nested-shard/shard-filter bridge, CSF decode bridge, and API compatibility required for A03 | MTP selector/prefetch C02/A09/A06; bulk/PLE runtime A05/A07/other startup; checksums A06 | `Source`, `_resolve_source`, `_maybe_filter_shards_by_name`, `load_weights_only`, decoder integration | `weight_utils.py`, `nvfp4_csf.py`, `modelopt_quant.py`, PLE modules |

## Exact hunk ownership

### 1. `python/sglang/srt/model_loader/utils.py`

| BASE..REF hunk | Decision | Reason / dependent symbols |
|---|---|---|
| `@@ -0,0 +1,2 @@` | **DEFER/none: donor header** | No product behavior; omit rather than importing `MODIFICATIONS.md` provenance. |
| `@@ -224,3 +226 @@ def get_model_architecture(...)` | **DEFER A06** | Replaces `ModelRegistry.is_arch_supported` fan-out with `has_native_arch`; this is registry/runtime fast-front selection, not an A03 loader fix. Dependent: `models/registry.py`. Manual one-expression patch only when A06 owns the consumer. |

### 2. `python/sglang/srt/layers/quantization/utils.py`

| BASE..REF hunk | Decision | Reason / dependent symbols |
|---|---|---|
| `@@ -0,0 +1,2 @@` | **DEFER/none: donor header** | No functional content; omit. |
| `@@ -16,0 +19 @@` | **DEFER A06** | Adds `envs` with no use in this file at REF; do not create an unused import. It belongs only if a later runtime consumer requires it. |

### 3. `python/sglang/srt/layers/quantization/unquant.py`

The latest scope explicitly excludes unrelated BF16 diagnostics/startup behavior from A03; therefore these are not a prerequisite to finish loader work.

| BASE..REF hunk | Decision | Reason / dependent symbols |
|---|---|---|
| `@@ -442,0 +443,10 @@` | **DEFER A06** | `_logged_bf16_gemm_shapes` and `_log_bf16_gemm_shape`; diagnostic-only shape logging. Depends on `environ.py`. |
| `@@ -554 +564 @@ def initialize_bf16_gemm_config()` | **DEFER A06** | Runtime BF16 split-K enable gate (`SGLANG_ENABLE_BF16_SPLITK_GEMM`), not loader behavior. |
| `@@ -723,0 +734,2 @@ def _bf16_gemm_dispatch_impl()` | **DEFER A06** | `SGLANG_BF16_GEMM_LOG_SHAPES`; diagnostic call site. |
| `@@ -1213,0 +1226,4 @@ class UnquantizedLinearMethod` | **DEFER A06** | `apply_into` BF16 shape logging; diagnostic call site. |

### 4. `python/sglang/srt/model_loader/weight_utils.py`

| BASE..REF hunk | Decision | Exact symbols / operation |
|---|---|---|
| `@@ -0,0 +1,2 @@` | **DEFER/none: donor header** | Omit. |
| `@@ -6,0 +9 @@` | **DEFER A06** | `atexit` is used by MTP/startup hold/readahead machinery. |
| `@@ -9,0 +13 @@` | **DEFER C02/A06** | `ctypes` supports MTP prefetch and direct-read/readahead. |
| `@@ -12,0 +17 @@` | **DEFER A06** | `inspect` supports safetensors direct-read backend detection. |
| `@@ -15,0 +21,2 @@` | **DEFER A06** | `math`, `mmap` for startup read machinery. |
| `@@ -18,0 +26 @@` | **DEFER A06** | `sys` for direct-read platform checks. |
| `@@ -20,0 +29,4 @@` | **DEFER C02/A06** | `time`, `defaultdict`, `suppress`, `dataclass`; mixed MTP/startup support. |
| `@@ -47,0 +60 @@` | **DEFER A06** | `StorageWeakRef` for direct-read buffer reclamation. |
| `@@ -48,0 +62 @@` | **DEFER A06/other** | `SAFE_WEIGHTS_INDEX_NAME` import: port only when the exact A03 helper needs it. It is not a standalone feature. |
| `@@ -60,0 +75 @@` | **DEFER A06** | `get_world_group`; prefetch/read coordination, not A03. |
| `@@ -691,0 +707,38 @@` | **PORT A03** | Add `safetensors_files_in_index` and the A03-safe shard-holder portion of `safetensors_files_holding`. The latter is used by generic weight-name shard filtering. Depends on `loader.py::Source.weight_name_filter`. |
| `@@ -757,0 +811,6 @@` | **PORT A03** | In `_find_local_hf_snapshot_dir_unlocked`, use `safetensors_files_in_index` when a nested/indexed local checkpoint has no top-level glob match. This is the FP4-Local nested-shard loader fix. |
| `@@ -954 +1013 @@` | **PORT A03 manual split** | Rename/shape the old filtering entry around `filter_safetensors_files_by_weight_name`. Keep the old API compatibility; remove no MTP-specific behavior from this line alone. |
| `@@ -958 +1017 @@` | **PORT A03 manual split** | The `name_filter` parameter is generic shard selection. Preserve base signature compatibility rather than mechanically replacing all callers. |
| `@@ -959,0 +1019,30 @@` | **PORT A03** | Implement `filter_safetensors_files_by_weight_name`: fail-open to all files when no index, preserve unindexed files, and select only indexed shards holding accepted keys. Test with `test_weight_shard_filter.py`. |
| `@@ -963,0 +1053,4 @@` | **DEFER C02** | Missing-index behavior is specifically an MTP index-plan fallback. Do not merge it into the A03 generic selector. |
| `@@ -971,2 +1064,2 @@` | **PORT A03 only API return shape/manual split** | Keep/restore the original list-return behavior through `filter_duplicate_safetensors_files`; the tuple return is for C02 `keys_by_file`. |
| `@@ -978,3 +1071,4 @@` | **PORT A03 manual split** | General indexed-path normalization is loader-only; `resolve_safetensors_files` is the C02 key-plan wrapper. Port only what the generic duplicate/filter wrapper needs. |
| `@@ -1003,3 +1097,258 @@` | **MIXED: MANUAL PATCH** | A03: retain `filter_duplicate_safetensors_files` adapter and any generic indexed-file filtering. C02: `resolve_safetensors_files(keys_by_file=...)`, MTP key plan, and whole `_MtpDraftPrefetchHold`/`start_mtp_draft_prefetch` block. A07/other: no MoE bulk code belongs here. Never copy this hunk wholesale. |
| `@@ -1328,0 +1678,245 @@` | **DEFER A06** | `_WeightReadaheadMincore`, `_WeightReadaheadHandle`, and startup readahead. Not required by A03 loader correctness. |
| `@@ -1346,0 +1941,409 @@` | **DEFER A06, with C02 key-plan pieces** | `SafetensorsReadStats`, direct-read planner/handle, O_DIRECT path, and stats. This is startup optimization; C02 owns only MTP `keys_by_file` semantics. Manual separation if later reused. |
| `@@ -1352,0 +2356,4 @@` | **DEFER A06/C02** | Extra iterator keyword API is for read stats/key plans; no A03 consumer should be added yet. |
| `@@ -1358,0 +2366,11 @@` | **DEFER A06** | Direct-read route in `safetensors_weights_iterator`. |
| `@@ -1365,20 +2383,40 @@` | **DEFER A06/C02** | Readahead + selective-key reads; manual split only at its future owner. |
| `@@ -1583,0 +2622,4 @@` | **DEFER A06/C02** | Buffered reader key-plan API. |
| `@@ -1595,0 +2638,12 @@` | **DEFER A06** | Direct-read route for buffered reader. |
| `@@ -1606 +2660 @@` | **DEFER C02/A06** | Selective-key backend branch; depends on the deferred iterator API. |
| `@@ -1610,2 +2664,6 @@` | **DEFER C02/A06** | `backend=pread` and planned key list. |
| `@@ -1618,21 +2676,27 @@` | **DEFER A06** | Readahead orchestration in buffered loader. |
| `@@ -1640 +2704 @@` | **DEFER A06** | Readahead progress wiring. |
| `@@ -1642,26 +2706,36 @@` | **DEFER A06** | Readahead/read-stat cleanup and progress. |

### 5. `python/sglang/srt/model_loader/loader.py`

Current `f018` already contains the A00 CSF imports and nested-index helper use. Do not duplicate them.

| BASE..REF hunk | Decision | Exact symbols / operation |
|---|---|---|
| `@@ -0,0 +1,2 @@` | **DEFER/none: donor header** | Omit. |
| `@@ -27,0 +30 @@` | **DEFER A06/C02** | `itertools.chain` supports checksums/diagnostics, not shard loading. |
| `@@ -30,0 +34 @@` | **DEFER C02/other** | `Callable` becomes needed with MTP/generic filters; add only with the owning A03 filter field, otherwise defer. |
| `@@ -47,0 +52 @@` | **PORT A03 — already present where needed** | `staged_h2d` integration accompanies the A03-copied `h2d_stager.py`; verify current import/loads call and do not duplicate. |
| `@@ -102,0 +108,2 @@` | **PORT A03 — ALREADY at `f018`** | `decode_csf_weight_scales`, `ModelOptMixedPrecisionConfig`. A00 `3f3def8be31` content is already present. |
| `@@ -118,0 +126,3 @@` | **MIXED: manual split** | A03: `safetensors_files_in_index`/`safetensors_files_holding` only if the A03 shard-filter hunks need them. C02/A06: `SafetensorsReadStats`. |
| `@@ -124,0 +135 @@` | **PORT A03** | `filter_safetensors_files_by_weight_name` for generic checkpoint shard filtering. |
| `@@ -135,0 +147,3 @@` | **DEFER C02/A06** | MTP release/resolution/pread helpers. `release_mtp_draft_prefetch`, `safetensors_supports_pread`. |
| `@@ -137,0 +152 @@` | **DEFER C02** | `start_mtp_draft_prefetch`. |
| `@@ -139,0 +155 @@` | **DEFER A06** | `temp_set_env` already has other existing uses at current HEAD; classify the exact changed import only with the exact conversion consumer. |
| `@@ -140,0 +157 @@` | **DEFER A06/C02** | `empty_device_cache` for MTP/startup memory release. |
| `@@ -159,0 +177,114 @@` | **DEFER A06** | Load checksum helpers: diagnostic only. Exclude from A03. |
| `@@ -313,0 +445,30 @@` | **DEFER C02** | `_maybe_start_mtp_draft_prefetch`; MTP index/prefetch consumer. Depends on model `mtp_draft_prefetch_filter`. |
| `@@ -347,0 +509,2 @@` | **DEFER C02/A06** | `_initialize_model(..., model_class=...)` is only needed by deferred MTP pre-GC/model-class lookup. |
| `@@ -355 +518,2 @@` | **DEFER C02/A06** | Same MTP runtime path; manual patch if A06 later changes architecture discovery. |
| `@@ -503,0 +668,8 @@` | **MIXED: MANUAL PATCH** | PORT A03 `weight_name_filter` only; DEFER C02 `mtp_weight_name_filter`. These are two distinct `Source` fields despite sharing one hunk. |
| `@@ -520,0 +693,6 @@` | **MIXED: MANUAL PATCH** | PORT A03 `checkpoint_weight_name_filter`; DEFER C02 `accepts_mtp_checkpoint_weight`. |
| `@@ -530,0 +709 @@` | **DEFER C02/A06** | `ResolvedSource.keys_by_file`, a selective MTP/startup-read sidecar. |
| `@@ -572,0 +752,17 @@` | **PORT A03 only if needed by landed callers** | `_prepare_weights` compatibility wrapper over `_resolve_source`. Port only enough to preserve current upstream three-value API. |
| `@@ -575,0 +772 @@` | **PORT A03 structural bridge** | Introduce `_resolve_source`; retain upstream behavior and current U2 additions. |
| `@@ -577 +774 @@` | **PORT A03** | Read `source.revision` from the source object. |
| `@@ -583 +780 @@` | **PORT A03 structural bridge** | Read index through `source.safetensors_index_file`. |
| `@@ -610 +807 @@` | **PORT A03 structural bridge** | `source.fall_back_to_pt`. |
| `@@ -613,2 +810,2 @@` | **PORT A03 structural bridge** | `source.allow_patterns_overrides`. |
| `@@ -636,0 +834,12 @@` | **PORT A03 — ALREADY at `f018` effectively** | Nested-index `safetensors_files_in_index` fallback is present; verify behavior, do not duplicate. |
| `@@ -641,0 +851 @@` | **DEFER C02/A06** | `keys_by_file = None` sidecar setup. |
| `@@ -655 +865,23 @@` | **DEFER C02** | MTP `select_mtp_weight` and `resolve_safetensors_files`; shard selector and model remap belong to C02. |
| `@@ -658,0 +891 @@` | **DEFER C02** | Pass MTP `weight_name_filter` to resolver. |
| `@@ -660 +893,3 @@` | **PORT A03 structural bridge** | Use the `source` override in the duplicate-file resolver; keep no C02 key-plan argument. |
| `@@ -688 +923,13 @@` | **MIXED: MANUAL PATCH** | C02: `keys_by_file` subset. A03/general loader: keep the `maybe_add_mtp_safetensors` compatibility only if required by non-C02 existing behavior; do not add MTP index-plan side effects. Return `ResolvedSource` itself is A03 structural. |
| `@@ -696,0 +944,2 @@` | **DEFER A06/C02** | Iterator `read_stats` and `bulk_filtered`; startup only. |
| `@@ -703,6 +952,15 @@` | **MIXED: MANUAL PATCH** | PORT A03: generic `safetensors_files_holding(..., weight_name_filter=...)`. DEFER C02/A06: `read_stats`, resolved key sidecar. First line-by-line split. |
| `@@ -710,11 +967,0 @@` | **PORT/DEFER according to replacement** | This removes the old direct prepare/secondary `maybe_add_mtp...` path. During A03 port the removed logic must be retained in the current compatible path; do not delete it for C02 work not yet landed. Manual patch. |
| `@@ -745 +992,3 @@` | **DEFER A06** | `bulk_filtered` prefetch suppression. |
| `@@ -753,0 +1003,6 @@` | **DEFER A06** | Direct-read threading choice for bulk-filtered startup. |
| `@@ -800,0 +1056,3 @@` | **DEFER A06/C02** | Iterator planner/read-stat arguments. |
| `@@ -813,0 +1072,3 @@` | **DEFER A06/C02** | Same for non-buffered iterator. |
| `@@ -831,0 +1093,7 @@` | **PORT A03** | Apply `source.weight_name_filter` to the yielded weight iterator. It is the consumer-side safety net for the shard filter. |
| `@@ -839,0 +1108,38 @@` | **MIXED: MANUAL PATCH** | PORT A03 `_maybe_filter_shards_by_name`; DEFER C02 `_mtp_weight_name`. They are adjacent in one hunk. |
| `@@ -850,9 +1156,3 @@` | **DEFER C02/A09** | `_filter_mtp_weights` refactor through `_mtp_weight_name`. It changes draft/MTP remap ownership. |
| `@@ -863,0 +1164,3 @@` | **DEFER C02/A06** | `_get_all_weights` read-stat/bulk-source parameters. |
| `@@ -865,0 +1169,8 @@` | **DEFER A07/startup other** | Bulk source branch; depends on unported `moe_bulk_loader.py`. |
| `@@ -867 +1178 @@` | **DEFER A06/C02** | Propagate read stats. |
| `@@ -873 +1184,66 @@` | **DEFER A07/other** | `_prepare_bulk_load` is MoE bulk-loader integration. It is not A03 and must wait for A07 consumer/numeric gate. |
| `@@ -889,23 +1265,12 @@` | **PORT A03 only structural/manual** | Reconcile `resolve_model_weights` into `_resolve_source` plus generic shard filtering; omit C02 MTP planner data. |
| `@@ -913 +1278,2 @@` | **PORT A03 structural** | Return resolved sources after generic filtering. |
| `@@ -990,0 +1357,4 @@` | **DEFER A07/A06** | Bulk-load refusal log in startup overlap. |
| `@@ -1009,2 +1379,2 @@` | **PORT A03 — ALREADY equivalent** | `_resolve_source`-based download behavior; preserve current U2/A00 equivalent. |
| `@@ -1107,0 +1478,39 @@` | **DEFER C02/A06** | MTP index-plan GC/pre-release and model-class lookup. |
| `@@ -1113,0 +1523 @@` | **DEFER C02** | `_maybe_start_mtp_draft_prefetch` call. |
| `@@ -1116,2 +1526,4 @@` | **DEFER C02/A07/A06** | PLE and startup setup mixed with MTP/read stats. Manual future port. |
| `@@ -1118,0 +1531,107 @@` | **MIXED: DEFER A05/A07/startup other; not A03 now** | `bulk_loader`, `ple_early`, early/deferred PLE orchestration. A03 copied the PLE helper modules, but this consumer requires the model API (`A05`) and deferred `moe_bulk_loader` (`A07`). Do not guess or enable without both. |
| `@@ -1119,0 +1639,62 @@` | **DEFER A05/A07** | PLE split and `DeferredPleLoad`; depends on model PLE consumer plus direct read. |
| `@@ -1123,2 +1704,4 @@` | **DEFER A07/A06** | `load_weights_and_postprocess(... bulk_loader=...)` signature; MoE startup consumer. |
| `@@ -1128 +1711 @@` | **DEFER A07/A06** | `load_weights_only(... bulk_loader=...)` signature. |
| `@@ -1147,2 +1730,12 @@` | **PORT A03 — ALREADY at `f018`** | CSF decode before rename and `ModelOptMixedPrecisionConfig.has_csf_scales`. Preserve A00/current version. |
| `@@ -1151 +1744,10 @@` | **PORT A03 — reconcile with A00** | Mixed ModelOpt scale rename (`MXFP8`/`modelopt_mixed`). Already related to A03 quantization packing; port only if current `f018` is not byte/semantically equivalent. |
| `@@ -1158,4 +1760,22 @@` | **MIXED: MANUAL PATCH** | A03: retain exact FP4 conversion env scope and generic `staged_h2d` load wrapper. DEFER A07: `bulk_loader` branch. Do not copy the bulk branch. |
| `@@ -1176,0 +1797,5 @@` | **DEFER A06** | HBN post-load timing. |
| `@@ -1184,0 +1810,2 @@` | **DEFER A06** | Timing reporting fields. |
| `@@ -1186,0 +1814,12 @@` | **DEFER A06** | `_log_load_checksum` diagnostic. |
| `@@ -1300,8 +1939,3 @@` through `@@ -1318,0 +1947,2 @@` | **PORT A03b, one structural refactor** | `QuantizedRLModelLoader` changes from `_prepare_weights(...)` to `_resolve_source(source)` and returns `temp_loader._resolve_source(source)`. The temporary loader receives `draft_model_idx`. Port these three contiguous hunks atomically with the A03b `_prepare_weights`→`_resolve_source` bridge; otherwise the quantized-RL subclass becomes incompatible. |

## Manual-split rules (binding for executor)

1. Do **not** apply any whole `loader.py` or `weight_utils.py` hunk because git reports nearby A03, C02 and A06/A07 lines in one block.
2. For `weight_utils.py`, manually retain generic index/shard selection and the upstream-compatible `filter_duplicate_safetensors_files` list API; exclude MTP `keys_by_file`, MTP prefetch, O_DIRECT, readahead, read stats and bulk filtering.
3. For `loader.py`, manually retain `weight_name_filter`/checkpoint filtering; exclude `mtp_weight_name_filter`, `_mtp_weight_name`, MTP GC/prefetch, read stats, bulk source and PLE runtime orchestration.
4. Keep the A00 CSF implementation at `f018` and only reconcile it with the corresponding REF lines; never copy the whole surrounding load function.
5. Preserve the U2 protected QSA files untouched; none of these five-file patches may modify QSA behavior.

## Required examples outside this patch scope

- **QSA example:** `python/sglang/srt/layers/attention/qsa/metadata.py` hunk `@@ -75,0 +78 @@ class QSAIndexerMetadata` and `@@ -248,0 +252 @@ def build_pending_ring_slots` are **DEFER A04/QSA-KV**. A ring-width/metadata hunk in a shared loader-adjacent file is not made A03 merely because it mentions MTP.
- **QSA example:** `python/sglang/srt/layers/attention/qwen_sparse_attn_backend.py` `QSAMTPSharedSparseIndices` hunks (for example `@@ -266,0 +397,6 @@`) are **DEFER A04**, not A03/C02.
- **MTP example:** loader hunk `@@ -313,0 +445,30 @@` (`_maybe_start_mtp_draft_prefetch`) is **DEFER C02**; loader hunk `@@ -655 +865,23 @@` (`select_mtp_weight`) is also **DEFER C02** until the shard selectors are reconciled.
- **MTP model example:** `loader.py` `@@ -850,9 +1156,3 @@` is C02/A09: C02 owns checkpoint remapping, while A09 owns adaptive/speculative consumers. A03 may only use a generic model-agnostic `weight_name_filter`.

## Test node IDs

Run from the CPU test image with `--collect-only` first. A03 must not require early COPY of A05/A06 test files.

- `test/registered/unit/model_loader/test_weight_shard_filter.py::TestWeightShardFilter::test_keeps_needed_and_unindexed_shards`
- `test/registered/unit/model_loader/test_weight_shard_filter.py::TestWeightShardFilter::test_no_index_keeps_everything`
- `test/registered/unit/model_loader/test_weight_shard_filter.py::TestWeightShardFilter::test_loader_gate_off_by_default`
- `test/registered/unit/model_loader/test_weight_shard_filter.py::TestWeightShardFilter::test_loader_gate_on`
- `test/registered/unit/model_loader/test_default_model_loader.py::TestDefaultModelLoader::test_mistral_honors_index_opt_out`
- `test/registered/unit/model_loader/test_default_model_loader.py::TestDefaultModelLoader::test_boot_paths_preserve_load_order_and_custom_override`
- `test/registered/unit/layers/quantization/test_modelopt_nvfp4_csf.py::TestDecodeCsfScales::test_decodes_the_flashinfer_layout`
- `test/registered/unit/layers/quantization/test_modelopt_nvfp4_csf.py::TestDecodeCsfScales::test_round_trip_is_lossless`
- `test/registered/unit/layers/quantization/test_modelopt_nvfp4_csf.py::TestDecodeCsfScales::test_malformed_streams_raise`
- `test/registered/unit/layers/quantization/test_modelopt_nvfp4_csf.py::TestFastDecodeCsfScales::test_matches_the_torch_decode`
- `test/registered/unit/layers/quantization/test_modelopt_nvfp4_csf.py::TestDecodeCsfWeightScales::test_stream_pairs_become_weight_scales`
- `test/registered/unit/layers/quantization/test_modelopt_nvfp4_csf.py::TestDecodeCsfWeightScales::test_unpaired_stream_raises`
- `test/registered/unit/layers/quantization/test_modelopt_nvfp4_csf.py::TestDecodeCsfWeightScales::test_pair_on_a_layer_not_marked_csf_raises`
- `test/registered/unit/layers/quantization/test_modelopt_nvfp4_csf.py::TestModelOptMixedPrecisionCsf::test_scale_encoding_resolves_per_expert_names`
- `test/registered/unit/layers/quantization/test_modelopt_nvfp4_csf.py::TestModelOptMixedPrecisionCsf::test_unsupported_recipes_raise`
- `test/registered/unit/layers/quantization/test_modelopt_nvfp4_csf.py::TestModelOptMixedPrecisionCsf::test_loader_decodes_before_load_weights`

Deferred ownership means their node IDs are not A03 gates: MTP/C02, PLE consumer/A05, MoE bulk/A07, BF16/runtime diagnostics/A06, QSA/A04, adaptive/A09.

## Remaining owners

- `A03`: generic nested-index lookup, generic shard filtering, current CSF/ModelOpt loader bridge, and staged H2D reconciliation only.
- `A04`: all QSA/NVFP4-KV metadata and attention examples.
- `A05`: PLE model consumer/API such as `ple_early_requests`, `make_deferred_ple_copier`, and PLE tables.
- `A06`: registry fast-front, BF16 split-K/logging, generic startup read-ahead/direct-read/stat/checksum diagnostics.
- `A07`: MoE `moe_bulk_loader.py`, `_prepare_bulk_load`, and bulk-loader call paths.
- `A09`: adaptive/draft MTP consumers beyond C02 checkpoint selection.
- `C02`: MTP shard selector/index plan, MTP prefetch, `_mtp_weight_name`, and target/draft key-set equality.

No commits, pushes, GPU operations, or container operations are part of this plan.
