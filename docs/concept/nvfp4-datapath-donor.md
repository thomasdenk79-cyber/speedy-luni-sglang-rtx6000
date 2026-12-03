# NVFP4 data path of the donor (T1) - every conversion

Ticket T020 (P2, serves R6/R7/W1). Static audit, no GPU used (L0).

- **Tree audited:** `/srv/community-repos/speedy-wt/A05` = branch `feat/A0.5-fp4local`
  @ `611b671feb3` (donor `7fc255d` + our commits + FP4-Local port). Paths below are relative to
  `python/sglang/srt/`.
- **Checkpoint:** `nvidia/Qwen3.8-Flash-Next-FP4-Local`, 95.1 GiB on disk. Sizes in the table are
  computed from the safetensors headers (GiB = 2^30), not guessed.
- **Times:** no profile exists per conversion. The only profile is Q20 (22.26 ms/step total, top
  kernel `nvfp4_swiglu_moe::persistent_main` 7.90 ms; `docs/plan-2026-12-p16-rebuild.md:28`).
  Column "cost" gives GiB for load-time items and "not profiled" for runtime items; P6 tickets must
  profile before removal.
- **Search keys:** `rg -n "csf|swizzle_blockscale|fc_embed_table|nvfp4_gather_dequant" <tree>`.

## Checkpoint composition (what is actually converted)

| Tensor group | dtype on disk | GiB |
|---|---|---|
| Routed experts gate/up/down (48 layers x 512) | NVFP4 packed U8 | 56.25 (3 x 18.75) |
| Expert block scales, CSF `fixed` + `exceptions` | U8 + U32 | 3.61 + 0.08 |
| PLE tables (128 shards) codes + E4M3 scales | NVFP4 U8 + FP8 | 23.84 + 2.98 |
| `embed_tokens`, `lm_head` | BF16 | 1.18 + 1.18 |
| GDN `in_proj_qkv/z`, `out_proj` (36 layers) | FP8 E4M3 | 0.88 + 0.53 + 0.53 |
| Full attention q/o/k/v (12 layers) | FP8 | ~0.55 |
| Hyper-connection mixes (4 groups x 48) | BF16 | 1.16 |
| `mlp.gate` (router) | BF16 | 0.12 |
| MTP experts NVFP4 + scales | U8 + FP8 | 1.17 + 0.15 |
| Visual tower | FP8/U8 | ~0.4 (skipped with `--language-model-only`) |

## Load path

