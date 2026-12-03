# SM120 x Qwen3.8 Flash-Next x SGLang - target architecture (coarse + detailed)

Part of [concept.md](concept.md) (requirements R1-R14, rules W1-W7). This file defines HOW data and
work should flow on our hardware. Patches and kernels are implementations of this design (W1).
Status per element: `have` (exists in donor/upstream/own), `merge` (exists elsewhere, take it),
`build` (we write it), `research` (feasibility open). Evidence paths in section 9.

> **Review integration 2026-12-03** (Astra 6.2: `reviews/2026-12-03-astra.md`, Fable 5.2:
> `reviews/2026-12-03-fable.md`). Corrections below override older statements in this file. Section 0
> (byte budget) decides priorities; kernels are commissioned only after T028 confirms a term is large.

## 0. Byte budget decides priority (review finding, to be confirmed by T028)
Decode is bandwidth bound, so priority = bytes read per committed token. Arithmetic estimate (Fable):
| Term per decode step | Size | Note |
|---|---|---|
| Dense weights (attention, linear-attn, shared expert; **MXFP8**) | ~4.9 GB, ~2.7 ms at 1.8 TB/s, independent of batch | largest fixed term -> GEMV efficiency, maybe NVFP4 dense if accuracy holds |
| Unique MoE experts touched | grows with batch and draft rows | MoE led GPU time at C4 (37 %) on t15 |
| MTP draft chain (k steps, 1 layer + lm_head subset) | per step x k | draft vocab size and step count matter |
| lm_head verify (FP8 in T1) | ~0.6 GB | |
| KV + QSA indexer reads | small vs weights at our budgets | Cake was ~1 % of GPU time -> FP4 attention (T027) is low priority |
Measure in ms per **committed** token (accept length divides the cost), plus exposed host gaps.

## Corrections (ground truth)
- Dense attention/linear-attn weights are **MXFP8** (UE8M0 scales per 32), not plain FP8.
- T1 already serves **lm_head in FP8**; SSM state runs **BF16** while the checkpoint declares float32 (accuracy check needed).
- The KV store is **not** fused with RoPE/QK-norm today (D8 = build, not have).
- NVIDIA validated FP4-Local with **FP8 KV**; NVFP4 KV is our extension and needs its own accuracy proof.
- The SM120 SwiGLU 512-row cap only affects **prefill**.
- CSF expansion over disk is ~3.34 GiB (not 7 GiB removable); embedding and lm_head are **untied**; the MTP
  projected table trades VRAM for draft latency - removing it is a trade-off, not a free win.
- With `--max-running-requests 8`, C10/C12 only measure queueing; measurements beyond C8 need a higher cap.
- 48 Mamba slots do not imply B=12: the slot policy admits ~9 at 48 slots; capacity is a slot-sizing/config
  question (KV 972K tokens ~8 GB is smaller than the Mamba arena 10.4 GiB).
- FP4 attention has structural obstacles (V block scales along the wrong axis for PV; FP8 P underflows
  without rescaling) - research only.
- Graph buckets are chosen by hit rate vs memory; PDL only where the consumer has measurable independent work.
- Mixed step: the donor force-disables mixed chunk for EAGLE/NEXTN (`speculative_hook.py`). Gate A must first
  adapt the non-speculative one-token-tail path to spec-v2 and validate hybrid state/token ownership before
  designing simultaneous verify + prefill; see [mixed-chunk.md](mixed-chunk.md).

## Contents
1. Hardware facts
2. Model facts
3. Design principles
4. Coarse data flow (one decode step)
5. Detailed design per operation
6. Execution model (graphs, PDL, overlap, mixed chunk)
7. Memory plan (VRAM, host RAM, link)
8. Gap matrix (have / merge / build / research)
9. Evidence and validation

## 1. Hardware facts (measured on P16 2026-12-03 unless noted)

