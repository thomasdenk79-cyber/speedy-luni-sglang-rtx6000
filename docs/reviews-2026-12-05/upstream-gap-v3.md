# Upstream gap vs donor v3 (`donor/flash-next-fast` 6398fe0), 2026-12-04

Method: `git fetch upstream pennyroyal hyperburst` plus `donor flash-next-fast` (the bare `git fetch donor` failed on a missing ref). Temp worktree at `/tmp/opencode/dwt`. Each item was checked by PR number in donor subjects (17,426 commits), `git apply --check` (forward and reverse), and a grep for the key added lines and symbols. FlashInfer, Triton and vLLM PRs came from the GitHub API (merged ≥ 2026-11-20).

**Main finding:** donor v3's upstream base is **2026-08-27** (`e7e78940168`, merge-base with `upstream/main`), plus about 180 donor-own commits. It pins **flashinfer 0.6.17** plus its own overlays (`vt`, `vtoea`). So every upstream SGLang or FlashInfer 0.7.x patch below is absent unless the donor re-implemented it. None of the ones checked had been re-implemented. No GPU run was done; all gains are claims from the source PRs.

**Corrections to `/tmp/opencode/upstream-research.md`:**
- Pennyroyal `d878243cb52` is a style commit, and `c67457f6023` is a merge commit. The real commits are:
  - `47377f1de5d`: MTP shard selection.
  - `7faafd6fcc4`: Mamba load-back rollback.
  - `7652dec4522`: admission wakeup.
  - `87c35c28e67`: SM12x NVFP4 MoE runner.
- SGLang #55385, #55420, #55426 (draft) and #55407 are all still **open**.

## Gap table (donor v3 lacks all rows unless noted)