| # | Conversion | file:line | From -> to | When | Size | HW-required | Removal idea / source |
|---|---|---|---|---|---|---|---|
| L1 | Safetensors -> host -> device copy of every expert tensor into stacked MoE params | `layers/moe/fused_moe_triton/layer.py:106,627,718,803`; `model_loader/loader.py:1543` | NVFP4 U8 -> same (copy, incl. `_copy_weight_view_before_h2d`) | load | 56.25 GiB moved once, no format change | no (copy only) | mmap + direct H2D into final param; faster first start (G7). Upstream loader, W2 |
| L2 | CSF scale decode | `layers/quantization/nvfp4_csf.py:59-111` (torch + numpy variant), driver `:169`, hook `model_loader/loader.py:1543-1550`, flag `SGLANG_STARTUP_CSF_FAST_DECODE` (`environ.py:400`) | CSF fixed+exceptions (3.69 GiB) -> plain E4M3 block scales on CPU | load, 73,728 small stream pairs | 3.69 GiB in -> **7.03 GiB** out (1/8 of weights) | no: format is a storage codec | Kernels read compressed or packed scales (b12x `make_nvfp4_csf_batch`, FlashInfer b12x `nvfp4_csf*.py`); upstream #46153 (W3 patch-watch). Concept R6 target |
| L3 | MoE scale swizzle (128x4 tiles) into `w13_/w2_blockscale_swizzled`, then alias | `layers/quantization/modelopt_quant.py:2607,2627` (placeholders), `:2927,2968` (swizzle + `alias_or_bind_derived_param`) | linear E4M3 scales -> swizzled E4M3 | load | 7.03 GiB rewritten; transient 2nd copy per layer, plus 16-col padding (`:2936-2966`) | yes (CUTLASS/b12x kernel layout) | Decode CSF straight into swizzled layout (fuse L2+L3, one pass, no intermediate 7 GiB). Own work, R6 |
| L4 | Expert w13 half interleave | `modelopt_quant.py:2915-2925` (`interleave_w13_halves`, CuteDSL v2 only) | [gate,up] -> interleaved, weights and scales | load, only when backend is CuteDSL | up to 37.5 GiB rewritten (w13 = 2/3 of experts) if used | yes for that kernel | Not on the flashinfer_cutlass path. Keep gated; make checkpoint-time layout if CuteDSL is adopted |
| L5 | CuteDSL MMA scale layout | `modelopt_quant.py:3190-3215` (`convert_sf_to_mma_layout`) | swizzled -> MMA layout | load, CuteDSL v2 only | extra 7.03 GiB if used | yes for that kernel | As L4; skip when path unused |
| L6 | TRT-LLM FP4 MoE shuffle | `modelopt_quant.py:2884-2897` (`align_fp4_moe_weights_for_flashinfer_trtllm`) | row reorder + `shuffle_matrix_sf_a` | load, only trtllm backend (SM100) | not used on SM120 | yes (SM100) | n/a on RTX PRO 6000 |
| L7 | Per-expert scale algebra (`g1_alphas` = input x weight_scale_2; max scales) | `modelopt_quant.py:2424-2446`, `:1337-1367` | fp32 scalars | load | KB | no | Fold into checkpoint (QAD already per-tensor) |
| L8 | NVFP4 dense linear: pad + interleave scales, `shuffle_matrix_a/sf_a` | `modelopt_quant.py:2121-2160`, `:2077-2113`, snapshot clone `:2145` | NVFP4 -> padded + interleaved, `raw_scale_snapshot` clone | load | tiny in FP4-Local (dense is FP8); visual only | yes (CUTLASS tile) | Visual tower skipped; none to remove |
| L9 | SwiGLU interleave side-copy (`weight_swiglu_interleaved`) | `modelopt_quant.py:2162-2200` | NVFP4 -> interleaved NVFP4 + scales, frees `layer.weight` | load, only with `_interleave_for_swiglu_fusion` (dense NVFP4 + fused SwiGLU) | = weight size of the layer, original freed | yes (fused kernel) | Make interleave a checkpoint property (QAD pack) |
| L10 | Hyper-connection BF16 -> FP8 W8A16 | `qwen4_exp_dense_fp8.py:9-14` (category `hyper_connection` in default set); `layers/quantization/fp8.py:889-962`; `modelopt_quant.py:675-740` | BF16 -> FP8 E4M3 + per-channel fp32 scale (lossy, online) | load | 1.16 GiB -> 0.58 GiB (VRAM saved, not a copy) | no (choice for speed, W8A16 GEMV) | Ship FP8 or NVFP4 in the checkpoint; or native NVFP4 dense (b12x/CUTLASS 79d) where faster |
| L11 | Other dense BF16 -> FP8 categories (`shared_expert`, `attn`, `linear_attn`) | same as L10 | already FP8 in FP4-Local, so scale conversion only (`convert_to_channelwise`, `fp8.py:940-962`) | load | ~0 (scales) | no | none |
| L12 | Optional dense FP8/BF16 -> NVFP4 pack | `layers/quantization/nvfp4_dense.py:323-367` (`maybe_pack_dense_nvfp4`), flags `SGLANG_LINEAR_ATTN_NVFP4`, `SGLANG_ATTN_NVFP4` | BF16 -> NVFP4 (`quantize_nvfp4`, `w4a16_nvfp4_gemv.py:449`) | load, off by default | GDN+attn dense ~2 GiB -> ~0.5 GiB | no (W4A16 GEMV choice) | Quantize offline (QAD) instead of at load |
| L13 | GDN qkvz FP8 -> BF16 -> NVFP4 side copy | `layers/quantization/gdn_qkvz_nvfp4.py:33-58`, call `model_executor/model_runner.py:915`, flag `SGLANG_GDN_QKVZ_NVFP4` | FP8 -> dequant BF16 -> NVFP4 (double-lossy), extra copy, FP8 weight kept | load, off by default | +0.79 GiB (36 x 16384 x (1280+160) B) | no | Quantize from BF16 source once (offline); drop FP8 copy |
| L14 | PLE tables: host pinned allocation + copy | `models/qwen4_exp.py:1411-1446` (`torch.empty(pin_memory=True)`), `:3241-3371` shard loads, `models/qwen4_exp_ple_table.py:255-535` (hugepage/madvise) | NVFP4 code + E4M3 scale shards -> pinned host table (no decode) | load | **26.82 GiB pinned** (23.84 + 2.98) | no (host offload is a capacity decision) | Keep (concept: pinned packed). THP backing; upstream 0977d22 file-backed offload |
| L15 | PLE global scale to device | `models/qwen4_exp.py:2955-2968`, `:1514-1522` | fp32 scalar H2D once | load | 4 B | no | none |
| L16 | Draft lm_head NVFP4 pack from BF16 rows (hot token map) | `speculative/eagle_worker_v2.py:725-757` (`SGLANG_MTP_LMHEAD_NVFP4`), `nvfp4_dense.py:123-182` | BF16 checkpoint rows -> NVFP4 (+disk cache) | load, off by default | 49,152 x 2560 -> ~0.07 GiB | no | Cached pack is fine; fold into token-map artefact |
| L17 | Target lm_head NVFP4 pack from BF16 | `speculative/eagle_worker_v2.py:792-809` | BF16 -> NVFP4 | load, optional | 1.18 -> 0.33 GiB | no | as L12 |
| L18 | MTP `fc_embed_table` precompute (+ disk cache) | `models/qwen4_exp_mtp.py:410-527,557`; gate `_embed_table_enabled` `:42`; flag `SGLANG_MTP_EMBED_TABLE` | embed BF16 x `fc_embedding` (BF16 GEMM) -> BF16 table [248320, 2560] | load (first start) / cache read | **1.18 GiB VRAM**, duplicates the embed table | no | One representation: gather NVFP4/FP8 embedding then fc (concept R6: "no duplicate BF16 embed copies"); or compute in-kernel |
| L19 | Duplicate target `embed_tokens` / `lm_head` BF16 in VRAM | checkpoint: `embed_tokens.weight`, `lm_head.weight` BF16; MTP placeholders `models/qwen4_exp_mtp.py:99-145,217-234` | BF16 (shared, not copied; draft uses placeholders) | load | 2.36 GiB BF16 (stays) | no | Embedding as NVFP4 (`ModelOptNvFp4EmbeddingMethod`, `modelopt_quant.py:741-834`, gather-only) -> 1.18 -> 0.33 GiB; lm_head via NVFP4 dense |
| L20 | NVFP4 embedding dequant on gather | `modelopt_quant.py:815-832` | NVFP4 -> fp32 -> BF16 (Python ops) | step (if embedding is NVFP4) | per token row | no | Fuse into a Triton gather like the PLE kernel (`qwen4_exp.py:1214`) |
| L21 | MoE FP8 requant (`per_tensor_dequantize`/`scaled_fp8_quant`) | `modelopt_quant.py:1294-1330` | FP8 experts max-scale re-quant | load, FP8-MoE checkpoints only | not used by FP4-Local | no | n/a |

