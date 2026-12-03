# NVFP4 data path of the donor (T1) - every conversion

Ticket T020 (P2, serves R6/R7/W1), corrected by T024. Static audit, no GPU used (L0).

- **Tree audited:** `/srv/community-repos/speedy-wt/A05` = branch `feat/A0.5-fp4local`
  @ `611b671feb3` (donor `7fc255d` + our commits + FP4-Local port). Paths below are relative to
  `python/sglang/srt/`.
- **Checkpoint:** `nvidia/Qwen3.8-Flash-Next-FP4-Local`, 95.1 GiB on disk. Sizes in the table are
  computed from the safetensors headers (GiB = 2^30), not guessed.
- **Times:** no profile exists per conversion. The only profile is Q20 (22.26 ms/step total, top
  kernel `nvfp4_swiglu_moe::persistent_main` 7.90 ms; `docs/plan-2026-12-p16-rebuild.md:28`).
  Column "cost" gives GiB for load-time items and "not profiled" for runtime items; P6 tickets must
  profile before removal.
- **Active-by-default semantics:** `yes` means it is on for the normal FP4-Local/A05 donor path;
  `no` means it requires an environment flag or a different backend/checkpoint. A flag shown in the
  cell is the enabling flag/condition, not an assertion that it is already set.
- **Search keys:** `rg -n "csf|swizzle_blockscale|fc_embed_table|nvfp4_gather_dequant" <tree>`.

## Checkpoint composition (what is actually converted)

| Tensor group | dtype on disk | GiB | active-by-default yes/no (flag that enables it) |
|---|---|---:|---|
| Routed experts gate/up/down (48 layers x 512) | NVFP4 packed U8 | 56.25 (3 x 18.75) | yes (`NVFP4-Local` MoE weights) |
| Expert block scales, CSF `fixed` + `exceptions` | U8 + U32 | 3.61 + 0.08 | yes (packed FP4-Local scales) |
| PLE tables (128 shards) codes + E4M3 scales | NVFP4 U8 + FP8 | 23.84 + 2.98 | yes (FP4-Local PLE) |
| `embed_tokens`, `lm_head` | BF16 | 1.18 + 1.18 | yes (baseline checkpoint representation) |
| GDN `in_proj_qkv/z`, `out_proj` (36 layers) | FP8 E4M3 | 0.88 + 0.53 + 0.53 | yes (checkpoint path); NVFP4 pack variants no |
| Full attention q/o/k/v (12 layers) | FP8 | ~0.55 | yes (checkpoint path) |
| Hyper-connection mixes (4 groups x 48) | BF16 | 1.16 | yes (BF16 baseline); FP8 mix no |
| `mlp.gate` (router) | BF16 | 0.12 | yes |
| MTP experts NVFP4 + scales | U8 + FP8 | 1.17 + 0.15 | yes (MTP enabled) |
| Visual tower | FP8/U8 | ~0.4 (skipped) | no (`--language-model-only`) |

## Load path