| Item | Value | Consequence |
|---|---|---|
| GPU | RTX PRO 6000 Blackwell Workstation, SM120 (cc 12.0), 188 SMs, 96 GB GDDR7 (~1.8 TB/s), SM clock up to 3.09 GHz, 550 W | decode is memory-bandwidth bound: bytes moved per step decide speed -> FP4 everywhere |
| Tensor cores | 5th gen, **warp-level block-scaled MMA** (`mma.sync ... kind::mxf4nvf4.block_scale`, FP4 x FP4 with E4M3 scales per 16, FP32 accumulate), FP8 and BF16 MMA; **no tcgen05/TMEM** (that is SM100) | port SM100 kernels only via SM120 MMA paths; CUTLASS SM120 block-scaled examples are the template |
| Memory features | TMA, ~99 KB opt-in shared memory per SM, L2 ~128 MB class | tile sizes differ from SM100; TMA for KV page loads |
| Launch features | CUDA graphs, PDL (`griddepcontrol`), green contexts | graph every hot path; PDL between dependent kernels in a graph |
| **Host link** | **PCIe Gen4 x4 over USB4 eGPU** (~6-7 GB/s practical) | per-step host traffic must stay in KB; bulk host data only at load or for HiCache reloads |
| CPU | i9-13950HX, 32 threads, **x86-64-v3** (AVX2, AVX-VNNI, no AVX-512) | host code (scheduler, tokenizer, CSF/PLE load decode, HiCache I/O) built with `-march=x86-64-v3`; parallel load decode on 16+ threads |
| Host RAM / disk | 78 GB / NVMe | PLE 26.8 GB pinned + HiCache host buffer; NVMe tier for KV |

## 2. Model facts (FP4-Local `config.json`)

| Item | Value |
|---|---|
| Layers | 48 = 36 GDN linear attention + 12 full attention (every 4th), hidden 2560 |
| Full attention | 24 q heads, 2 kv heads, head_dim 256, **QSA** sparse: indexer 4 heads x 128, 1 kv head, compress ratio 4, budget 2048 tokens |
| GDN | 16 key heads x 128, 48 value heads x 128, recurrent state + conv |
| MoE | 512 experts, top-10, expert inter 640, shared expert inter 640 |
| Hyper-connections | hc_count 4 (residual stream 4 x 2560) |
| PLE | n-gram embedding at layer 2, 3-gram, 8 heads per n-gram, ~51 B params, 128 shards; FP4-Local stores it **NVFP4** (26.8 GiB with scales) |
| Vocab / embed | 248,320 x 2560 (embed + lm_head BF16 2.36 GiB) |
| MTP | 1 hybrid layer (full attention + MoE), shares embed/lm_head |
| Checkpoint formats | experts NVFP4 (U8 + CSF-compressed E4M3 scales), attention/linear_attn mostly FP8 E4M3, small parts BF16 |

## 3. Design principles

1. **Bytes are speed.** Every weight, KV and state byte read per decode step costs bandwidth. Keep data in the
   smallest format the math tolerates (NVFP4 weights/KV, FP8 where the checkpoint is FP8).
2. **Dequantize in registers, never in memory.** A format change happens inside the consuming kernel
   (load -> registers -> MMA). No full-tensor scratch copies at runtime, no second copy of weights.
3. **Quantize activations once, in the producer's epilogue.** Norm / hyper-connection / SwiGLU kernels emit
   NVFP4 (or FP8) activations + scales directly for the next GEMM; no standalone quant kernel.
4. **Use the FP4 tensor cores where accuracy allows** (MoE, dense prefill GEMM, attention QK/PV as research);
   BF16 MMA only where the format requires it.
5. **One representation per tensor.** Load-time decode (CSF -> E4M3 swizzled) happens in place, the source is
   freed; no BF16 shadow tables (MTP embed table, lm_head copies).
6. **The host link is precious.** Only token ids, small metadata and PLE rows cross PCIe per step; everything
   else is resident or prefetched asynchronously.
7. **No host round trips in the step.** No `cudaEventSynchronize`/`.item()`/`.cpu()` inside the decode loop;
   the scheduler works one step ahead (overlap) and reads results asynchronously.
8. **Graphs + PDL for every hot path** (decode, draft extend, verify, sampling) per batch size 1..12.
9. **Upstream form.** Each element is a small kernel/patch that could go upstream (R10).

## 4. Coarse data flow (one decode step, batch B, MTP chain k)

```
host: scheduler (step N+1 prepared while GPU runs N) -> token ids, positions, page tables (KB)
  | PCIe (KB)
GPU (one CUDA graph per B, PDL between kernels):
  embed gather (NVFP4/FP8 rows -> BF16 regs)
  layer 2: PLE gather from pinned host via UVA (NVFP4 rows, ~1.5 KB/token)  <- only per-step host read
  for 48 layers:
     HC pre-mix (BF16, fused norm) --epilogue--> NVFP4/FP8 activations + scales
     36x GDN: in-proj (NVFP4/FP8 GEMV) -> conv + recurrent update (state BF16/FP32 resident) -> out-proj
     12x QSA: QKV proj -> RoPE + QK-norm --epilogue--> write K,V as NVFP4 pages (+E4M3 scales)
              indexer (FP8 keys, compress 4) -> top-2048 -> Cake decode reads NVFP4 KV in place
     MoE: router -> fused prologue (route + act quant NVFP4) -> FP4 MMA grouped GEMM + SwiGLU -> finalize
     HC post-mix (BF16)
  lm_head (FP8/NVFP4 GEMV) -> fused sampling (argmax / rejection, multi-CTA)
  MTP draft chain (k steps, graph): 1 layer + reduced draft vocab (self-learning token map) -> verify next step
  | PCIe (KB): accepted tokens, logprobs if asked (async D2H, pinned)
```

