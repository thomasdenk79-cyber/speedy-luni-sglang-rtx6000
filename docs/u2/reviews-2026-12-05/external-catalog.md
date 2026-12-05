# External patch catalog for T1 (`t1/next` 8230dfbfb6f), 2026-12-05

Method: read-only. Sources: `git log` on t1/next, pennyroyal-main-sm120-final (3.2.0), lesilva/main, reports `upstream-gap-v3.md`, `plan-t1-next-2026-12-05.md`, `patch-watch/2026-12-05*.md` (no new internet items after 12-03). No GPU work was done. Gains are the sources' claims. "In T1" is based on t1/next subjects and symbols from the gap report. Run `git cherry` again before porting.
Already in T1 (top 4 commits): Penny `fa7f8c7` (extend syncs) → 356404c, `8bb2512` (graph page table/scratch) → 3a07b99, `aae809d` (grouped MQA) → 2e7434e, `f46a7b9` (min_p) → 8230dfb. These were measured as perf-neutral, but the correctness parts stay.
T1 pins FlashInfer **0.6.17** (`python/pyproject.toml`) plus donor overlays `vt`/`vtoea`.

Profile weights (C1/C8): MXFP8 GEMM 26/22, MoE 21/23, W8A16 GEMV 12/3, BF16 cuBLAS 0/11, HC mix2 11/3, GDN 4/9, MXFP8 act-quant 3/2, QSA small.