| # | Conversion | file:line | From -> to | When | Size / memory category | HW-required | active-by-default yes/no (flag that enables it) | Removal idea / source |
|---|---|---|---|---|---|---|---|---|
| L1 | Safetensors -> final parameter copy for every expert tensor | `model_loader/loader.py:1543-1550,1587-1593`; `layers/moe/fused_moe_triton/layer.py:637-718,720-803` | NVFP4 U8 or scale E4M3 -> same dtype/layout; TP/shard then copy. Loader:1543 is CSF-scale decode, not expert H2D. | load | 56.25 GiB expert weights moved once; no format expansion | no (copy only) | yes (normal MoE expert loading) | Direct H2D into the final parameter and eliminate unnecessary intermediate views. Mmap/direct-read, W2 |
| L1A | Unaligned safetensor view clone for MoE weights/scales | `layers/moe/fused_moe_triton/layer.py:106-126,626-803` | CPU tensor view -> independent contiguous CPU clone | load, only for CPU views that are non-contiguous or have an unaligned/full-storage mismatch | view-dependent transient; only unaligned views qualify | no (copy/safetensor layout only) | no (`SGLANG_MOE_COPY_WEIGHT_VIEWS_BEFORE_H2D=1`) | The flag is opt-in. Avoid clones for exact, contiguous storage; retain only kernel-layout or TP-shard copies needed by the backend. |
| L1B | Bulk expert loader pinned-host slot + device staging/scatter | `model_loader/loader.py:1352-1355,1587-1593`; `model_loader/moe_bulk_loader.py:569-608` | Safetensor bytes -> pinned host slots -> CUDA staging/scatter -> final expert parameter | load, bulk mode | default host staging buffer budget 1024 MB (`environ.py:381-388`), plus per-slot CUDA staging; slot count/bytes are planned at `:520-545` | no for format; yes for direct-read/staging implementation | no (`SGLANG_MOE_BULK_LOAD=1`; CUDA staging separately `SGLANG_MOE_STAGED_H2D=1`) | Keep exact pinned/direct-read staging only where measured startup benefit exceeds slot and host-RAM cost. |
| L2 | CSF scale decode | `layers/quantization/nvfp4_csf.py:59-111,169-203`; loader `model_loader/loader.py:1543-1550` | CSF fixed+exceptions (3.69 GiB) -> plain E4M3 block-scale population | load, 73,728 small stream pairs | 3.69 GiB source -> 7.03 GiB plain scale population; the `fixed`/`exceptions` source and decoded host/GPU population are distinct lifetime categories. A transient per stream, plus persistent plain/scaled parameter storage, must be measured separately. | no: format is a storage codec | yes (normal FP4-Local CSF loader) | Direct decode needs kernel/layout support for compressed/packed scales. It is not a plain delete: kernel reads or a direct CSF->final-layout decoder plus layout support are required. Upstream #46153 (W3 patch-watch). |
| L3 | MoE scale swizzle (128x4 tiles) into the kernel scale parameter | `layers/quantization/modelopt_quant.py:2927-2933,2968-2974`; `layers/utils/common.py:74-106`; `layers/quantization/utils.py:600-627` | linear E4M3 scale population -> padded, 128x4-swizzled E4M3 | load | 7.03 GiB plain scale population, plus swizzle padding and any derived layout; persistent scale storage is backend-dependent. `alias_or_bind_derived_param` in-place binds/writes if broadcast-compatible and dtype matches; otherwise `copy_or_rebind_param` allocates the derived parameter separately. | yes for the selected kernel layout | yes (FlashInfer/CUTLASS swizzled scale path) | Decode CSF directly into swizzled/MMA layout with kernel/layout support; no longer decode a full plain 7.03 GiB population first. Own P6 work. |
| L4 | Expert w13 half interleave | `modelopt_quant.py:2915-2925` (`interleave_w13_halves`, CuteDSL v2 only) | [gate,up] -> interleaved, weights and scales | load, only when backend is CuteDSL v2 | up to 37.5 GiB rewritten (w13 = 2/3 of experts) if used | yes for that kernel | no (CuteDSL v2 only) | Make interleave a checkpoint-time layout if CuteDSL is adopted. |
| L5 | CuteDSL MMA scale layout | `modelopt_quant.py:3190-3215` (`convert_sf_to_mma_layout`) | swizzled -> MMA layout | load, CuteDSL v2 only | extra MMA-layout scale population if used | yes for that kernel | no (CuteDSL v2 only) | Make the layout checkpoint/CUTLASS property; skip for unused backend. |
| L6 | TRT-LLM FP4 MoE shuffle | `modelopt_quant.py:2884-2897` (`align_fp4_moe_weights_for_flashinfer_trtllm`) | row reorder + `shuffle_matrix_sf_a` | load, only trtllm backend (SM100) | not used on SM120 | yes (SM100) | no (not used on RTX PRO 6000) | n/a on SM120. |
| L7 | Per-expert scale algebra (`g1_alphas` = input x weight_scale_2; max scales) | `modelopt_quant.py:2424-2446,1337-1367` | fp32 scalars | load | KB | no | yes (loaded FP4 quant config) | Fold into checkpoint (QAD already per-tensor). |
| L8 | NVFP4 dense linear: pad + interleave scales, `shuffle_matrix_a/sf_a` | `modelopt_quant.py:2121-2160,2077-2113`, snapshot clone `:2145` | NVFP4 -> padded + interleaved | load | tiny in FP4-Local (dense is FP8); visual only | yes (CUTLASS tile) | no (visual tower skipped; dense FP4-Local not default) | Visual tower skipped; none to remove on text-only path. |
| L9 | SwiGLU interleave side-copy (`weight_swiglu_interleaved`) | `modelopt_quant.py:2162-2200` | NVFP4 -> interleaved NVFP4 + scales, frees `layer.weight` | load, only `_interleave_for_swiglu_fusion` | equals weight size of the selected layer | yes (fused kernel) | no (fused-SwiGLU backend only) | Make interleave a checkpoint property (QAD pack). |
| L10 | Hyper-connection BF16 -> FP8 W8A16 | `layers/hyperconnection.py:274-282,394-418,432-442,582-592` | BF16 -> FP8 E4M3 mix weights + per-weight scale | load, optional mix path | 1.16 GiB BF16 group size -> optional FP8 copy; BF16 can be dropped under `_DROP_BF16` | no (choice for the mix kernel) | no (`SGLANG_HC_MIX2=1` + `SGLANG_HC_MIX2_FP8=1`; `_DROP_BF16` is optional) | Optional FP8 speed/accuracy fallback. Fallback dequantizes FP8 to BF16 for prefill/BF16-only calls; not default. |
| L11 | Dense FP8/BF16 post-load transpose and requant | `layers/quantization/fp8.py:912-990` | BF16/FP8 -> per-channel/per-tensor FP8 + scale | load | dense FP8-Local categories scale/transpose only; non-serialized BF16 weights are requantized once | no (choice/backend layout) | yes (dense FP8/FP8-capable categories); per-channel backend details vary | Keep only if the backend needs a particular scale/layout. Offline FP8 or native NVFP4 packing avoids load-time requantization. |
| L12 | Optional dense FP8/BF16 -> NVFP4 pack | `layers/quantization/nvfp4_dense.py:323-365`; `w4a16_nvfp4_gemv.py:449-495` | loaded BF16 fused dense tensor -> NVFP4 wq + E4M3 bs + fp32 global scale | load, selected dense categories only | GDN/attn dense selected categories; rows packed in 4096-row chunks; no full-tensor FP32 working copy | no (W4A16 GEMV choice) | no (`SGLANG_LINEAR_ATTN_NVFP4=1` or `SGLANG_ATTN_NVFP4=1`) | Quantize offline (QAD). Large-M prefill still has a BF16 dequant/GEMM fallback, and is not native NVFP4 prefill. |
| L13 | GDN qkvz FP8 -> BF16 -> NVFP4 side copy | `layers/quantization/gdn_qkvz_nvfp4.py:33-58`; `model_executor/model_runner.py:915-917` | FP8 -> dequant BF16 -> NVFP4, FP8 copy kept | load | +0.79 GiB optional side copy | no (choice) | no (`SGLANG_GDN_QKVZ_NVFP4=1`) | Quantize from BF16 source once offline; drop the FP8 copy. |
| L14 | PLE tables: host pinned allocation + copy | `models/qwen4_exp.py:1411-1446,1467-1470,1586-1592`; `:3241-3340` | NVFP4 code + E4M3 scale shards -> pinned host table | load | 26.82 GiB pinned (23.84 U8 codes + 2.98 E4M3 scales) | no (host offload is a capacity decision) | yes (FP4-Local PLE) | Keep packed; THP backing and file/pinned offload upstream. |
| L14A | PLE shard TP redistribution and row copy | `models/qwen4_exp.py:2989,3184-3234,3236-3340` | source shard rows -> local TP host-table rows, dtype/device conversion only when needed | load, TP and PLE | view-dependent host row copies; threaded only at TP copy with CPU/CPU matching dtype and `ple_copy_threads>=2` | no (copy/layout) | yes for PLE TP/host-table load; copy is TP-shard dependent | Pre-shard/preslice and use direct pinned row writes; keep threaded host copy only when it wins startup. |
| L14B | Qwen stacked/fused parameter mapping and TP redistribution | `models/qwen4_exp.py:2999-3013,3184-3234,3408-3473` | checkpoint projections/experts -> fused `qkv_proj`, `gate_up_proj`, GDN in-projector, or per-expert parameters | load | fused tensor or per-expert view chunks plus dtype/device conversion copies; PLE rows use the separate TP copy above | no (layout/fusion only) | yes (normal Qwen4-Exp loader) | Preserve the checkpoint-to-module mapping, but pre-fuse/pre-shard offline or allocate one final layout to avoid transient view/fused copies. |
| L15 | PLE global scale to device | `models/qwen4_exp.py:1514-1522` | fp32 scalar H2D once; NVFP4 PLE code/scale rows stay host | load/first gather | 4 B + lazy scalar move if not already device | no (kernel input) | yes (NVFP4 PLE) | none. |
| L16 | Draft lm_head NVFP4 pack from BF16 rows (hot token map) | `speculative/eagle_worker_v2.py:718-772`; `nvfp4_dense.py:123-182` | BF16 checkpoint rows -> NVFP4 | load, optional hot-head pack | ~49,152 x 2560 -> ~0.07 GiB | no (W4A16 choice) | no (`SGLANG_MTP_LMHEAD_NVFP4=1`) | Cache packed artefact; fold into token-map artefact. |
| L17 | Target lm_head NVFP4 pack from BF16 | `speculative/eagle_worker_v2.py:778-825`; `nvfp4_dense.py:123-182` | BF16 -> NVFP4 | load, optional | 1.18 -> ~0.33 GiB plus scale/global scale | no (W4A16 choice) | no (`SGLANG_LMHEAD_NVFP4=1`) | Offline QAD pack; large-M prefill uses the dequant/GEMM fallback below. |
| L18 | MTP `fc_embed_table` precompute (+ disk cache) | `models/qwen4_exp_mtp.py:410-527,630-645` | embed BF16 x `fc_embedding` -> BF16 table [248320,2560] | load (first start) / cache read | 1.18 GiB VRAM if built | no (speed tradeoff) | no (`SGLANG_MTP_EMBED_TABLE=1`; also TP/capacity checks) | One representation: NVFP4/FP8 gather then fc projection or fused gather/projection. |
| L19 | Duplicate target `embed_tokens` / `lm_head` BF16 in VRAM | checkpoint: `embed_tokens.weight`, `lm_head.weight`; placeholders `qwen4_exp_mtp.py:98-145,217-234` | BF16 shared; draft placeholders avoid standalone duplicate | load | 2.36 GiB BF16 baseline; 1.18 embed + 1.18 lm_head | no | yes (baseline target modules) | NVFP4 embed/lm_head; target head and large-M fallback must be assessed as one path. |
| L20 | NVFP4 embedding dequant on gather | `layers/quantization/modelopt_quant.py:740-833` | NVFP4 -> BF16 | step, only if embedding is NVFP4 | per gathered row | no (gather representation) | no (NVFP4 embedding recipe only) | Fuse packed-row decode into the PLE/gather kernel. |
| L21 | MoE FP8 requant (`per_tensor_dequantize`/`scaled_fp8_quant`) | `modelopt_quant.py:1294-1330` | FP8 experts max-scale re-quant | load, FP8-MoE checkpoints only | not used by FP4-Local | no | no (FP8-MoE checkpoint backend) | n/a for FP4-Local. |