## 5. Detailed design per operation

| # | Operation | Target format path | Hardware use | Status | Notes / sources |
|---|---|---|---|---|---|
| D1 | Load: expert scales | CSF -> E4M3 swizzled **in place**, CSF buffer freed; decode on CPU threads (AVX2) or GPU | CPU v3 / GPU | have (decode) / build (in-place, free source) | T020/T024: decoded 7.03 GiB + transient; avoid a retained second copy |
| D2 | Load: experts H2D | mmap -> pinned staging -> final param, no clone | PCIe | have / merge | bulk loader; `SGLANG_MOE_COPY_WEIGHT_VIEWS_BEFORE_H2D` off |
| D3 | Embedding | NVFP4 (or FP8) table, decode-on-gather | GPU | build | today BF16 2.36 GiB embed+lm_head; MTP builds extra 1.18 GiB BF16 table -> remove (one table shared) |
| D4 | PLE gather | pinned host NVFP4 rows via UVA, decode in kernel; prefill rows prefetched | PCIe zero-copy | have | THP backing, exact pin (rc2); keep per-step traffic ~KB |
| D5 | HC mix + norms | BF16 math fused; epilogue emits quantized activations for next GEMM | GPU | have (fused HC) / build (quant epilogue) | HB `hc_fused_triton`, `hc_mix2_triton`; HC FP8 weights optional only |
| D6 | Dense projections decode (M <= 16) | FP8 or NVFP4 weight GEMV, FP32 acc, no weight materialization | GPU bandwidth | have (W8A16, low-row GEMV) | merge split-K/fused-norm variants (P2 targets) |
| D7 | Dense projections prefill (large M) | FP8 MMA or NVFP4 MMA (b12x / CUTLASS SM120) with fused act quant | FP4/FP8 TC | have (b12x prefill, MIN_M 1024) / merge | no FP8 weight copies (P0.2b rejected) |
| D8 | KV write | RoPE + QK-norm + NVFP4 quantize in one kernel, write pages + scales | GPU | have (Lesilva fused store) / verify | one pass, no BF16 K/V buffer |
| D9 | QSA indexer | FP8 compressed keys (ratio 4), top-2048 | GPU | have | merge #54021 grouped scorer, 49b9657 shared key reads |
| D10 | Attention decode | Cake reads NVFP4 KV in place -> BF16 regs -> **HMMA BF16** today | BF16 TC | have | research: QK^T and PV with FP4/FP8 MMA (Q per-head quant, P in FP8) -> **build** if accuracy holds |
| D11 | Attention prefill | **native NVFP4 KV prefill** (FlashInfer `kv_cache_sf`, #43471) instead of BF16/FP8 scratch | FP8/BF16 TC | merge / build | removes full-sequence dequant scratch (VRAM + time) |
| D12 | GDN | projections NVFP4 (79bd3ed), conv fused, state BF16/FP32 resident, chunked prefill kernel | GPU | have / merge | upstream 75d24d4 (no state clones), HB on-disk kernel cache |
| D13 | MoE | route + act quant NVFP4 in prologue, FP4 block-scaled grouped GEMM, fused SwiGLU, finalize with routed scale | FP4 TC | have (SM120 SwiGLU fused, donor fixes) | lift 512-row cap (preallocated workspace), merge #48262 sync, upstream runner #45520 / 2814704, Lesilva c0036019 |
| D14 | Shared expert | FP8 GEMV / NVFP4 | GPU | have | fuse with routed MoE finalize (research) |
| D15 | lm_head | FP8/NVFP4 GEMV for verify; draft uses token-map subset rows | GPU bandwidth | have (mixed lm_head) / build (NVFP4 lm_head) | vLLM #59740 reduced/dynamic vocab idea |
| D16 | Sampling | fused argmax / rejection, multi-CTA verify tree | GPU | have (rc2 de3d9ad, 05ed262) / merge | no host sync |
| D17 | MTP draft | 1-layer chain k<=15 in one graph, draft KV FP8 (research NVFP4), self-learning token map | GPU | have / port | h4-trims 01-05, H4 head option, adaptive steps |
| D18 | HiCache | NVFP4 pages + scale sidecars moved as-is (no requant), file/NVMe tier, `wait_complete` | PCIe + NVMe | build (design ready) | P7 |

## 6. Execution model

| Topic | Design | Status |
|---|---|---|
| CUDA graphs | decode, draft-extend, draft-decode, verify for B = 1..12; prefill graphs up to a token cap that fits memory | have (B 1..8) -> extend to 12 |
| PDL | `griddepcontrol` between consecutive kernels inside graphs (HB PDL ports) | have partially -> audit all hot kernels |
| Host overlap | scheduler prepares step N+1 during step N; results via pinned async D2H; no event sync in the loop (Q20: 4.69 ms/step sync, 15.7 ms host `run_batch`) | build (vLLM MRV2 ideas, upstream 616acaa) |
| **Mixed chunked prefill + decode** | Gate A adapts SGLang's non-speculative one-token mixed-tail `EXTEND` path to EAGLE/NEXTN spec-v2 next to a bounded prefill chunk; the mixed step is eager and speculative decoding resumes on the next pure verify/decode step. Gate B tunes smaller, prefix-aware chunks plus `prefill_decode_interval`. A true simultaneous verify-row + prefill forward is deferred to Gate C because it needs per-row GDN rollback/commit, QSA verify metadata, sampling, and graph coverage. See [mixed-chunk.md](mixed-chunk.md) | **design complete -> Gate A implementation** (ticket T026) |
| Streams | side streams for HC / PLE prefetch / HiCache I/O; join before dependent kernels | have (partly) |
| Autotune / JIT | prebuilt per image; autotune cache replay; never compile with a loaded model | have |

## 7. Memory plan

| Budget item (VRAM) | Now (FP4-Local, T1) | Target |
|---|---|---|
| Experts NVFP4 packed | 59.85 GiB | same |
| Expert scales | 7.03 GiB decoded (+ transient) | same, single copy (D1) |
| Attention / linear-attn weights | 2.52 GiB FP8 + 0.59 GiB BF16 | same |
| Embed + lm_head | 2.36 GiB BF16 | ~0.6-1.2 GiB (NVFP4/FP8, D3/D15) |
| MTP extra embed table | 1.18 GiB | 0 (D3) |
| Mamba/GDN states (48 slots) | ~10.4 GiB | right-size per concurrency (C8-C12) |
| Graph/workspace slack | mem-fraction dependent | measured per B, fixed reserve |
| **KV (NVFP4)** | 971,904 tokens @ 24 slots | **>= 1.2 M @ 48 slots** (G4) |

Host RAM: PLE 26.8 GB pinned + process ~10 GB + HiCache buffer (<= 4 GB) -> <= 40 GB (G5).
Link: per decode step only ids/metadata/PLE rows; HiCache reloads ~7 KB/token NVFP4 KV over ~6 GB/s.

## 8. Gap matrix (what to merge or build)

| Gap | Action | Ticket |
|---|---|---|
| CSF in-place decode, free source | build | T025 |
| BF16 embed/lm_head + MTP table copy | build (NVFP4/FP8 gather + GEMV, single table) | T070 epic |
| Activation quant in producer epilogues | build (HC/norm/SwiGLU epilogues) | T070 epic |
| Native NVFP4 KV prefill | merge #43471 + FlashInfer `kv_cache_sf` | T043 / T070 |
| FP4/FP8 MMA attention decode | research then build | T027 |
| MoE > 512 rows, workspace prealloc | build on SM120 SwiGLU kernel | T046 |
| Mixed chunked prefill + decode for hybrid model | research then build | T026 |
| Host overlap without event sync | merge/build | T051 |
| Graphs to B = 12 | config + memory | T011 / T051 |
| Every SM100-only kernel in the path | check SM120 variant exists, else port via SM120 MMA | T028 |

## 9. Evidence and validation
- Kernel status (t15): `/srv/community-repos/speedy-sm120-engine-refs/kernel-status.md` (Cake decode SASS = `HMMA.16816.F32.BF16`, 0 OMMA).
- Data-path audit: `docs/concept/nvfp4-datapath-donor.md` (T020, review fixes T024).
- Profiles: Q20 (22.26 ms/step, host `run_batch` 15.69 ms, `cudaEventSynchronize` 4.69 ms, MoE persistent 7.90 ms).
- Each element is validated by: microbenchmark (kernel time vs bytes moved = % of 1.8 TB/s), numerics vs
  reference (max abs / rel error, acc band), end-to-end ABBA C1-C12 (concept section 7).