## A. Dense MXFP8/NVFP4 GEMM + quant (biggest block, fewest external patches)
| Candidate | Source | What | Gain claim | Exact | Fit | In T1 | Eff | Prio |
|---|---|---|---|---|---|---|---|---|
| Wide-verify W8A16 / FP8 head up to 64 rows | Penny 3.2 `226930a` (#200), Lesilva `0003` | Keeps W8A16 GEMV / head GEMM on the fast path for verify widths up to 64 | +31–50 % decode at C6–C16 | exact for W8A16; FP8 head path must be checked | direct port; hits GEMV 12/3 and part of the BF16 fallback | no | M | **P1** |
| Small-M MXFP8 tile config (64-tile / split-K) for M≤16 | idea; FlashInfer 0.7.x SM120 mxfp8 GEMM tactics (via Penny `f00c0a9` FI 0.7.5.post1 family) | Today T1 uses 128-tiles. Autotune with smaller tiles at decode M | unknown; the block is 26 % | exact (same math, different reduction order unless no split-K → bit-exact) | adapt: needs the FI bump or own CUTLASS config | no | M | **P1** (largest block) |
| Fuse MXFP8 act-quant into the previous op (RMSNorm/HC output) | idea, like Lesilva `0005` fused prep | Removes the separate quant kernel | ≤3/2 % | bit-exact if the same rounding is kept | adapt | no | M | P2 |
| PTX e2m1x2 with ptxas 13.5 | own `wip/v3-ptxas` | Faster NVFP4 GEMV convert | GEMV speed | GPU MATCH pending | own | no | S | P2 |
| SM120 FP8 rowwise small-M → torch | SGLang `a17e5bc` #51610 | Small-M FP8 dispatch | FP8 paths only | exact | n/a (MXFP8, not rowwise FP8) | no | S | Low |
| NVFP4 SF swizzle padding on device | Penny `3c4ea23` (#186) | Avoids a CPU allocation and copy | startup and small runtime gain | exact | direct | no | S | P2 |

## B. MoE (NVFP4, 512E top10)
| Candidate | Source | What | Gain claim | Exact | Fit | In T1 | Eff | Prio |
|---|---|---|---|---|---|---|---|---|
| qf_moe_tc / qf_moe | Lesilva `extras/qfuse` (c00360192ab) | SM120 FP4 tensor-core MoE for T 9..64 | 1.15–1.20× vs CUTLASS | bit-exact vs CUTLASS | measured **neutral or slower than donor SwiGLU for T≥13** | no | – | HOLD (only T≤12 window) |
| CUTLASS MoE input SF row stride fix | FI #10149 `a99c60b89` | Linear input SF uses its own stride | correctness (NaN at unaligned hidden) | fix | patch the vt/vtoea overlay; check if donor SwiGLU is affected | no | S | **P1** |
| Pre-quantized NVFP4 row expansion | FI #10373 `139beffed` | Wider expand kernel | B200 +6–26 % at prefill/med-M | bit-identical | adapt into overlay; prefill only | no | M | P2 |
| SM12x NVFP4 MoE runner | Penny `87c35c2` (#192) | flashinfer_sm12x_nvfp4 runner (2k lines) | speed | exact vs CUTLASS | A/B vs donor SwiGLU | no | M–L | P2 |
| b12x SM120 tiny-decode MoE | FI #10112 / #8494 (open) | Decode with ≤8 tokens | C1–C8 | exact/deterministic | watch | no | M | Watch |
| Inkling2 low-M routing + grouped GEMM + fused quant | SGLang #53368–70 | Low-M MoE stack | C1–C8 | exact vs ref | A/B vs donor | no | L | P3 |
| W4A16 fused MoE | FI #9572 | W4A16 low-M | – | **output-changing** | labelled A/B only | no | M | P3 |
| Hybrid MoE bucket clamp | FI #9414 | Autotune and workspace at small M | robustness | exact | direct | no | S | P3 |
| Triton MoE configs PRO 6000 | SGLang #55407 (open) | Triton fallback configs | – | exact | E=256, not 512; low value | no | S | Low |
| Router gate BF16 → fused topk GEMV | idea (Lesilva `0005` gate fusion) | Router GEMM is in the BF16 11 % at C8 | part of 11 % | exact if fp32 accumulation is kept | adapt | no | M | P2 |

## C. HC / BF16 small GEMMs (11 % C8, HC mix2 11 % C1)
| Candidate | Source | What | Gain | Exact | Fit | In T1 | Eff | Prio |
|---|---|---|---|---|---|---|---|---|
| HC MIX2 wide-verify widths | Penny `226930a` / Lesilva `0003` | HC mix2 kernel covers up to 64 rows, so no cuBLAS fallback at C8 | inside the +31–50 % above | exact (BF16 path) | direct; targets the C8 HC down/up fallback | no | M | **P1** |
| hc_mix FP8-TC | Lesilva `0006` | FP8 tensor-core HC mix | prefill speed | **output-changing** | skip (Lesilva notes it too) | no | – | No |
| GDN in_proj_ba + PLE k/v proj → batched GEMV | idea | Remove BF16 cuBLAS small GEMMs | part of 11 % | exact with the same accumulate order | own kernel | no | M | P2 |

## D. GDN
| Candidate | Source | What | Gain | Exact | Fit | In T1 | Eff | Prio |
|---|---|---|---|---|---|---|---|---|
| 6-in-1 GDN prep + sparse_gqa opt | Lesilva `0005` | Fused GDN prefill prep | 1.2–2.5× kernel, C8 +6–8 % | bit-exact (sampled 1e-4) | port onto donor | no | M | **P1** (GDN 9 % C8) |
| GDN prewarm #50306, conv1d prefetch #54463, packed PLE short conv #43032, prefill-share #41273 | Lesilva `0006` | Prefill/JIT | prefill +6–12 %, no JIT freeze | bit-exact (except HC FP8, skip) | direct | no | M | P2 |
| SM120 GDN prefix_lens / NaN leak | FI #10113 (open) | Correctness | fix | fix | via FI or overlay | no | S–M | P1 if FI GDN prefill is used |
| GDN prefill TMA nsmid | FI #9499 | MPS-safe workspace | fix | fix | direct | no | S | P3 |
| fp32 prefix checkpoints | SGLang #44195 `9461ed1` | Prefix-cache accuracy | fix | output-changing (fix) | conflicts | no | M | P2 |
| conv-state dtype cast | SGLang #52974 `f028528` | Correctness | fix | fix | direct | no | S | P2 |
| No torch.compile clone of pools | SGLang #51709 `75d24d4` | Memory | KV room | exact | adapt | no | S–M | P2 |
| Bit-exact tuple replay / ReplaySSM stages | SGLang #42388, #46633 | GDN MTP verify | – | exact | large dependency | no | L | P3/Watch |
| Fused GDN MTP 16-token verify | vLLM #70253 | Reference design for adaptive-16 MTP | – | exact | idea | n/a | L | Watch |

## E. QSA / NVFP4 KV
| Candidate | Source | What | Gain | Exact | Fit | In T1 | Eff | Prio |
|---|---|---|---|---|---|---|---|---|
| get_v_head_dim without full-pool dequant | SGLang #55385 (open) | Avoids startup OOM with NVFP4 KV | memory | exact | direct | no | S | **P1** |
| QSA graph scratch kept alive | SGLang #53163 `b7df069` | CUDA-graph memory-safety bug | fix | fix | direct (Lesilva c003601 backport) | check (only the Penny sibling is in) | S | **P1** |
| Extend row map from host lengths | SGLang #50622 `4593b48` | Sync removal | small | exact | direct | check; Penny `fa7f8c7` overlaps | S | P2 |
| Fused K/V NVFP4 gather-dequant | Lesilva `0005` | sparse attention gather | kernel 1.2–2× | bit-exact | QSA is small in the profile | no | M | P3 |
| FI SM12x qsa_sparse_paged_attention | FI #10402 (open) | Native QSA backend NVFP4/FP8/BF16 | – | compare numerics | A/B later | no | M | Watch/P2 |
| QSA raw-key ring pow2 | vLLM #71242 | Ring sizing bug | fix | fix | audit donor sizing | n/a | S | P3 |
| QSA split-K / FP8 Q | vLLM #70187/#70349 | FP8 KV only | – | output-changing | n/a | n/a | L | No |
| Grouped MQA, extend syncs, graph table | Penny 3.2 | – | neutral on T1 | exact | – | **yes** | – | done |

## F. Spec / MTP / sampling / scheduler
| Candidate | Source | What | Gain | Exact | Fit | In T1 | Eff | Prio |
|---|---|---|---|---|---|---|---|---|
| Fused draft sampler | Lesilva `0005` | One kernel for draft sampling | part of C8 +6–8 % | bit-exact | direct | no | S–M | P2 |
| FR-Spec Block Verification | Lesilva `0004` (3.1.5 `0006`) | Block verify for acceptance | acceptance gain | **output-distribution-preserving, not token-identical** | labelled run | no | M | P3 |
| Prewarm EAGLE/NEXTN tree kernels during load | SGLang #55420/#55426 | Startup −10 % | – | exact | direct | no | M | P2 |
| Prefill admission wakeup | Penny `7652dec` (#196) | Scheduler admission | latency | exact | direct | no | S | P3 |
| min_p NEXTN | Penny `f46a7b9` | – | fix | fix | – | **yes** | – | done |

## G. Stability / correctness
| Candidate | Source | Prio |
|---|---|---|
| FI #10149 MoE SF stride; SGLang #53163; #55385 | see B/E | P1 |
| FI #7157 double-buffered pinned prefill workspace (H2D race) | FI | P2 |
| #168 EOS guard | Lesilva (9a271b9) | P2, S, check whether donor has it |
| Mamba pingpong fix / recoverssm budget | Lesilva `0002` (all Penny versions) | P2, check against donor |
| Unused-weight route (#197), TP1 allocator (#204) | Penny 3.2 | P3 |
| Triton #12962 TMA store scratch reuse | Triton (dependency) | Watch; affects Triton TMA kernels |

## H. Startup / loader
| Candidate | Source | Gain | Exact | Eff | Prio |
|---|---|---|---|---|---|
| MTP shard-only load | Penny `47377f1` (#187) | RAM/startup | exact | S–M | **P1** |
| Expert weight index (#188), fastsafetensors buffer (#189), RAM PLE loading (#190) | Penny 3.2 `3be4182`/`3b1e5f6` family | startup/RAM | exact | M | P2 |
| JIT concurrent-download wait | FI #9851 | robustness | exact | S | P3 |
| CSF fast decode, THP PLE | own | – | – | – | already in T1 |

## I. HiCache / NIXL (later, `t1/hicache-nvfp4`)
| Candidate | Source | Note |
|---|---|---|
| Mamba load-back rollback (#194), cache hash attach (#195), cache-tier accounting (#206), NIXL storage backups (#193), NIXL watermark (#207) | Penny 3.2 | Port together with rc2 `071b8d4`, `af95280`, `47045ec`, `a22a95b`; byte-exact restore test |

## J. Toolchain
| Item | Source | Note | Prio |
|---|---|---|---|
| FlashInfer 0.6.17 → 0.7.5.post1 + CuTe DSL 4.8 | Penny `f00c0a9` (#191 flashinfer-family) | Needed for FI #10149/#10373/#9414/#7157/#9851 and SM120 GEMM tactics; must re-validate donor `vt`/`vtoea` overlays → large | P2 (M–L) |
| ptxas 13.5 (CUDA 13.x) | own wip/v3-ptxas | e2m1x2 PTX | P2 |
| Triton release with #12962 | Triton | Bump when released; check donor Triton kernels | Watch |

## Ranked next steps (exact first)
1. Wide-verify set (Penny `226930a` / Lesilva `0003`), BF16 parts first: targets the C8 BF16/HC fallback (11 %) and the GEMV.
2. Correctness S-items: SGLang #55385, #53163, FI #10149 overlay fix, Penny `47377f1`.
3. Lesilva `0005` GDN 6-in-1 prep + fused draft sampler (GDN 9 % at C8).
4. Small-M MXFP8 GEMM tiling study (26 % block; no external patch exists, own work or FI 0.7 tactics).
5. Lesilva `0006` exact parts (#54463, #50306, #43032, #41273); skip HC FP8-TC.
6. FI 0.7.5 bump as a separate family, A/B with `--expect-sha`.
