# U2 gap list: what U1 (`u1/sm120` 54268da20e0) lacks vs T1 / HyperBurst v3 / Pennyroyal 3.2 / Lesilva

Read-only review, 2026-12-05. Repo `/srv/community-repos/speedy-sglang`. Method: ancestry checks (`merge-base --is-ancestor`), `git log A..B`, file/symbol presence (`git cat-file`, `git grep`), and spot checks of added lines for Penny PRs and Lesilva patches. These are static checks only: no GPU run, no numerics.

## Contents
- [Key facts](#key-facts)
- [Why U1 is HOLD-REWORK and what is still open](#why-u1-is-hold-rework-and-what-is-still-open)
- [Gap table (port order)](#gap-table-port-order)
- [Already PRESENT in U1](#already-present-in-u1-no-port)
- [Lossy opt-in rows (separate editions)](#lossy-opt-in-rows-separate-editions)
- [Launcher comparison](#launcher-comparison)

## Key facts
- **A05 `071fe46a3c5` is an ancestor of U1.** U1 = A05 + T031 (FP4-Local/CSF/PLE) + T044 + merge `097455d990b` onto upstream `e06da2ed96f` + 17 U1 commits. Most HyperBoost/A0.5 families are already in U1.
- **T1 `t1/next` 8230dfbfb6f = U1 base + 4 commits**: 356404c, 3a07b99, 2e7434e, 8230dfb (Pennyroyal 3.2 QSA/min_p ports). Further T1 WIP branches are **not** in U1: `t1/f-hyperboost-v3-exact` (+6c0ed8d, 643e21d), `t1/f-wide-verify`, `t1/f-qfuse`, `t1/f-mxfp8-smallm`, `t1/f-hc-exact` (WIP), `t1/hicache-nvfp4` (c230ad0).
- **Donor v3 sits 7 commits ahead of U1** (its base is in U1 history): 37afa37, bcc41a7, 8384a5d, 50da2fc, 478bac3, 1e281be (squash), 6398fe0.
- **Pennyroyal 3.2 and Lesilva have separate histories.** They are compared by content.
- **Upstream PRs already in U1:** #44195, #52974, #51709 (GDN fp32 prefix checkpoints, tracked pool dtype cast, torch.compile pool clone), #53163, #50622, #50306, #43032, #54463, #45520, #53368. Not in upstream or U1: #41273, #48262, #55385 (port from `feat/v3-upstream-fixes` 23274b37674). FlashInfer #10149 has the local port d63dd6dd154.

## Why U1 is HOLD-REWORK and what is still open
| Reason (review-u1 / judge / Astra, 2026-12-04) | Status 2026-12-05 |
|---|---|
| Real SM120 run at `dddafd3` was 0/48 at C1..C8. Cause: wide GDN dequant OOM (160 MiB), then the MoE >512 fallback OOM (840 MiB) at `--mem-fraction-static 0.91` | **OPEN.** be17588 (chunked wide MoE SwiGLU), 10b8195 (native NVFP4 split), 42a7b02 and 54268da (PLE mask) landed. The rerun `2026-12-05-u1-sm120-chunked-wide-r1` at **54268da is still 0/48**: the server never came up (`ConnectionRefused`), and no server log was kept. Astra notes that `apply()` still reaches `_wide_m`. |
| QFN-R01-MEMACCT: the static budget does not reserve prefill activation/workspace. FP4 cell size uses the generic recipe while QSA uses its own recipe. Launcher overrides are duplicated | **OPEN.** No budget reconciliation commit exists. The launcher still layers `--mem-fraction-static 0.91` on top of serve-fast `WA_MEM_FRACTION=0.96`. |
| Mislabelled runs: `u1-sm120-c1-c8`, `-repeat` and `-nstg5` record engine `dab27e4`, which has neither the SM120 kernel nor NSTG5 | **OPEN** as evidence. No valid SM120 or NSTG5 speed number exists. U1 without SM120 reached about 95 % of T1 at C1 (330 vs 347), which misses the 98 % gate. New: the T1 "exact" reference `2026-12-05-ref-t1-exact` records `SGLANG_MOE_PRUNE_SINGLETON_TAU=0.08` and `SGLANG_GDN_QKVZ_NVFP4=1`, both serve-fast `wa` defaults. That makes it **lossy, not exact**. Relabel it, or set both to off. |
| swiglu alpha/beta/limit bypass in the fused dispatch | **Fixed** by 3a41418 (guard). Numerics are still unproven. |
| Form: no QFN register cards, 17 mixed commits (5 diagnostic: ab9da57, 3503f65, d039f1b, 8810462, a0e6d32), generated FlashInfer artifacts fail `diff --check` (5638d61) | **OPEN.** Squash into family commits (HC, GDN direct-layout/NVFP4, dense wide-M, SM120 MoE) before the engine pre-push gate. |
| P4/P5 gates: no 20-request smoke, no per-family accuracy | **OPEN.** |

## Gap table (port order)
Exact families come first, sorted by speed relevance within each priority. Status is relative to U1 `54268da20e0`. Effort: S = cherry-pick, M = conflict or adaptation, L = rework or kernel.

| # | Family | Status in U1 | Port from (SHA) | Effort | Exact | Notes |
|---:|---|---|---|---|---|---|
| 0 | QFN-R01-MEMACCT budget + wide-M OOM (prerequisite) | MISSING | own work; inputs from Astra §R01 | M | yes | Blocks every measurement. Do this before any speed port. |
| 1 | QSA extend-path stream-sync removal | MISSING | T1 `356404c066b` (Penny #198 `124991e0647`) | S | yes | Applies cleanly on the U1 base |
| 2 | QSA graph page-table sizing + pinned captured packed scratch | PARTIAL (#53163 present) | T1 `3a07b99ff3b` (Penny #199 `55c962c4638`) | S | yes | Only the Penny-specific remainder |
| 3 | QSA grouped decode MQA scorer (adaptive-width verify) | MISSING | T1 `2e7434e33d9` (Penny #201 `4db7ce7bb36`, Lesilva 0004 MQA part) | S | yes | Neutral live on T1; keep as a flag |
| 4 | min_p in native NEXTN verify | MISSING | T1 `8230dfbfb6f` (Penny #202 `fa714389b23`) | S | correctness fix | |
| 5 | GDN WY CuTe object persistence / AOT cache | PARTIAL: U1 has `SGLANG_GDN_AOT`, `SGLANG_GDN_DSL_PERSIST`, 7fc255d | `t1/f-hyperboost-v3-exact` `6c0ed8d1bdc`; overlay from donor `478bac3c716` (GDN WY AOT part only) | S | yes | Startup only |
| 6 | MoE redundant shared-input clone gate | MISSING | `643e21d998f` | S | yes | |
| 7 | NVFP4 KV: no pool dequant on Triton path (SGLang #55385) | MISSING | `feat/v3-upstream-fixes` `23274b37674` | S | yes | Not merged upstream yet |
| 8 | NVFP4 MoE linear scale stride (FlashInfer #10149) | MISSING (FI side) | `d63dd6dd154` | S | yes | Check against the FI version in the u2 image |
| 9 | SM120 low-M NVFP4 MoE (`sm120_lowm_moe.cu/.py`) | MISSING (U1 has upstream #53368 low-M routing and its own SwiGLU kernel) | donor `1e281be60db`: files `layers/moe/csrc/sm120_lowm_moe.cu`, `layers/moe/sm120_lowm_moe.py`, `flashinfer_cutlass.py` hunks, `test_sm120_lowm_moe.py` | L | claimed exact | Must be split out of the squash. Compare by shape against U1 `dddafd3`/`be17588`, qfuse and Penny sm12x |
| 10 | qfuse `qf_moe`/`qf_moe_tc` SM120 FP4 TC decode MoE | MISSING | `t1/f-qfuse` `c590090a972`, `0bd45088fb2`, `d9646355779`, `35214f13171` (Lesilva c00360192ab) | M | bit-exact vs CUTLASS | Neutral live on T1 (`ab-qfuse-tc12`) |
| 11 | Penny SM12x NVFP4 MoE runner (`flashinfer_sm12x_nvfp4.py`) + FI 0.7.5.post1 | MISSING | Penny #192 `82cd696244b` (`7694108ff25`), #191 `93659e2ee7b` | M | check | Alternative runner (Astra F06) |
| 12 | Wide-verify 17..128 rows: W8A16 wide GEMM, hc_mix2 padded ROWS buckets | MISSING (U1 W8A16 stops at `GEMV_MAX_M=32`) | `t1/f-wide-verify` `1e968ca96f1`, `82f68d91f50`; idea source Penny #200 `1273f282ddd` (`hillclimb_wide_gemm.py`), Lesilva 0003 | M | BF16/W8A16 parts only | The FP8-head pieces are not exact. Keep them in a separate row |
| 13 | Exact HC wide-row groundwork | MISSING (WIP) | `t1/f-hc-exact` `51e7dad6340` | M | yes | WIP, parked |
| 14 | Small-M MXFP8 SM120 block-scaled GEMM | MISSING | `t1/f-mxfp8-smallm` `5f72a2a4ef4`, `fb24f1a412d` | M | check | Tested in `ab-mxfp8-smallm` |
| 15 | Fused 1K kernels (`hb_1k_kernels.py`), fast prefill/boot, `lazy_compile`, `dynk_router` (exact parts) | MISSING | donor `1e281be60db` | L | mixed | Large squash (123 files, +21k lines). Classify each file; `dynk_router` changes outputs |
| 16 | Adaptive MTP 3..15/16 stabilisation | PARTIAL: U1 has the adaptive runtime, confidence policy, T044 16-token ring | `f04/adaptive` `237ed6bc109`, `d1fb9784809` | S | yes | |
| 17 | MTP embed table checkpoint mapping fixes | PARTIAL: U1 has `SGLANG_MTP_EMBED_TABLE` 3b2df8b and cache 5ed0c78 | `f04/embed` `16d021db95d`..`0f562b16668` (4 commits) | S | correctness | |
| 18 | HotRS sparse rejection sampling | PARTIAL: U1 has RS2 `SGLANG_OPT_SPEC_SPARSE_RS` 37b4e03 and hot-vocab RS f88d891 | `f04/hotrs` `65944b13662` | M | distribution-exact (RS) | |
| 19 | Dynamic draft vocab ring + adaptive policies | MISSING (`SGLANG_SPEC_DYNAMIC_VOCAB_*` absent) | rc2 `50f3315bd2`, `698a65db95`, `13e8716af9` (QFN-0099/0148/0178) | M | RS-exact | Deferred in PATCHES.md |
| 20 | Donor mixed draft-head replaceable LRU | MISSING | `luni-donor-lru` `0248b5a15ec` | S | yes | |
| 21 | Mamba ping-pong admission guard (`_mamba_admission_ok`) | MISSING | Lesilva `patches/pennyroyal-3.1.7/0002-optional-mamba-pingpong-fix.patch` | S | yes | Prevents a scheduler assert or crash at high concurrency |
| 22 | Mamba load-back call-off fix | MISSING | Penny #194 `24215d4552a` | S | yes | HiCache path |
| 23 | Reasoning EOS guard (#168, `QWEN_S_REASONING_EOS_GUARD`) | MISSING | Lesilva 0005 (`schedule_batch.py` hunk) | S | changes behaviour by flag only | |
| 24 | Lesilva 0005/0006 rest: fused K/V NVFP4 gather-dequant, GDN 6-in-1 prep, `hc_mix_prefill_sm120`, prefill-share #41273 | PARTIAL (#50306, #43032, #54463, `fused_draft_sample` and `sparse_gqa` already present) | Lesilva `9a271b93c1a`, `8e6de66c565` | M | yes except HC FP8-TC | Skip the HC FP8-TC prefill |
| 25 | Loader: MTP shard selection / host-RAM PLE key hints / fastsafetensors buffer close / expert-weight index / unused-weight route | PRESENT-equivalent: `SGLANG_STARTUP_WEIGHT_SHARD_FILTER` 8e56f28, `SGLANG_EXPERT_MAP_INDEX`, fastsafetensors iterator. MISSING: PLE host-RAM hints #190, `fb.close()` #189, #197 | Penny #190 `e3a9255a543`, #189 `d65d09bba47`, #197 `2ee7676d6f8` | S | yes | Startup/RAM only |
| 26 | Scheduler: prefill admission reopen after D2H backup | MISSING | Penny #196 `e2071844e98` | S | yes | HiCache-only |
| 27 | HiCache + NVFP4 KV sidecars, MTP sidecar | MISSING | `t1/hicache-nvfp4` `e081f88`..`c230ad08648`; Penny #193/#195/#206/#207 | L | byte-exact restore | Planned last ("later") |

## Already PRESENT in U1 (no port)
| Family | U1 evidence |
|---|---|
| FP4-Local loader + CSF scales | 6241d132d92, 9b785a3ba22, 435e9d24911, d73594d6fdb, b72f08fea68, 8409c2d26f5, df8086523e8, 1173abe4e4b |
| NVFP4 PLE offload/gather | 5c3c0b65d54, 98b602acf03, 99bbd202a78, 969a169e8a5, 5cbb521839e, 0255dc2d87a, f505fee468f, 7001496069b, 071fe46a3c5 |
| NVFP4 KV for QSA + Cake decode + FP8 scratch | 8b449b61fa4, 4ace251c859, 05d579effe2, 6b365d91ffa, 629ade0d3e9, f6787a4e61b (Lesilva 0001 equivalent) |
| QSA pending-ring 16-token verify | 3621caa9a2f, 20de5ab83a2, 96024f97aad |
| Donor SM120 NVFP4 SwiGLU MoE | 135a7a04447, 995d232be87, 4a01a0e930e; U1 dddafd3, 3a41418, be17588 (unproven, see HOLD) |
| W8A16 GEMV, HC mix2/FP8/combine/gate-early/apply fusion, PDL | b1e38cf, bf13c84, f8a6a0e, 2a0f3ed, e5ee158, cf2c08f, e4882a0, 031ad3e, 5fdfe0c, 7000fd4; U1 4a885436, 090dc4e, 36e6a81 |
| Adaptive spec base, hot-vocab draft head, draft logits out, skip vocab weights | 095a56c, 33621a3, ecda1b0..b34dc26, 6e3ab12, 67ae7c7, c2f9ea7, 5fa5a15, 0f0db4b |
| GDN fp32 prefix checkpoints / tracked activation dtype / compile pool clone | upstream #44195 9461ed19030, #52974 f0285287b57, #51709 75d24d4133a |
| N1 NVFP4 dense GEMV, GDN qkvz NVFP4 (lossy flag), GDN direct layout | 82c83ea, 7aab648, c35a208, 3309b17; U1 b582c3f, 30dcdb1, 1a08808, 10b8195 |
| Startup: shard filter, MTP embed cache, autotune replay, fastsafetensors, expert map index, MoE bulk load | 8e56f28, 5ed0c78, `SGLANG_STARTUP_*`, `SGLANG_EXPERT_MAP_INDEX`, `SGLANG_MOE_BULK_LOAD` |
| NVFP4 swizzle padding device (Penny #186) | lines already present |

## Lossy opt-in rows (separate editions)
None of these goes into the exact `normal` profile. Port each one only as a labelled flag.

| Family | Status in U1 | Source | Effort |
|---|---|---|---|
| MoE singleton pruning (`SGLANG_MOE_PRUNE_SINGLETON_TAU`) | PRESENT, **on by default** in serve-fast `wa` (0.08) | — (donor 37afa37 turns it off in `normal`: port this launcher fix, S) | S |
| GDN qkvz NVFP4 (`SGLANG_GDN_QKVZ_NVFP4`) | PRESENT, **on by default** in `wa` | donor 37afa37 default-off | S |
| Q14 batch-consensus L-OEA prologue | PARTIAL (OEA control file present; the Q14 prologue is not) | donor `478bac3c716`, `1e281be60db` | M |
| D4 RHT-256 4-bit GEMV (`rht256_*`, `rht_4bit_gemv.py`) | MISSING | donor `1e281be60db` | L |
| H22 dense NVFP4 | PARTIAL (`nvfp4_dense.py` older version) | donor `1e281be60db` | M |
| Packed MXFP4 KV (RHT-256 + OCP) | MISSING | donor `bcc41a73a2c` | L |
| Looped Transformer runtime (`qwen4_exp_looped.py`) / minigun32 | MISSING | donor `8384a5d5b1e`, `1e281be60db` | L |
| FP8 wide-verify head pieces / HC FP8-TC prefill | MISSING | Penny #200, Lesilva 0006 | M |

## Launcher comparison
| Aspect | T1 (prod) | U1 runs (12-04/12-05) |
|---|---|---|
| Host launcher | `container/run-fast.sh` (`SPEEDY_ENGINE=speedy-wt/A05`) | the same `run-fast.sh` with `SPEEDY_ENGINE=speedy-wt/U1-sm120` (T2 alternative: `container/run-t2-probe.sh`, raw `launch_server`) |
| In-container launcher | `/opt/sglang/serve-fast.sh wa` from the engine mount | the same; `serve-fast.sh` is **byte-identical** A05 vs U1 (`git diff` is empty) |
| Image | `localhost/speedy-sglang-base:latest` (d5f6d1cc) | `localhost/speedy-nightly-base:47c790c8` (different torch/FlashInfer stack) |
| Extra CLI | none | `--mem-fraction-static 0.91`. It **conflicts** with serve-fast `WA_MEM_FRACTION=0.96` (duplicate override, R01) |
| SGLANG_* env (116 vars) | identical except cache paths (`SGLANG_QSA_CAKE_PATH`, `SGLANG_OEA_CTL_FILE`) | same |
| Notable shared env | `LAB_KV_DTYPE=nvfp4`, `LAB_DRAFT_KV_DTYPE=fp8_e4m3`, `SGLANG_QSA_NVFP4_DECODE=cake`, `SGLANG_QSA_NVFP4_SCRATCH=bf16`, `SGLANG_DONOR_SM120_SWIGLU=1`, `SGLANG_FLASHINFER_MOE_FUSED_FINALIZE=0`, `SGLANG_RND_PLE_META=1`; serve-fast `wa` defaults `SGLANG_MOE_PRUNE_SINGLETON_TAU=0.08`, `SGLANG_GDN_QKVZ_NVFP4=1`, `SGLANG_HC_MIX2_FP8=1` (all lossy) | same |
| Donor v3 launcher | — | `6398fe0a08c` serve-fast with editions (normal/super/hyper/hyperpro/hyperloop). `normal` sets prune=off and GDN-NVFP4=off. That gives an exact profile, which T1/U1 `wa` lacks |

**Recommendation for u2/next:** first port the exact `normal` edition switches (donor 37afa37/6398fe0, launcher part only). Pin one `--mem-fraction-static` source. Rebuild on the nightly image and capture a server log before any A/B. Without the log, a `ConnectionRefused` 0/48 run cannot be diagnosed.