| Source | PR / commit | Date | What | SM120 / target relevance | In donor v3? (evidence) | Exactness | Effort | Prio |
|---|---|---|---|---|---|---|---|---|
| FI | #10402 (open) | 12-04 | Functional SM12x `qsa_sparse_paged_attention`, NVFP4/FP8/BF16 | Direct QSA on SM120 | no: FI 0.6.17, no QSA-SM12x in overlays | exact (new backend; compare numerics) | M | P1 |
| FI | #10113 (open) | 12-04 | Isolate SM120 GDN `prefix_lens` and cross-seq NaN/Inf leaks | GDN prefill correctness on SM120 | no | correctness fix | S–M | P1 |
| FI | #10149 `a99c60b89` | 12-04 | CUTLASS MoE: linear input SF row uses its own stride | Wrong results or NaN for unswizzled NVFP4 SF at non-aligned hidden sizes | no: `input_num_cols` absent in `vt`/`vtoea` `cutlass_fused_moe_kernels.cuh` | correctness | S (overlay patch) | P1 |
| FI | #10373 `139beffed` | 12-04 | Widened pre-quantized NVFP4 MoE row expansion | MoE prefill/medium-M; B200 +6–26% | no: `expandPrequantizedFp4RowsKernel` absent | bit-identical | M (rebase onto donor overlay) | P2 |
| FI | #9499 | 12-04 | GDN prefill TMA workspace sized by `%nsmid` | SM120 under MPS/display sharing | no: `get_device_nsmid` absent | correctness | S | P3 (P1 if MPS) |
| FI | #9414 | 12-04 | Clamp hybrid MoE buckets to `tune_max_num_tokens` | Autotune/workspace failures at small M | no | exact | S | P3 |
| FI | #9851 | 12-03 | JIT waits for a concurrent artifact download | Cold-start robustness | no | exact | S | P3 |
| FI | #7157 | 12-03 | Double-buffered pinned prefill workspace (async H2D race) | Prefill correctness under overlap | no | correctness | S | P2 |
| FI | #9572 | 12-02 | Specialized SM120 NVFP4 W4A16 fused MoE (allowlisted token counts) | Low-M MoE on PRO 6000 | no (donor has its own `sm120_lowm_moe`) | W4A16 ≠ W4A4 (output-changing) | M | P3 (A/B only) |
| FI | #10112 / #8494 (open) | – | b12x SM120 NVFP4 MoE decode kernel; tiny-decode up to 8 tokens | C1–C8 decode | no | exact or deterministic | M | Watch |
| SGLang | #55385 (open) | 12-04 | `get_v_head_dim` avoids full-pool FP4 dequantization | Startup OOM with NVFP4 KV | no: `memory_pool.py:4189` still calls `full_kv_pool.get_value_buffer(...).shape` | exact | S | P1 |
| SGLang | #55420 + #55426 (open/draft) | 12-04 | Prewarm JIT keys and EAGLE/NEXTN tree kernels during weight load | Startup −10%; MTP | no | exact | M | P2 |
| SGLang | `b7df0693ff5` #53163 | 11-28 | QSA keeps graph-captured scratch alive after a larger eager batch | CUDA graph + QSA memory-safety bug | no: `_fa2_graph_scratch` absent | correctness | S | P1 |
| SGLang | `4593b484412` #50622 | 11-23 | QSA extend row map from host lengths (no device readback) | Prefill sync removal | no: `_extend_token_to_batch_idx` absent | exact | S | P2 |
| SGLang | `49b9657aba9` #46631 | 11-28 | QSA verify: share compressed-key reads across 4 verify rows | MTP verify speed | no (grouped kernel absent) | exact | M | P2 |
| SGLang | `9461ed19030` #44195 | 11-29 | GDN prefix-cache checkpoints taken from fp32 state | Prefix-cache accuracy | no: diff conflicts, 8/15 symbols | output-changing (fix) | M | P2 |
| SGLang | `f0285287b57` #52974 | 12-03 | GDN/Mamba: cast tracked activations to conv-state dtype | Correctness for tracked prefix states | no: `.to(conv_states.dtype)` lines absent | fix | S | P2 |
| SGLang | `75d24d4133a` #51709 | 12-01 | Stop `torch.compile` cloning GDN state/KV pools | Memory (KV accounting), speed | no (7/13 symbols) | exact | S–M | P2 |
| SGLang | `bc557abe8d1` #42388 | 11-30 | Bit-exact tuple replay for linear-chain spec verify (GDN) | MTP + GDN state correctness | no (23/40 symbols, conflicts) | exact by design | L | P3 |
| SGLang | `34271ca06b5` #46633 | 11-24 | Configurable ReplaySSM verify pipeline stages | GDN MTP verify tuning | no (0/2 symbols) | exact | M (depends on ReplaySSM) | Watch |
| SGLang | `ddc097ae751` #54463 | 12-02 | `causal_conv1d` prefetches prefill rows 8 tokens ahead | GDN prefill speed | no: `CAUSAL_CONV1D_FWD_BLOCK_M` absent | exact | S | P2 |
| SGLang | `eb59d712648` #51285 | 11-28 | 64-bit chunk offsets in packed Mamba prefill | Long-prefill overflow | no (applies cleanly) | fix | S | P3 (Mamba2 SSD; GDN unaffected) |
| SGLang | `8c6a3e280c3`/`ddbb891e424`/`efe49b44e9d` #53368–70 | 11-27 | Inkling2 SM120 low-M NVFP4 MoE routing + grouped GEMM + fused quant | C1–C8 MoE | no (donor has a separate `sm120_lowm_moe`) | exact vs. reference | L | P3 (A/B against donor kernel) |
| SGLang | `7054326df73` #37952 / `91c9a8d59cb` #53621 | 12-03 / 11-30 | SM120 FA4 auto-split verify; wider query tiles for long prefill | Full-attention layers, if FA4 is used | no (#53621 applies cleanly) | exact | S | P3 |
| SGLang | `a17e5bc53c2` #51610 | 11-29 | Small-M SM120 FP8 rowwise GEMM → PyTorch | Only FP8 dense paths | no | exact | S | Low |
| SGLang | `6e5e65cf509` #44194 | 11-24 | Fixed GDN output tile for varlen (deterministic mode) | Determinism only | no | exact | S | Low |
| SGLang | #55407 (open) | 12-04 | Triton MoE configs for RTX PRO 6000, E=256 N=512 | Triton fallback | no | exact | S | Low |
| Pennyroyal 3.2 | `47377f1de5d` | 12-01 | Load MTP draft weights only from header-selected shards | Startup/RAM, NEXTN | no: `filter_safetensors_files_by_key_hints` absent | exact | S–M | P1 |
| Pennyroyal 3.2 | `f46a7b90514` | 12-03 | Honor `min_p` during native NEXTN verification | MTP sampling correctness | no: `min_p_normalize_probs_torch` absent | output-changing (fix) | S | P2 |
| Pennyroyal 3.2 | `aae809debbf` | 12-03 | QSA grouped-decode MQA scorer for W4 verify | MTP verify speed | partial (6/15 symbols) | exact | M | P2 |
| Pennyroyal 3.2 | `8bb2512d895` / `fa7f8c755c2` | 12-03 | QSA graph page table sized to allocated row, packed scratch pinned; fewer extend-path syncs | Memory safety + prefill latency | no/partial (4/6, 9/10 symbols; not ancestors) | exact | S | P2 |
| Pennyroyal 3.2 | `87c35c28e67` | 12-02 | `flashinfer_sm12x_nvfp4` MoE runner (2k lines) | C1–C8 MoE alternative | no: runner file absent | exact vs. CUTLASS (A/B) | M–L | P3 |
| Pennyroyal 3.2 | `7faafd6fcc4` / `7652dec4522` | 12-02/03 | Mamba slot rollback on refused load-back; reopen admission after HiCache backup | HiCache + GDN | no | fix | S–M | P3 (only with HiCache) |
| Pennyroyal 3.2 | `3c4ea237f5b` | 12-01 | NVFP4 SF swizzle padding on input device | Avoids a CPU allocation and copy | no: `device=scale.device` line absent | exact | S | P2 |
| vLLM | #71242 | 12-02 | Qwen4Exp QSA raw-key ring capacity aligned to a power of two | QSA ring sizing bug (reference) | n/a; donor ring sizing unchecked | fix | S (re-impl) | P3 |
| vLLM | #70253 | 11-28 | Fused GDN MTP, 16-token verify windows | GDN MTP | n/a | exact | L | Watch |
| vLLM | #70187 / #70349 | 11-27/28 | Blackwell FP8 QSA split-K, tiny-M, PDL; FP8 Q with FP8 KV | QSA decode (FP8 KV only) | n/a | output-changing (FP8 Q) | L | Watch |
| Triton | #12962 | 11-30 | Fix scratch buffer reuse in pipelined TMA stores | Possible silent corruption in Triton TMA kernels | dependency (Triton release) | fix | dep | Watch |