## Runtime path (per step)

| # | Conversion | file:line | From -> to | When | Size / cost | HW-required | active-by-default yes/no (flag that enables it) | Removal idea / source |
|---|---|---|---|---|---|---|---|---|
| R1 | KV store: quantize new K/V | `mem_cache/memory_pool.py:2702`; `layers/quantization/fp4_kv_cache_quant_method.py:484-513`; `kvfp4_tensor.py:160-232` | BF16 K/V -> NVFP4 + E4M3 block scale | every step, 12 full-attn layers | not profiled; `.contiguous()` K/V staging precedes quantize/store | yes (pool format) | yes (`--kv-cache-dtype nvfp4`) | Fused quantize+scatter Triton kernel; keep NVFP4 (HiCache moves scales, no requant). |
| R2 | QSA top-k decode gather: NVFP4 -> BF16 scratch or FP8 scratch | `layers/attention/qwen_sparse_attn_backend.py:1695-1733`; `qsa/nvfp4_kv.py:195-274,281-313`; `qsa/nvfp4_kv.py:137-192` | NVFP4 -> BF16 scratch [topk,heads,256], or optional FP8 scratch | decode, when Cake is off | scratch = topk x heads x 256 x 2 bytes per BF16 row; FP8 scratch uses 1 byte plus scales; not profiled | no (attention kernel reads plain scratch) | yes (default BF16 scratch); no for FP8 scratch (`SGLANG_QSA_NVFP4_SCRATCH=fp8`) | Cake decode reads the packed pool in place. |
| R3 | Cake NVFP4 decode | `qwen_sparse_attn_backend.py:492,2121-2187`; `qsa/cake_decode.py:40-124` | none (reads E2M1 E4M3 in place) | decode | selection index tensor only; not profiled | yes (kernel) | no (`SGLANG_QSA_NVFP4_DECODE=cake`) | Keep/enable after validation; target native decode. |
| R4 | QSA prefill/prefix gather NVFP4 -> packed BF16/FP8 K/V | `qwen_sparse_attn_backend.py:1690-1735,1877-1900`; `qsa/nvfp4_kv.py:137-274`; `qwen_sparse_attn_backend.py:1800` | NVFP4 pool rows -> full-context BF16/FP8 scratch | prefill | scratch ~context x heads x 256 x 2 bytes x (K,V), reused; not profiled | no (FA2 prefill scratch) | yes for the QSA gather fallback; native NVFP4 prefill is no | Native NVFP4 prefill is significant new kernel/layout work. R4 is not a one-kernel deletion. |
| R5 | `dequantize_prev_kv` NVFP4 -> BF16 -> FP8 | `fp4_kv_cache_quant_method.py:515-534` | NVFP4 -> BF16 -> FP8 | non-QSA generic attention only; QSA overrides with guard | n/a in QSA | no | no (QSA NVFP4 path dead path) | Dead in QSA; keep guard. |
| R6 | FP8 split-K decode scale | `qwen_sparse_attn_backend.py:1955-1960`; `qsa/nvfp4_kv.py:281-313` | divide global scale so block/E2M1 fits E4M3 | decode, FP8 scratch only | scalar | no | no (FP8-scratch mode only) | disappears with R2 -> R3. |
| R7 | GDN linear-attention state gathers/copies | `layers/attention/linear/gdn_backend.py:702-709,735-743,866-916`; `layers/attention/linear/kernels/gdn_flashinfer.py:484-512,514-520` | strided/page-major conv/SSM state -> contiguous CUDA copies; FI gather/cast to FP32 or contiguous state | step/prefill | KB-MB transient, plus `q/k/v` contiguous and output/checkpoint state allocation | no (kernel layout preference) | no for the default contiguous pool; conditionally yes for non-contiguous CUDA state pools / FP32 FlashInfer state | Upstream 75d24d4 and kernel/page-stride support can remove the gather/scatter round-trip. |
| R8 | MoE activations quant and SM120 wrapper routing/workspace | `layers/moe/moe_runner/flashinfer_cutlass.py:307-345,349-370,480-508`; `sglang/kernels/ops/gemm/sm120_nvfp4_moe.py:74-90` | BF16 hidden -> NVFP4/fused FP4 MMA; routing/topk wrapper conversions and scratch | every step for FP4 MoE | wrapper copies `topk_ids.to(int32).contiguous()` and `topk_weights.float().contiguous()`; BF16 workspace `[tokens*topk,hidden]`, plus U8/I32 scratch; not profiled | yes for FP4 MMA activation quant | yes for FP4-Local MoE; no for SM120 wrapper (`SGLANG_DONOR_SM120_SWIGLU=1`) | Fused SwiGLU and >512-row workspace; remove wrapper copies once routing/workspace types are native. |
| R9 | Dense W8A16 GEMV (FP8 weight x BF16 act) | `layers/quantization/w8a16_gemv.py:684-708,152-283`; `layers/quantization/fp8.py:1011-1067,1178-1184` | FP8 weight x BF16 activation -> BF16/FP32 output, FP32 accumulation | every step if enabled for GDN/attn/shared-expert/HC | no BF16 weight materialization: kernel loads FP8 and converts in registers. Scale is `scale.reshape(-1).contiguous().float()` per call if needed (`:702-704`). | no (FP8 W8A16 is an optional route) | no (`SGLANG_FP8_W8A16_GEMV=1`, default off) | Native NVFP4 dense/Fp4 MMA where faster. |
| R10 | Optional NVFP4 W4A16 GEMV | `w4a16_nvfp4_gemv.py:125-218,267-275`; `nvfp4_dense.py:253-292` | NVFP4 weights x BF16 -> BF16, FP32 accumulation | step, only packed dense/head paths | M<=limit GEMV; modest M<=128 can loop GEMV slices; large M prefill dequantizes 16,384 output rows and calls BF16 GEMM | no (optional GEMV) | no (NVFP4 dense/head pack flags) | Native FP4 MMA for M>16. NVFP4 embed/lm_head large-M prefill still falls back to dequant+BF16 GEMM; removal needs native head/prefill work. |
| R11 | MTP entry projections BF16 GEMV | `models/qwen4_exp_mtp.py:352-401` | BF16 GEMV | each draft step | not profiled | no | yes (MTP enabled) | table gather L18 removes the embed half. |
| R12 | PLE gather + BF16 decode | `models/qwen4_exp.py:1213-1265,1296-1301,1502-1544,1547-1559` | pinned-host NVFP4 codes/scales -> BF16; e2m1 x E4M3 x fp32 decoded in Triton | every PLE step/prefill chunk | host codes/scales, BF16 output; no profiled row cost | no (host offload representation) | yes (NVFP4 PLE) | Keep direct host-pointer gather. `_stage_rows()` at `:1561-1584` is gated off for NVFP4; it is only used for file-backed non-NVFP4 tables. There is no NVFP4 staged-copy/H2D/`.cpu()` sync row. The 4-byte global scale may move lazily to device; PLE code/scale rows do not. |
| R13 | Logits fp32 upcast | `layers/logits_processor.py:814-839,973` | BF16 -> fp32 | every step | vocab 248,320 x rows x 4 B | no | yes (standard logits/sampler) | Fuse into sampler; packed lm_head avoids weight copy but large-M fallback remains. |
| R14 | Sampling / token map | `speculative/*`, `eagle_worker_v2.py` | int remap of draft ids | every draft step | int ops | no | yes (MTP/spec decoding enabled) | self-learning token map. |
| R15 | Debug-only clones (RND) | `models/qwen4_exp.py:209,266,279,308-310` | CPU/Numpy clones of hidden/logits | only RND debug | none in production | no | no (`SGLANG_RND_*`) | keep off. |
| R16 | Hyper-connection FP8 fallback dequant | `layers/hyperconnection.py:394-418,432-442,510-592` | FP8 HC mix weights -> BF16 dequant for fallback/prefill | prefill/fallback under mix-FP8 mode | transient BF16 weight tensors; 2 mix weights | no (choice) | no (`SGLANG_HC_MIX2=1` + `SGLANG_HC_MIX2_FP8=1`; drop-BF16 is optional) | Keep native BF16/FP8 kernel support explicit; do not count as default HC conversion. |
| R17 | GDN state gather/copy | `layers/attention/linear/gdn_backend.py:702-709,735-743`; `layers/attention/linear/kernels/gdn_flashinfer.py:484-512` | strided state/cache slots -> contiguous state; FP32 cast for FlashInfer | prefill/target verify where layout requires it | KB-MB state copy; query/K/V contig allocation | no (kernel layout preference) | no for contiguous pools; conditional for non-contiguous or FP32 FI state | Make kernels honor page strides/int64 or retain only one state dtype/arena. |

