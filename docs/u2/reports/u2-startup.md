# U2 startup-time port inventory (read-only, 2026-12-05)

Target: `u2/next` = upstream/main `2b71d22d6a0`. Git refs only; worktree U2 not touched.
Presence check = `git grep` on `u2/next` (env names, symbols). **None of the startup items below are in u2/next.**
Seconds are donor/commit claims (Qwen3.8-Flash-Next, 1x RTX PRO 6000) unless noted; not re-measured.

## 1. Baseline (what we actually measured)

| Source | Value | Notes |
|---|---|---|
| `docs/architecture-2026-12.md:49` | startup-to-ready **281 s** (rc2); **46 min** with JIT storm; target < 240 s warm | only rollup number in repo |
| `docs/perf-2026-11-21/00-SOURCE-INVENTORY.md:77` | donor ledger `startup_s` median **293 s**, max 393 s (47 rows) | historical, source path unreachable |
| `bench/runs/*` (T1 `2026-12-05-ref-t1-exact`, A05 `hb-ref-a05`, U1 `u1-sm120-*`) | **no boot timing** | `master.log` starts at bench START; server logs (`Load weight end`, `Capture cuda graph end`) not archived |

**Gap:** there is no per-phase breakdown for T1/A05/U1. Before ranking empirically, archive the server log per run and add
`tools/bench-run.sh` extraction of: process start → weights loaded (target) → draft loaded → KV alloc → graph capture end → ready → warmup done.
The donor's `SGLANG_FRONT_TIMING` marks (b3048f4) give exactly these marks.

Phase costs implied by commit claims (Flash-Next, same model): draft MTP load over 206 shards ~56 s; MTP fc_embed_table ~15 s;
CSF scale decode 18-21 s; GDN CuTe DSL recompiles 2-3 s/process (+10 WY recovery kernels); sglang JIT 13-17 s first start;
FlashInfer autotune profiling (unquantified, several s); PLE table alloc 1.9 s; GC passes ~1.5 s/process.
Sum of the itemised, portable savings ≈ **90-110 s of ~280 s**.

## 2. Ranked port list (biggest exact saving first)

Exact = no output change (bit-identical weights/tokens per donor evidence). Effort S < 1 day, M 1-3 days, L > 3 days.

