# U2-A04 preflight (read-only; NOT card execution)

- Executor/model: subagent (Qwen3.8 Flash Next), read-only preflight for A04 (QSA-KV)
- Refs: BASE `2b71d22d6a0`, REF `0bacb363cf5` (`u1/merge-20261205`, in `/srv/community-repos/speedy-sglang`), U2 start `09ce273be2d` (u2/wip HEAD at preflight; A03 not yet landed — fine per task)
- Scope: `docs/u2/tasks.md` A04 card + A02 sign-off (`U2-A02-draft.md` OPUS ACCEPT), all `families-u2.tsv` rows with unit A04 (incl. shared rows `A03[LOADER]+A04[QSA-KV]+…` and `A05[MODEL]+A06[RUNTIME]+A04[QSA-KV]`), B02 (#55385) merged into A04
- Method: REF hunk verification (`git diff --numstat/-U0 2b71d22d6a0..0bacb363cf5 -- <path>`), ALREADY equality against U2 worktree, A00 conflict diffing (`be9012ade57`, `7f16c2d2cdb`), no GPU/container/commits

## 1. Row inventory verified against REF

35 A04 rows in `families-u2.tsv`. All source hunks exist in REF as mapped.

### 1.1 ALREADY (6 rows) — verified byte-equal to REF in U2 worktree
`git diff --quiet 0bacb363cf5 -- <path>` clean for all six:
`qsa/cake_decode.py` (124+), `qsa/nvfp4_kv.py` (344+), `quantization/fp4_kv_cache_quant_method.py` (73+),
`scripts/cake_qsa/build_cake_qsa_sm120.py` (133+), `test/registered/unit/layers/attention/test_qsa_cake_nvfp4_decode.py` (189+), `test_qsa_nvfp4_kv.py` (559+).
A04 action: **verify only, do not re-copy** (Cake route = A00 `7f16c2d2cdb` + these).

### 1.2 COPY (12 rows) — all new files, numstat matches TSV, self-contained imports checked
Source files: `qsa/decode_attn.py` (390+), `qsa/dsa_indexer.py` (369+), `mem_cache/fp8_kv_store.py` (131+), `mem_cache/pb_recovery_fence.py` (33+).
- `decode_attn.py`: imports only torch/triton/`sglang.kernels.triton_pdl` → safe at BASE.
- `dsa_indexer.py`: imports `qsa_fast_topk` (`qsa/kernel.py`) and `_qsa_prefill_row_chunk_size` (`qsa/qsa_indexer.py`) — **both exist at BASE** (BASE `kernel.py:28`, `qsa_indexer.py:50`); no strict intra-card order for the COPY.
- `fp8_kv_store.py`: stdlib/torch/triton only; consumer is `mem_cache/memory_pool.py` (A04 PORT row).
- `pb_recovery_fence.py`: stdlib only; consumers (REF) `disaggregation/{decode,prefill}.py`, `hybrid_linear_attn_backend.py`, `scheduler_components/weight_updater.py`, `mem_cache/{mamba_checkpoint_pool,memory_pool,pool_host/mamba}.py` — most land only with A05/A06, so the module stays dormant until then (dormancy OK, import-clean).

Test files (COPY): `test/registered/kernels/benchmark/attention/bench_qsa_indexer.py` (217+, benchmark, **not pytest-collected**), `kernels/ops/attention/test_qsa_indexer.py` (422+), `kernels/test_qsa_mtp_shared_indexer.py` (265+), `kernels/test_qsa_paged_prefill_cpu.py` (424+), `kernels/test_qsa_relative_prefill_cpu.py` (143+), `unit/layers/attention/test_qsa_nvfp4_fp8_gather_launch.py` (495+), `unit/mem_cache/test_mamba_none_mode_sizing.py` (205+), `test_qsa_compressed_addressing.py` (137+), `test_qsa_pending_ring.py` (277+), `test_qsa_pool_host_unit.py` (129+), `test/srt/layers/test_qsa_graph_metadata_pages.py` (193+).

### 1.3 PORT (13 rows A04-only + shared) — hunk counts verified, hunks_symbols empty in TSV → exact `@@` headers below
| Path | +/− verified | REF hunk anchors (U0) |
|---|---|---|
| `qsa/graph_metadata.py` | 226/4 | header block, `_qsa_graph_row_metadata_kernel` (page-parallel `SGLANG_QSA_META_PAGE_PARALLEL`/`PAGE_BOUND`), `launch_graph_metadata` |
| `qsa/metadata.py` | 17/6 | `QSAIndexerMetadata`, `build_pending_ring_slots` (T044 16-token MTP verify ring), `build_group_ring_slots` |
| `qsa/mqa.py` | 136/8 | `_scoring_dtype`, key-split prefill (`SGLANG_QSA_MQA_KSPLIT`), tilelang path |
| `qsa/qsa_indexer.py` | 43/8 | near `_qsa_prefill_row_chunk_size`, `QSAIndexer` body, `fp8` indexer gate |
| `qsa/sparse_attn.py` | 9/1 | `_L20_CONFIGS`/`_get_best_config` (fp8 tile dequant fix 95da38fb3b7) |
| `mem_cache/allocator/base.py` | 1/0 | single line at `BaseTokenToKVPoolAllocator` (@@63,0+64) |
| `mem_cache/hybrid_cache/hybrid_pool_assembler.py` | 14/0 | `build_kv_host_pool` (refuse QSA NVFP4 device pools, 38af889fb72) |
| `mem_cache/kv_cache_configurator.py` | 125/21 | see §3 conflict list |
| `mem_cache/l2_transfer.py` | 49/24 | `L2Transfer` NamedTuple + `L2TransferEngine` (mamba ordering + QSA index-key persist) |
| `mem_cache/mamba_checkpoint_pool.py` | 7/0 | import + two 2-line hunks |
| `mem_cache/memory_pool.py` | 144/5 | MambaPool/HybridReqToTokenPool/MHATokenToKVPool hunks — see §3 |
| `mem_cache/qsa_kv_pool.py` | 28/1 | `_index_k_bytes`, `QSATokenToKVPool` ring/scratch hunks |
| `environ.py` (shared, A04 subset) | 221/1 total | only the 5 A04-consumed keys, see §2 |

Shared rows where A04 is a co-unit (do **not** port fully in A04): `model_loader/loader.py` (A03+A04+A09+C02 — QSA-relevant symbols only, e.g. MTP draft prefetch filter hooks), `models/qwen4_exp.py` (A05+A06+A04 — QSA indexer-overlap / relative-prefill hooks).

## 2. environ.py — A04 must take exactly these REF additions (all missing at BASE and U2)
- `SGLANG_QWEN_DSA_USE_FP8_INDEXER = EnvBool(False)`
- `SGLANG_OPT_TRITON_DECODE_ATTN = EnvBool(False)`
- `SGLANG_QSA_PAGED_PREFILL = EnvBool(False)`
- `SGLANG_QSA_MQA_KSPLIT = EnvStr("0")`
- `SGLANG_OPT_QSA_DRAFT_META_BATCH = EnvBool(False)`

No environ registration needed for: `SGLANG_QSA_META_PAGE_PARALLEL`, `SGLANG_QSA_META_PAGE_BOUND` (read via local `_env_flag` in `graph_metadata.py`), `SGLANG_QSA_RELATIVE_PREFILL` (raw read in `qsa_indexer.py`) — REF never declares them in `environ.py` (verified `ref=0`), so no hunk exists.

## 3. Conflicts with A00 commits (`be9012ade57`, `7f16c2d2cdb`) — hunk-level reconciliation required
| File | A00 hunk(s) | REF hunk(s) | Assessment |
|---|---|---|---|
| `mem_cache/kv_cache_configurator.py` | @48 (fp4 import), @@555→556,9, @@2996→3006,8 (be9012) | @47/53 same fp4 import, @@555+563,9, @@2996+3028,12, +13 more | **True overlap at @@555 and @@2996**; A00 already provides the fp4 import → skip that REF import hunk (`ALREADY`); do not re-add A00's QSA NVFP4 branches. |
| `mem_cache/memory_pool.py` | single hunk @@3366→3366,5 (`MHATokenToKVPool`, be9012) | REF @@3366+3501,5 = same location | **Direct same-line conflict** at `MHATokenToKVPool` @@3366; reconcile by keeping U2 line, porting only remaining REF hunks (@@48,+51 import; @@236,+239,3; MambaPool @@1043/1171/1343/1392/1570; HybridReqToTokenPool @@1712/1860+68/1913; MHA @@2574+2666,10 / @@3224+3326,34). |
| `environ.py` | A00 adds `SGLANG_QSA_NVFP4_SCRATCH` (be9012), `SGLANG_QSA_NVFP4_DECODE` (7f16), `SGLANG_STARTUP_CSF_FAST_DECODE` (3f3def) | REF adds those two QSA keys too **plus** the 5 in §2 | REF contains A00 keys → port only the 5 missing keys; A00 keys are `ALREADY`. |
| protected files | be9012 touched `arg_groups/kv_cache_hook.py` (+50) and `model_executor/pool_configurator.py` (+12) | REF never changed them vs BASE (A01 report §; re-verified: diff clean) | **No REF hunk can clobber them in A04**; A04 must still not delete A00's QSA-exemption/sizing logic when porting `kv_cache_configurator.py` (the over-count OOM fix lives in `pool_configurator.py`, which A04 does not touch). |
| `qwen_sparse_attn_backend.py` | A00 rewrote it (be9012 +270, 7f16 +100); REF delta 913/79 | **A06 [RUNTIME] row, not A04** | A04 ports only modules the backend imports; A00's Cake route hook stays. U2↔REF divergence is largest here (642+/102−) — A06 owns the reconciliation; A04 must not “fix” the backend. |

## 4. B02 (#55385) — confirmed real gap, source and landing plan
- `git log 2b71d22d6a0..0bacb363cf5 --grep=55385` → empty; `--is-ancestor 23274b37674` → **NOT-ANCESTOR**. REF lacks B02; `triton_backend.py` and `swa_memory_pool.py` are identical BASE↔REF, hence **no `families-u2.tsv` row exists for them** (map gap, note for A13/A02 addendum).
- Source: `23274b37674` (`upstream-fix: avoid NVFP4 KV pool dequantization (SGLang #55385)`, tag `freeze-20261205/feat-v3-upstream-fixes` = `3982efcf070` present, ancestor YES — verified reachable).
- B02 postconditions absent at BASE: `HybridLinearKVPool.get_v_head_dim` (BASE memory_pool.py:4917) and `MiniMaxSparseKVPool.get_v_head_dim` (BASE :6923) still do `get_value_buffer(start_layer).shape[-1]` (packed-width read on NVFP4 pools); `MLATokenToKVPool` has **no** `get_v_head_dim` (verified count 0). `triton_backend.py` sizing already uses `hasattr(view, "get_v_head_dim")` at BASE — the pools must grow the delegating methods.
- The A04 card's "new `test/registered/unit/mem_cache/test_kv_pool_v_head_dim.py`" **already exists in `23274b37674` (141 lines)** — port it, do not write from scratch. (Card wording says "new"; relative to BASE it is new.)
- Hunk adaptation: B02's parent tree differs (contexts at 4191/5343 vs BASE 4917/6923) → apply at hunk level, not `git apply`.
- Suggested commit order inside A04: (1) COPY new modules+tests, (2) PORT qsa/* + qsa_kv_pool + metadata/graph_metadata, (3) PORT mem_cache rows, (4) environ keys, (5) B02 commit (`triton_backend.py`, `memory_pool.py`, `swa_memory_pool.py`, `test_kv_pool_v_head_dim.py`) — one commit per feature per rule 5; producer+consumer pairs together (e.g. `qsa_kv_pool.py` + pending-ring test).

## 5. Concrete CPU test node IDs (rule 7 container, image `13a05020f335`; list first with `--collect-only`)
Runnable on CPU (expect PASS):
- `test/registered/unit/layers/attention/test_qsa_nvfp4_kv.py` (A00, present) and `test_qsa_cake_nvfp4_decode.py` (A00, present)
- `test/registered/kernels/ops/attention/test_qsa_indexer.py::test_fused_prep_matches_eager` `::test_fused_compress_matches_eager` `::test_expand_block_indices_int_inputs` `::test_decode_selection_equivalent`
- `test/registered/kernels/test_qsa_mtp_shared_indexer.py` — 7 tests: `test_prefill_extend_capture_anchors_last_row_per_request`, `test_draft_extend_v2_capture_anchors_last_accepted_row`, `test_graph_capture_routes_bucket_pad_slot0_to_trash`, `test_capture_routes_zero_extend_to_trash_row`, `test_uncaptured_rows_stay_warmup_safe`, `test_reuse_and_capture_gating_by_mode_state_and_rewrite`, `test_index_share_flag_reads_override_and_checkpoint_locations`
- `test/registered/kernels/test_qsa_paged_prefill_cpu.py::TestPagedChunkPrefillKernel` (7 tests) and `::TestPagedChunkPrefillBackend::test_env_switch_defaults_off`
- `test/registered/kernels/test_qsa_relative_prefill_cpu.py::TestRelativePrefillCPU` — 4 tests
- `test/registered/unit/layers/attention/test_qsa_nvfp4_fp8_gather_launch.py` — 12 tests across `TestScratchModeAndGate`/`TestTrtllmLaunchFolding`/`TestSplitKLaunchOnScratch` (CPU-side launch-arg assertions)
- `test/registered/unit/mem_cache/test_mamba_none_mode_sizing.py` — 10 tests
- `test/registered/unit/mem_cache/test_qsa_compressed_addressing.py::TestQsaCompressedWritePlan` — 5 tests
- `test/registered/unit/mem_cache/test_qsa_pending_ring.py::TestQsaPendingRing` — 8 tests
- `test/srt/layers/test_qsa_graph_metadata_pages.py::TestRowMetadataGrid` — 5 tests
- B02: `test/registered/unit/mem_cache/test_kv_pool_v_head_dim.py` (from `23274b37674`)

GPU-pending (CUDA-gated in source):
- `test/registered/unit/mem_cache/test_qsa_pool_host_unit.py::TestQSACompressedPoolHost::test_page_first_round_trip_includes_target_and_mtp` and `::test_storage_page_round_trip_and_geometry` (`if not torch.cuda.is_available()` guard)
- `test/srt/layers/test_qsa_graph_metadata_pages.py::TestRowMetadataParity::test_bit_exact_against_serial` and `::test_matches_torch_reference` (`skipUnless(torch.cuda.is_available())`)
- `test/registered/kernels/test_qsa_paged_prefill_cpu.py::TestPagedChunkPrefillBackend::test_forward_extend_fp8_d64` / `::test_forward_extend_bf16_d64` (`_CudaFlagged` tensor path — run on CPU only if they pass without device; verify at collect time)

Not pytest-collected (COPY only, benchmark naming): `test/registered/kernels/benchmark/attention/bench_qsa_indexer.py`.

## 6. Open questions / flags for the orchestrator
1. **Map gap:** B02 paths (`triton_backend.py`, `swa_memory_pool.py`) have no `families-u2.tsv` row; A04 executes them from `23274b37674` per the card. Recommend an A02 addendum row (source `23274b37674`, family `QSA-KV`, unit A04) so A13 family-gate sees the landing.
2. **Backend ownership boundary:** A04 must leave `qwen_sparse_attn_backend.py` untouched (A06 row, 913/79, divergent from A00's version). A04's modules are import-safe without it (§1.2) — functionality stays dormant until A06; acceptable per A06 sign-off? (Card text lists "Cake route" — satisfied by A00 7f16 hooks + ALREADY rows.)
3. `environ.py` is a 7-unit shared row; A04 ports only its 5 keys (§2) to keep `git diff --cached --name-only` honest.
4. A03 (LOADER) not landed at preflight time (u2/wip HEAD `09ce273be2d`); A04 starts only after A03 ACCEPT per DAG.

Verification commands (all read-only) reproduce every claim above in `/srv/community-repos/speedy-sglang` (REF) and `/srv/community-repos/speedy-wt/U2` (worktree).