## Summary (for T022/T023 budget)

| Item | VRAM | Host RAM | active-by-default yes/no (flag that enables it) | Removable? |
|---|---:|---:|---|---|
| CSF decoded scales (L2/L3) | 7.03 GiB plain/swizzled scale population + backend padding | 3.69 GiB CSF source plus decode transient lifetime to separate | yes (FP4-Local + FlashInfer/CUTLASS layout) | yes, but direct decode needs kernel/layout support; T025 must measure persistent and transient separately. |
| MTP `fc_embed_table` (L18) | 1.18 GiB | - | no (`SGLANG_MTP_EMBED_TABLE=1`) | yes |
| BF16 embed + lm_head (L19) | 2.36 GiB | - | yes (baseline checkpoint) | yes, NVFP4 packing may leave a large-M dequant fallback. |
| HC BF16 -> FP8 (L10) | optional saves ~0.58 GiB | - | no (`SGLANG_HC_MIX2=1` + `SGLANG_HC_MIX2_FP8=1`) | already optional/beneficial only when measured. |
| PLE pinned table (L14) | 0 | 26.82 GiB | yes (FP4-Local PLE) | no, keep packed host-offload representation. |
| Optional GDN NVFP4 side copy (L13) | +0.79 GiB | - | no (`SGLANG_GDN_QKVZ_NVFP4=1`) | drop FP8 copy / quantize offline. |
| Runtime scratch (R2/R4) | context/topk dependent | - | yes (R2 BF16-scratch default; R4 gather-fallback default) | R2 via Cake, R4 via native NVFP4 prefill. |
| SM120 optional wrapper (R8) | routing/workspace bytes | - | no (`SGLANG_DONOR_SM120_SWIGLU=1`) | wrapper copies disappear only when native routing/workspace types are fixed. |