## Runtime path (per step)

| # | Conversion | file:line | From -> to | When | Size / cost | HW-required | Removal idea / source |
|---|---|---|---|---|---|---|---|
| R1 | KV store: quantize new K/V | `mem_cache/memory_pool.py:2702` -> `layers/quantization/fp4_kv_cache_quant_method.py:484-513`, `kvfp4_tensor.py:160-232` | BF16 K/V -> NVFP4 + E4M3 block scale (`.contiguous()` copies, torch ops) | every step, all 12 full-attn layers | not profiled | yes (pool format is the point) | Fused quantize+scatter Triton kernel; keep NVFP4 (HiCache moves scales, no requant) |
| R2 | QSA top-k decode gather: NVFP4 -> BF16 (default) or FP8 scratch | `layers/attention/qwen_sparse_attn_backend.py:1695-1733`, `qsa/nvfp4_kv.py:195-274`; flags `SGLANG_QSA_NVFP4_SCRATCH` (`environ.py:349`, default `bf16`), `_nvfp4_scratch_dtype_from_mode :71` | NVFP4 -> BF16 scratch [topk,heads,256] (or -> FP8 with global-scale `descale`, `nvfp4_fp8_descale :295`) | decode, if cake off | not profiled; scratch bytes = topk x heads x 256 x 2 B per row | no (attention kernel reads FP8/BF16) | **Cake decode** reads NVFP4 pool in place (R3), FP8 scratch as interim; upstream #54021 grouped scorer |
| R3 | Cake NVFP4 decode | `qwen_sparse_attn_backend.py:492,2121-2187`, `qsa/cake_decode.py:40-124` | none (reads packed E2M1 + token-linear E4M3 in place); builds int32 selection `[rows, topk+1]` | decode, `SGLANG_QSA_NVFP4_DECODE=cake` | selection only; Cake package standalone (`cake_qsa_nvfp4`) | yes (kernel) | Already the target. Keep; make default once proven |
| R4 | QSA prefill/prefix gather NVFP4 -> packed BF16/FP8 K/V | `qwen_sparse_attn_backend.py:1690-1735,1877-1900`, `qsa/nvfp4_kv.py:137-274`, `_get_fa2_scratch :1800` | NVFP4 rows -> packed full-context K/V scratch | prefill chunks | scratch = ctx x heads x 256 x 2 B x 2 (K,V) per layer, reused; not profiled | no (FA2 prefill reads plain rows) | Native NVFP4 prefill kernel (concept: "native NVFP4 prefill"); Lesilva c0036019; FlashInfer |
| R5 | `dequantize_prev_kv` NVFP4 -> BF16 -> FP8 | `fp4_kv_cache_quant_method.py:515-534` | NVFP4 -> BF16 -> FP8 E4M3 | non-QSA generic attention path; QSA overrides to raise `NotImplementedError` (`:595`) | n/a in QSA | no | Dead in QSA; keep guard |
| R6 | FP8 split-K decode scales | `qwen_sparse_attn_backend.py:1955-1960`, `qsa/nvfp4_kv.py:281-310` | global scale divided by E2M1_MAX so e2m1 x block x g fits E4M3 | decode, FP8 scratch only | scalar | no | disappears with R2 -> R3 |
| R7 | GDN linear attention | `layers/attention/linear/gdn_backend.py:866-916` (stash copies), `layers/attention/hybrid_linear_attn_backend.py:135,163` (index clones) | state/aux tensors BF16/FP32 copies; DSL kernels from on-disk cache (`7fc255d`) | step | KB-MB clones, state itself not NVFP4 | no | upstream 75d24d4 (no state clone); HB DSL cache for startup |
| R8 | MoE activations quant | MoE runner `layers/moe/moe_runner/flashinfer_cutlass.py`; fused SwiGLU `nvfp4_swiglu_moe::persistent_main` | BF16 hidden -> NVFP4 (fused in kernel) per layer, 48 layers | every step | included in Q20 top kernel 7.90 ms/step (22.26 ms total) | yes (FP4 MMA input) | Fused SwiGLU (#48262), >512-row workspace; no BF16/FP8 fallback |
| R9 | Dense W8A16 GEMV (FP8 weight x BF16 act) | `layers/quantization/w8a16_gemv.py:684`, `fp8.py:1024-1100` | FP8 weight -> BF16 in registers (on the fly) | every step, GDN/attn/shared-expert/HC | not profiled per kernel | no (FP8 weights by checkpoint; native FP8/NVFP4 MMA possible) | Native NVFP4 dense (b12x/CUTLASS SM120) where faster |
| R10 | Optional NVFP4 W4A16 GEMV | `w4a16_nvfp4_gemv.py:126-222` (`_unpack_dequant`), `nvfp4_dense.py:185-300` (+ chunk loop/dequant fallback `_wide_m :253`, `_FALLBACK_ROW_CHUNK`) | NVFP4 -> BF16 in registers; large-M fallback dequantizes rows (16384 chunk) | step, when L12/L16/L17 on | 1.487x on draft head (52.6 vs 78.3 us, donor measurement) | no | Native FP4 MMA for M>16 |
| R11 | MTP entry projections BF16 GEMV | `models/qwen4_exp_mtp.py:352-401` (`bf16_gemv`, `bf16_gemv_rows`) | BF16 (no NVFP4) | each draft step (15 steps) | not profiled | no | table gather L18 removes the embed half |
| R12 | PLE gather + on-the-fly decode | `models/qwen4_exp.py:1214-1260` (kernel), `:1511-1584` (staging: `ids.cpu()` sync `:1566`, `pin_memory` + H2D `:1577-1584`) | host NVFP4 rows -> pinned staging -> H2D -> decode e2m1 x E4M3 x fp32 -> BF16 | every step / prefill chunk | rows x 1280 B + 160 B scales per layer ids; sync per prefill chunk (~1 s chunk scale, `qwen4_exp_ple_table.py:131`) | no (host offload) | Keep; async H2D, drop the `.cpu()` sync (queue via 616acaa-style host-work cut) |
| R13 | Logits fp32 upcast | `layers/logits_processor.py:814-839,973` | BF16 -> fp32 | every step | vocab 248,320 x rows x 4 B | no | Fuse into sampler; lm_head NVFP4 (L17) |
| R14 | Sampling / token map | `speculative/*` (draft hot map 49,152), `eagle_worker_v2.py` | index remap of draft ids | every draft step | int ops | no | self-learning token map (concept family) |
| R15 | Debug-only clones (RND) | `models/qwen4_exp.py:209,266,279,308-310` | `.cpu().numpy()`, `.clone()` of hidden/logits | only with `SGLANG_RND_*` | none in production | no | keep off |

## Summary (for T022/T023 budget)

| Item | VRAM | Host RAM | Removable? |
|---|---|---|---|
| CSF decoded scales (L2/L3) | 7.03 GiB (+ swizzle padding) | 3.69 GiB transient | yes (compressed/packed read), biggest win (R6/G6) |
| MTP `fc_embed_table` (L18) | 1.18 GiB | - | yes |
| BF16 embed + lm_head (L19) | 2.36 GiB | - | yes, to ~0.66 GiB with NVFP4 |
| HC BF16 -> FP8 (L10) | -0.58 GiB (saves) | - | already beneficial |
| PLE pinned table (L14) | 0 | 26.82 GiB | no, keep |
| Optional GDN NVFP4 side copy (L13) | +0.79 GiB | - | drop FP8 copy |
| Runtime scratch (R2/R4) | ctx- and topk-dependent | - | R2 via Cake, R4 via native NVFP4 prefill |

The 77.1 GB loaded vs 68 GiB on disk gap (G6) is explained mainly by L2/L3 (7.03 GiB expansion),
L18 (1.18 GiB) and CUDA/graph pools; the exact residual needs a GPU measurement (T022).

## Open points / hypotheses
- Per-item runtime times are not measured. Needed before P6: nsys/torch-profiler step trace for R1,
  R2, R4, R12, R13 on the donor (ticket needs the GPU lock).
- Sizes for L4/L5/L6 apply only if that backend is selected; the donor flashinfer_cutlass path
  uses L3 only. Verify the backend in the T1 startup log.
- Whether L10 is lossy beyond tolerance (BF16 -> FP8 HC) should be checked against FP4-Local QAD
  numerics before it is called "already beneficial".