These items are not SM120-relevant: FI SM103/SM107/Rubin "specialized" backends; Triton tcgen05 work (#12875, #13043), which is SM100-only; FI #4874 and #9657 (SM120 MegaMoE), which are EP- or multi-GPU-oriented.

## Ranked top-8 port list

1. **SGLang #55385**: NVFP4-KV `get_v_head_dim` without a full-pool dequant. S, exact; the donor code path is the same.
2. **SGLang `b7df0693ff5` (#53163) + Pennyroyal `8bb2512d895`**: QSA graph-scratch lifetime and page-table sizing. S, correctness.
3. **FI #10149 into the donor `vt`/`vtoea` overlays**: NVFP4 SF stride fix. S, correctness.
4. **Pennyroyal `47377f1de5d`**: MTP header-selected shard loading. S–M, startup and RAM.
5. **FI #10402 (+ #10113 GDN SM120 leak fix)**: SM12x QSA backend and GDN NaN isolation. M; validate against the donor QSA on PRO 6000.
6. **GDN correctness trio**: SGLang `9461ed19030` (fp32 checkpoint), `f0285287b57` (dtype cast) and `75d24d4133a` (no pool clone; frees memory). S–M.
7. **Prefill/verify speed set**: `ddc097ae751` (conv1d prefetch), `4593b484412` + Pennyroyal `fa7f8c755c2` (sync removal), and `49b9657aba9` / Pennyroyal `aae809debbf` (verify row-sharing). S–M, exact.
8. **SGLang #55420/#55426 JIT prewarm + FI #10373 row expansion**: startup and MoE prefill. M; benchmark C1–C12.