| # | Item | Source SHA | Claimed saving | Exact? | In 2b71d22? | Effort | Depends on |
|---|---|---|---|---|---|---|---|
| 1 | **MTP draft reads only shards holding its weights** — header-based (Penny, authoritative headers; fixes index-staleness bug) vs index-based `SGLANG_STARTUP_WEIGHT_SHARD_FILTER` (A05) / `SGLANG_MTP_INDEX_PLAN` (HB) | Penny `47377f1` (PR #187); A05 `8e56f28958d`; HB `b3048f4361e` | **~50 s** (206 → 3 shards, ~56 s walk) | yes | no | S | none. Prefer Penny `47377f1` (header-authoritative); one implementation only |
| 2 | **CSF NVFP4 scale numpy fast decode** `SGLANG_STARTUP_CSF_FAST_DECODE` | `9b785a3ba22` (A05/U1/T1) | **~12-14 s** (17.9-21.3 s → ~1/3) | yes (byte-identical scales, same validation) | no (CSF loader itself is not in u2) | S once CSF loader exists | CSF-compressed expert loader `6241d132d92` (needed anyway for the checkpoint) |
| 3 | **MTP fc_embed_table disk cache** `SGLANG_STARTUP_MTP_EMBED_TABLE_CACHE` (+HB one-batch build `SGLANG_MTP_EMBED_TABLE_BATCH`) | `5ed0c788ff0`; HB `b3048f4` | **~15 s** warm (cold unchanged; batch build lowers cold) | yes (reload only after bit-exact sample check) | no | S | qwen4_exp MTP model port |
| 4 | **JIT prewarm during weight load** (generic providers, side thread) | upstream PR **#55420** (+#55426 activation/EAGLE tree, #55429, #55464) — **open, not merged** | upstream GLM-5.3: −58 s launch→ready cold cache; on our host mostly cold-cache only (13-17 s sglang JIT) | yes (same modules) | no (open PRs) | M (provider per family; fix reviewer bug: set device in worker threads) | none; wait for merge if possible, else cherry-pick 4df5ba4 |
| 5 | **Persistent JIT/AOT caches as launcher contract**: mount `SGLANG_JIT_CACHE_DIR`, FlashInfer, Triton, `CUTE_DSL_CACHE_DIR`, inductor caches on persistent volume; `SGLANG_CUTE_DSL_PERSIST`; Python bytecode cache | HB `b3048f4`, `3affa62c677`; HB README (13-17 s first start) | **46 min → 0** worst case (JIT storm); 13-17 s per cold container | yes | partial (upstream caches exist; mounts are ours) | S (profile/launcher) | none — do first, it prevents the storm |
| 6 | **GDN CuTe DSL on-disk object cache** `SGLANG_GDN_AOT=1` + `CUTE_DSL_CACHE_DIR` (DSL kernels + 10 WY recovery kernels + prefill) | HB `7fc255d6592`, `478bac3c716`; T1 port `6c0ed8d1bdc` (WY output-only, Family `QFN-T1-HBV3-GDN-AOT`) | **2-3 s/process** (+WY kernels) | yes (atomic store, fallback compile) | no | S (take T1 `6c0ed8d1bdc`) | flashinfer-overlay GDN DSL kernels present in U2 |
| 7 | **FlashInfer autotune replay** `SGLANG_STARTUP_AUTOTUNE_REPLAY` (skip profiling on warm start when tactic cache metadata matches) | `0ca6f4b9c79` (QFN-0146) | several s (unquantified); grows with graph bs count | yes if cache matches (same tactics) | no | S | FlashInfer autotuner tactic cache file |
| 8 | **MoE bulk load / expert map index / staged pinned H2D / O_DIRECT reads / readahead** (`SGLANG_MOE_BULK_LOAD`, `SGLANG_EXPERT_MAP_INDEX`, `SGLANG_MOE_STAGED_H2D`, `SGLANG_WEIGHT_DIRECT_READ`, `SGLANG_WEIGHT_READAHEAD*`, bulk plan cache, header scratch) | HB `b3048f4`, `1e281be60db` (`moe_bulk_loader.py`, loader.py +408) | target-load phase; donor cold A/B "unchanged checksums", seconds not itemised (est. 10-30 s on 206 shards) | yes (per-tensor checksums) | no | L (≈1.1k lines weight_utils + loader) | CSF loader; conflicts with #9 — pick one loader stack |
| 9 | **Penny FastSafetensors target load + expert-name index + buffer release + CPU reader for RAM-PLE shards** | Penny PRs #188, #189 (`3be41828588`), #190 on `pennyroyal-main-sm120-final` | not itemised in RELEASE notes ("faster startup") | yes | fastsafetensors base loader yes (`LoadFormat.FASTSAFETENSORS`); #188-190 no | M | alternative to #8; needs GDS-less fastsafetensors 0.5 in image |
| 10 | **PLE early read into memfd during front + chunked populate/register; async PLE host alloc; anon mapping; copy threads** (`SGLANG_PLE_EARLY_READ`, `_HOST_ALLOC_ASYNC`, `_HOST_ALLOC=anon`, `_COPY_THREADS`) | HB `b3048f4`, `1e281be60db` (`ple_early*.py`) | overlaps ~48 GiB PLE read with imports; ~1.5-4 s main-thread stalls removed; total several s-tens of s | yes | no | M-L | PLE offload port (A05 `98b602acf03`, `316d3a7db1b`) |
| 11 | **PLE pinned table with THP** `SGLANG_OPT_PLE_PINNED_HUGEPAGE` | `99bbd202a78` (upstream PR #51065, open) | alloc 1.87 → 0.73 s (+ 16 GiB less host RAM; big gather win at runtime) | yes (bitwise) | no | S | PLE offload port |
| 12 | **GC control**: freeze at target load, off during imports, one GC pass for all graph captures (`SGLANG_LOAD_GC_FREEZE`, `SGLANG_IMPORT_GC_OFF`, `SGLANG_GRAPH_GC_COLLECT=once`) | HB `b3048f4`, `serve-fast.sh:528` | ~1.5 s/process + per-bs GC in capture (est. 2-5 s with 8+ graphs) | yes | no | S | none |
| 13 | **HiCache prepin before/async/late register** (P9) | HB `0b39ed381b0`, `2540b028da0`, `b3048f4` | removes serial pin of host pool (multi-s for 100+ GiB) | yes | no | M | only if HiCache used in test profile |
| 14 | **NVFP4 block-scale swizzle on GPU** `SGLANG_SWIZZLE_ON_DEVICE` | HB `b3048f4` | CPU swizzle phase of load (est. few s) | yes | no | S-M | NVFP4 ModelOpt loader |
| 15 | **CUDA graph bs set = 1..CONC only** (`WA_GRAPH_BS`), lazy capture | HB `serve-fast.sh:386-409`; our runs `hb-c1-c4-graph124`, `lazy64` | capture time ∝ #bs (target+draft); upstream default captures ~36+ sizes | yes (graph vs eager identical) | flag exists upstream (`--cuda-graph-bs`) | S (profile only) | none; never pick to create artificial bottleneck — set to served max CONC |
| 16 | **GDN prefill warmup both variants** `SGLANG_GDN_PREFILL_WARM` | HB `94089118b51` | *adds* boot time; removes first-request JIT stall | yes | no | S | #6 (with AOT cache it is cheap) |
| 17 | MoE shared-input clone gating | T1 `643e21d998f` | runtime only, **not startup** | yes | no | — | listed because requested; ignore for boot |

## 3. Recommended order for U2

1. #5 cache mounts + #15 graph bs (profile-only, zero code risk).
2. #1 Penny header shard filter, #3 embed-table cache, #2 CSF fast decode, #6 GDN AOT (T1 port), #7 autotune replay, #12 GC — all S, exact, together ~80-90 s.
3. Instrument boot phases (FRONT_TIMING marks) and record a real T1/U2 breakdown before #8/#9/#10 (pick one loader stack; L effort).
4. #4 upstream JIT prewarm: track #55420 stack; take on merge.

Families: no existing `QFN-*` family for #1-3,#7 in U2 except A05 QFN-0145/0146/0147 (architecture-2026-12.md:185); T1 has `QFN-T1-HBV3-GDN-AOT`.