## Review fixes and missed items

| Review/added point | Resolution | Evidence |
|---|---|---|
| R12 PLE staging | Corrected. NVFP4 gathers directly from pinned host pointers and emit BF16. `_gathers_on_host` and `_stage_rows` exclude NVFP4 and stage only file-backed non-NVFP4. | `qwen4_exp.py:1502-1544,1547-1584,1213-1265` |
| L1 expert H2D | Loader:1543 does CSF decode; expert H2D/copy is in the layer loaders. Cloning is opt-in. | `loader.py:1543-1550,1587-1593`; `fused_moe_triton/layer.py:106-126,626-803` |
| L3 scale memory | 7.03 GiB is the plain scale population; it may then be swizzled/padded. Alias/bind may reuse source storage in place or allocate a separate derived parameter. | `utils/common.py:74-106`; `modelopt_quant.py:2927-2933,2968-2974`; `quantization/utils.py:600-627` |
| L10 HC FP8 | BF16->FP8 is opt-in and depends on two FP8/Mix2 flags; no default conversion claim. | `hyperconnection.py:274-282,394-418,432-442` |
| R8 SM120 MoE | Wrapper routes int32 IDs/routing floats contiguously and allocates a BF16 `[tokens*topk,hidden]` workspace plus U8/I32 scratch. | `sm120_nvfp4_moe.py:74-90`; `flashinfer_cutlass.py:307-345` |
| R9 W8A16 GEMV | FP8 weight and BF16 activation are consumed by a Triton kernel with FP32 accumulation; no BF16 weight materialization. Scale gets contiguous float per call when needed. | `w8a16_gemv.py:684-708,214-283`; `fp8.py:1011-1067,1178-1184` |
| Unaligned safetensor views | `_copy_weight_view_before_h2d` clones only non-contiguous/non-exact storage and only with the opt-in flag. | `fused_moe_triton/layer.py:106-126,626-803` |
| Bulk loader | Bulk loader uses pinned host slots and, for CUDA, a device staging buffer plus Triton scatter. | `model_loader/moe_bulk_loader.py:569-608`; `model_loader/loader.py:1352-1355,1587-1593` |
| Qwen loader fusion/TP | Loader copies fused/stacked params and PLE TP row shards, including a threaded host copy path. | `models/qwen4_exp.py:2989,3184-3234,3236-3340` |
| HC FP8 fallback | FP8 weights are built once; BF16 originals may be dropped, and BF16 dequant fallback is used by prefill/fallback calls. | `hyperconnection.py:394-442,432-442,582-592` |
| GDN state | Strided/paged state pools can gather to contiguous state and FI can gather/cast state plus make K/V contiguous. | `gdn_backend.py:702-709,735-743`; `gdn_flashinfer.py:484-512` |
| W8A16 scale copy | Per-call scale `.reshape(-1).contiguous().float()` only if dtype/layout differs. | `w8a16_gemv.py:702-704` |
| FP8 dense layout | Load post-process transposes and channel/requantizes FP8 weights and may shuffle. | `fp8.py:912-990` |
| Dense NVFP4 pack | Optional pack reads the loaded BF16 fused tensor, quantizes row chunks, and replaces the weight representation. | `nvfp4_dense.py:323-365`; `w4a16_nvfp4_gemv.py:449-495` |

## Open points / hypotheses

- Per-item runtime times are not measured. Needed before P6: nsys/torch-profiler step trace for R1,
  R2, R4, R12, R13 on the donor (ticket needs the GPU lock).
- Sizes for L4/L5/L6 apply only if that backend is selected; verify the backend in the T1 startup log.
- Whether L10 is lossy beyond tolerance (BF16 -> FP8 HC) should be checked against FP4-Local QAD
  numerics before it is called "already beneficial".
- L2/L3 direct removal is feasible only with kernel/layout support for compressed or packed scales;
  direct CSF decode by itself does not remove the kernel layout work.
- NVFP4 embed/lm-head implementation is not yet native for large-M prefill: `_wide_m` dequantizes
  16,384-row chunks and runs BF16 GEMM. Native NVFP4 large-M head/prefill is separate kernel work.
- Native NVFP4 prefill (R4) is significant new kernel work across sparse KV gather/layout and attention;
  reducing BF16/FP8 scratch by Cake alone does not implement native NVFP4 prefill.
