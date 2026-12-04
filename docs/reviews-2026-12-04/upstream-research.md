# Upstream patch research — 2026-12-04

Scope: changes newer than the existing 2026-12-03 watchlist, plus status changes. Read-only; remotes fetched. Existing architecture/register/watch items were removed. `u1/sm120` already independently contains new native-GDN NVFP4 and SM120 SwiGLU work, so overlapping donor v3 code is not automatically useful.

Effort: **S** isolated/cherry-pick, **M** subsystem/family, **L** kernel or architecture port. Risk reflects NVFP4/MTP graph correctness, not just patch size.

| Rank | Source | Commit / PR | Title / status | Why relevant | Effort | Risk | Recommendation |
|---:|---|---|---|---|---|---|---|
| 1 | FlashInfer | [#10402](https://github.com/flashinfer-ai/flashinfer/pull/10402), open | Functional SM12x support for default `qsa_sparse_paged_attention` | First released-backend-style QSA path for SM120/121; NVFP4/FP8/BF16, including CUDA <13.4 `cp.async` workaround. 46/46 SM120 tests; latency roughly Cake parity. Direct Cake fallback/release unblocker. | S–M | M | **PORT-NOW** (or overlay until merged; test 46-case suite on PRO 6000) |
| 2 | SGLang | [#55420](https://github.com/sgl-project/sglang/pull/55420), open | Build known JIT keys while weights load | Generic prewarm overlaps model load. B300 evidence: launch 549.4→490.9 s median, MainThread JIT 141.1→88.8 s. Extendable to target QSA/GDN/Cake/MoE providers. No runtime math change. | M | M | **PORT-NOW** after provider audit; startup target directly |
| 3 | SGLang | [#55385](https://github.com/sgl-project/sglang/pull/55385), open | Avoid full-pool FP4 dequantization for `get_v_head_dim` | Prevents a 38 GiB startup OOM and full-KV dequant just to read a dimension. Direct NVFP4-KV correctness/startup/RAM fix; B200 live launch and probes passed. | S | L | **PORT-NOW** |
| 4 | FlashInfer | `139beffed` / [#10373](https://github.com/flashinfer-ai/flashinfer/pull/10373), merged 12-04 | Widen pre-quantized NVFP4 CUTLASS MoE row expansion | Native packed FP4 row expansion, bit-identical. B200 whole-MoE gains +6–26% for medium/large T; architecture includes SM12x. Potential C4–C12 win, but SM120 microbench needed. | M | M | **PORT-NOW** with FlashInfer pin/overlay and SM120 A/B |
| 5 | SGLang | [#55426](https://github.com/sgl-project/sglang/pull/55426), draft; stacked on #55420 | Prewarm activation and EAGLE/NEXTN tree kernels | Adds inferred 8.3 s before-ready + 7.2 s first-warmup reduction. NEXTN matches native MTP spec path; 11 tests pass. No B300 A/B yet. | S | L–M | **PORT-NOW** as part of #55420 family; WAIT if base not ported |
| 6 | Pennyroyal 3.2 | `7694108ff25` / merge `82cd696244b` | FlashInfer SM12x NVFP4 as default backend | Clean 2,000-line family selects a native SM12x NVFP4 MoE runner and adds 1,018-line tests. Direct C1–C8 alternative to donor CUTLASS path. | M–L | H | **PORT-NOW** only isolated runner + tests; compare to `u1` SwiGLU, do not stack blindly |
| 7 | Pennyroyal 3.2 | `d878243cb52` / merge `9d49cdc735c` | MTP shard selection | Avoids loading/retaining wrong checkpoint shards in MTP. Direct startup/RAM/correctness and 404-line unit coverage. | S–M | M | **PORT-NOW** |
| 8 | FlashInfer | `a99c60b89` / #10149, merged 12-04 | Correct linear input scale-factor stride in CUTLASS MoE | Silent wrong results/NaNs for unswizzled NVFP4/MXFP8 at non-aligned hidden sizes. Bit-correct scale indexing; 185 tests pass on B200. Important if any SM120 fallback uses linear SF. | S | L | **PORT-NOW** dependency safety |
| 9 | FlashInfer | `da70f99c3` / #9484/#9499, merged 12-04 | Size GDN prefill tensor-map workspace by `%nsmid` | Fixes SM120 MPS illegal writes/corruption under display-sharing; 3,326 SM120 tests and MPS canaries passed. Very relevant if GPU desktop share/MPS is used. | M | M | **PORT-NOW** if MPS/display share; otherwise **LATER** |
| 10 | Pennyroyal 3.2 | `c67457f6023` / merge `24215d4552a` | Mamba load-back ordering | 39-line unified-cache Mamba component fix plus 93-line test; improves GDN/HiCache restore correctness and avoids stale state. | S–M | M | **PORT-NOW** after HiCache base audit |
| 11 | Pennyroyal 3.2 | `8bf17ad1bda` / merge `e2071844e98` | Prefill admission / HiCache backup wakeup | Changes scheduler + radix cache to resume admission after backup completion; 134-line test. Helps C8/C12 saturation and cache correctness. | M | M | **PORT-NOW** when HiCache enabled |
| 12 | SGLang | [#55407](https://github.com/sgl-project/sglang/pull/55407), open | RTX PRO 6000 Triton MoE configs, E=256 N=512 | Explicit same-GPU tuning data for low-M MoE. May improve Triton fallback and C1/C4 without custom kernels; no local result yet. | S | L–M | **PORT-NOW** as benchmark-only config trial |
| 13 | FlashInfer | `66180d5d4` / #9414, merged 12-04 | Clamp hybrid MoE buckets to configured max tokens | Prevents valid C1–C12 batches from mapping to an impossible >max bucket and failing workspace/compile. CPU tests 21/21. | S | L | **PORT-NOW** in dependency refresh |
| 14 | FlashInfer | [#10369](https://github.com/flashinfer-ai/flashinfer/pull/10369), open | Skip known-hanging TRT-LLM MoE cubins | Removes random autotune hangs/configs with unwired multicast barriers. Direct startup reliability, NVFP4. Tests cover SM100/103, not SM120. | S | M | **LATER**; cherry-pick if same config family appears on SM120 |
| 15 | FlashInfer | [#10394](https://github.com/flashinfer-ai/flashinfer/pull/10394), open | Persist CuTe DSL norm kernels to disk cache | Startup/JIT cache reduction for RMSNorm/fused-add; directly useful during cold starts. | S | L–M | **PORT-NOW** when CuTe DSL cache refresh is validated |
| 16 | FlashInfer | `13d868828` / #9851, merged 12-04 | Wait for concurrent artifact download | Prevents first-use multi-process JIT failure when cubin/header download exceeds 30 s (observed 104/170 s). No GPU math impact. | S | L | **PORT-NOW** dependency correctness/startup |
| 17 | SGLang upstream | `0ccb85aa1e6` / #53521, merged 12-04 | Compile only caller weight type in Marlin MoE JIT | Less JIT code/compile footprint for any Marlin fallback. Low direct C1 speed impact, useful startup/RAM. | S | L | **LATER** upstream rebase candidate |
| 18 | Pennyroyal 3.2 | `3c4ea237f5b` / merge `38d3d67aa68` | Keep NVFP4 swizzle padding on input device | 5-line upstream backport prevents CPU padding allocation/device-context assumption. Small correctness/avoid copy for scale swizzle. | S | L | **PORT-NOW** if line absent in `u1` |
| 19 | SGLang | [#55212](https://github.com/sgl-project/sglang/pull/55212), open | Prewarm HiCache JIT during weight load | Simpler predecessor to #55420, direct HiCache startup. Superseded by generic design. | S–M | L | **WATCH**; take #55420 instead |
| 20 | vLLM | [#71962](https://github.com/vllm-project/vllm/pull/71962), open | LiteTree verification for an 8-node spec tree | Demonstrates +13.5% decode and +10% accepted length vs stock chain with unchanged verify-row count; full tests. But Nemotron/GB300/CuTe-specific and needs tree-head checkpoint, not MTP-head compatible. | L | H | **WATCH** as architecture/reference, not direct port |
| 21 | Donor | `478bac3c716` | Q14 L-OEA prologue, GDN WY AOT cache, VT dead-row skip | FlashInfer overlays promise GDN startup and lower sparse/MoE waste. Direct to target, but opaque 830-line overlay over old 0.6.17 and mixed correctness-sensitive paths. | M | H | **WATCH**; mine GDN AOT cache only if startup still critical |
| 22 | Donor v3 | `1e281be60db` | Integrated SM120 low-M MoE, dense NVFP4, H22, Q14 L-OEA, fast load | 123-file/21k-line stack claims max speed and ~1.7M KV with packed MXFP4 in `minigun32`. Contains useful low-M MoE/GEMV ideas, but overlaps `u1`, changes output, and has huge integration/license/repro risk. | L | H | **LATER** as idea donor only; extract isolated kernels/benchmarks, never wholesale port |
| 23 | Donor v3 | `sm120_lowm_moe` in `1e281be60db` | SM120 low-M NVFP4 fused MoE | Potential C1/C4 low-row kernel with own 304-line tests. Already overlaps the current `u1` SM120 SwiGLU family and donor runner is a separate 1,635-line CUDA implementation. | L | H | **WATCH**; microbench against `u1` first |
| 24 | Triton | [#13117](https://github.com/triton-lang/triton/pull/13117), WIP | NVIDIA byte permutation, signed DP4A, INT8/FP4/FP8 packing | Lower-level packed-format building block potentially useful for SM120 NVFP4 reader/GEMV. WIP and no direct Qwen benchmark. | M–L | H | **WATCH** |
| 25 | Triton | [#13043](https://github.com/triton-lang/triton/pull/13043), merged 12-03 | Elide waits between pipelined TMEM accesses | Blackwell pipeline optimization can reduce kernel latency, but SM100/103-oriented; indirect to Triton 3.7.1 and no SM120 proof. | dependency | M–H | **WATCH** until a Triton release contains it |

## Top 5

1. **FlashInfer #10402** — default stable SM12x QSA/NVFP4 support; highest direct correctness/availability value.
2. **SGLang #55420 + #55426** — measured ~10.6% total launch reduction on a cold B300 load; direct path toward `<240 s` by overlapping JIT with weight I/O.
3. **SGLang #55385** — eliminates a 38 GiB full-pool dequant OOM at NVFP4-KV startup; unusually clear PORT-NOW correctness fix.
4. **FlashInfer #10373 + #10149** — native NVFP4 MoE expansion speedup plus mandatory scale-stride correctness fix; benchmark together on C1/C4/C8/C12.
5. **Pennyroyal 3.2 SM12x/MTP/HiCache families** — isolated, test-heavy releases: SM12x runner (`82cd...`), MTP shard selection (`9d49...`), Mamba load-back (`2421...`), and admission (`e207...`); port individually, not as the 3.2 tree.

## Recent source sweep

- **SGLang upstream:** 12-04 additions were mostly unrelated diffusion/AMD/KDA-SM107. New directly portable items are the JIT-prewarm stack, NVFP4 startup OOM fix, and existing upstream-to-current rebase delta. No 12-04 mainline QSA-SM120 kernel was found; #10402 fills that gap in FlashInfer.
- **Donor:** exactly three new commits on 12-04 (`478bac3`, `1e281be`, `6398fe0`). Broad v3 release, high risk and material output changes; use only as a comparison source.
- **HyperBurst:** main moved, but it remains packaging/token-map material with no independent engine delta beyond donor v3.
- **Lesilva:** only 12-03 optional prefill/long-context bundle (`8e6de66`), already after but not in the prior 12-03 watch table; it bundles upstream #50306/#43032/#41273/#54463. Directly overlaps known/new HC/GDN/long-context work, no 12-04 change; **WATCH**, not a top port.
- **Pennyroyal:** 3.2.0 branch released on 12-04. New isolated source families are the strongest fork update: SM12x NVFP4, MTP shard selection, Mamba restore, and backup/admission.
- **hyudryu:** no 2026-12-04 commits.
- **FlashInfer:** main gained #10373 performance, #10149 correctness, #9499 GDN SM120 correctness, plus several JIT/bucket fixes. Open #10402 is the most direct target item. Open PR search also found `#10410` batch-invariant MoE host/compile reduction (WATCH).
- **Triton:** no small, direct SM120/NVFP4 production patch in 12-01..04. #13117 is WIP; #13043 is merged but dependency-gated.
- **vLLM:** no direct single-SM120 Qwen3.8/NVFP4 patch newer than the cutoff ranked over the SGLang/FlashInfer candidates. Relevant main commits were `c605d544` (b12x NVFP4 token planning), `5f214301` (scale load), and `436f5d67` (Mamba checkpoint semantics); most are architecture-specific or TP1-host policy references. #71962 LiteTree is valuable only as a speculative-tree concept.

## Status changes of known items

- **SGLang #53368/#53369/#53370:** remain catalogue Wave B, not replaced by a 12-04 upstream status change found here.
- **FlashInfer 0.7.7:** PR/release work continues; #10402, #10373 and #10149 are NEW deltas beyond the prior 0.7.7rc1 watch.
- **Donor v3 supersedes the 12-03 config-only comparison:** now offers new low-M kernels and overlays, but with output-changing opt-ins and broad source divergence. Do not treat it as a clean next A0 refresh.
- **Pennyroyal 3.2 is materially newer:** prior watch only described the old 3.1.7 engine. The new branch is 12-04 and has discrete, test-backed families.

All results are source claims unless noted; no GPU benchmark was run in this task. `u1/sm120` ancestry was checked for the primary SHAs, and all ranked new SHAs/PR heads were absent from that branch at scan time.
