# U2-36 Byte ledger: KV capacity vs runtime headroom (Arm B, 2026-12-11)

Status: living ledger from retained OOM/smoke evidence. Family: `QFN-U2-MEMACCT`.
One GPU, one engine at a time; every row is a boot or an isolated 32K probe on
`speedy-prod` (port 30000), profile: TP1, page 64, `mem_fraction_static=0.92`,
display/runtime reserve 0, NVFP4 target KV, FP8 draft KV, stock FlashInfer MoE
(`SGLANG_SM120_LOWM_MOE=0`), `SGLANG_MTP_EMBED_TABLE=0`.

## 1. Fixed per-boot ledger (measured, 1.18M probe)

| Item | Bytes | Source |
|---|---|---|
| Target NVFP4 KV K | 3.80 GB | server.log "KV Cache is allocated ... K size: 3.80 GB" |
| Target NVFP4 KV V | 3.80 GB | same line, "V size: 3.80 GB" |
| Draft FP8 KV K | 0.56 GB | server.log draft KV line |
| Draft FP8 KV V | 0.56 GB | same |
| Weights (direct read) | 95.13 GiB checkpoint read; ~27 GiB resident after FP4 pack | "Weight direct read: read 95.1259 GiB" |
| PLE pinned host table | 23.84 GiB host (mlock failed, mmap fallback) | "mlock of a 23.84 GiB pinned host buffer ... failed" |
| Post-pool device free | 3.54 GB | "Memory pool end. avail mem=3.54 GB" |
| CUDA graph private pools | 128.30 MiB | OOM messages "allocated in private pools" |

KV byte price (from config, matches sizes): 12 layers × 2 (K,V) × 2 heads ×
(256/2 + 256/16) B = **6,912 B/token** target; 1.18M tokens → 8.156e9 B = **7.596 GiB** ≈ 3.80+3.80 (SGLang prints GiB labelled "GB"; all "GB" in this ledger are GiB). Correction per owner review 2026-12-11.
~~Draft FP8: 1.18M × (128+16)/16 × 2 ≈ 1.12 GB~~ (formula wrong: gives 21 MB). Derived from live tensors: 0.56 GiB per K/V over 1,179,968 tokens = **~509 B/token per K or V, ~1,019 B/token draft total**. Use live tensor sizes, not this formula, to size pools.

## 2. Runtime activation demand (32K, chunked)

Per-chunk activations scale with `FLASH_NEXT_CHUNK`. Measured at 32K prompt:

| Chunk | Largest single alloc | Site |
|---|---|---|
| 8192 | 160 MiB | PLE `F.silu(conv_output)` (qwen4_exp.py) |
| 4096 | 80 MiB | same site; then `gated_value + conv_output` (qwen4_exp.py:2189) |
| 4096 + in-place SiLU (`c883073484e8`) | 80 MiB | moved past SiLU to the add at :2189 |

The chain per PLE layer (non-fused verify path) holds `gated_value`,
`gated_value_normed`, `conv_output`, `output` (~80 MiB each at chunk 4096,
32K tokens) with overlapping lifetimes; the fused verify path avoids some.
A boot-time 384 MiB `FlashInferAttnBackend.workspace_buffer` also appears when
the adaptive controller builds a fresh target backend during graph init
(`attention_backend_setup.py`), on top of cold-cache JIT module loads.

## 3. Failure ladder (one factor per row)

| Cap | Chunk | Code | Failure | Free | Reserved-unallocated |
|---|---|---|---|---|---|
| 1.20M | 8192 | b54 | causal_conv1d 118 MiB | 105.69 MiB | — |
| 1.19M | 8192 | b54 | GDN v_out 72 MiB | 25.69 MiB | — |
| 1.18M | 8192 | b54 | initial_state new_empty 280 MiB | 27.69 MiB | — |
| 1.14M | 8192 | b54 | DeltaRule workspace 36 MiB | 5.69 MiB | 145.36 MiB |
| 1.09M | 8192 | b54 | PLE F.silu 160 MiB | 63.69 MiB | 161.54 MiB |
| 1.20M | 4096 | b54 | PLE F.silu 80 MiB | 67.69 MiB | 145.39 MiB |
| 1.18M | 4096 | b54 | PLE F.silu 80 MiB | 49.69 MiB | 173.55 MiB |
| 1.18M | 4096 | c88 (in-place SiLU), cold JIT | graph-init workspace 384 MiB | 25.62 MiB | — |
| 1.18M | 4096 | c88, warm JIT | gated_value+conv_output 80 MiB | 51.62 MiB | 173.55 MiB |
| 1.04M | 4096 | c88 | pending | | |

## 4. Reading

1. **KV capacity is not the only term.** Every failure has 128–174 MiB
   reserved-but-unallocated plus 3.5–4.8 GB post-pool free at boot; the fatal
   requests are 36–384 MiB *contiguous* allocations late in JIT/graph/first-prefill
   lifetimes. `empty_cache()` returned only 24 MiB once, proving fragmentation
   slack, not reclaimable capacity.
2. **Chunk size is a real lever:** 8192→4096 halved the PLE activation exactly
   (160→80 MiB) and moved failures later.
3. **In-place activation reuse works:** `c883073484e8` removed the SiLU copy;
   the next chain alloc moved to the following add.
4. **Cold JIT cache costs boot headroom:** the first `c88` boot died at graph
   init (384 MiB workspace) because lazy nvcc module loads consumed slack; the
   warm-cache retry passed graph init. Boot order matters at the margin.
5. **Binding constraint for 32K qualification:** contiguous free memory at the
   first long prefill must cover max(single late alloc) + fragmentation slack.
   At 1.18M/chunk4096/c88 that is ~80 MiB + ~170 MiB slack > ~50 MiB observed.
   1.04M frees ~0.9 GB (140K × 6,912 B) and is the current probe.

## 5. Next proofs

- 1.04M/c88/4096 isolated 32K smoke: **passed** — and the full fail-closed
  C1/C4 ×3 qualified; see §6 for the ladder.
- If it passes: fail-closed C1/C4 ×3 at 1.04M, then re-raise the cap in 40K
  steps (1.08M, 1.12M, 1.16M, 1.18M) with the same smoke gate to find the
  largest qualifying cap — one factor per boot.
- Candidate root fixes (separate families, not mixed into qualification):
  in-place `gated_value + conv_output` (same class as c88), workspace
  preallocation before graph capture, and the post-capture VMM KV backing
  (`SGLANG_ENABLE_POST_CAPTURE_KV_SIZING`) which sizes KV from post-graph free
  memory instead of a fixed cap.

## 6. Cap-ladder results (2026-12-11, code `c883073484e8`, chunk 4096, MTP embed off)

| Cap | Boot | KV NVFP4 K+V | 32K smoke | C1/C4 ×3 | Evidence |
|---:|---|---|---|---|---|
| 1.04M | ok | 3.35+3.35 GB, 4.68 GB post-pool free | PASS (4.5 s) | **PASS qualified** 144/144 per level: C1 agg 240.5 med (239.7–241.9), C4 agg 455.7 med (417.2–488.2); decode med C1 295.1 / C4 145.8; TTFT p50 176.4/194.4 ms — lower-cap control | `bench/runs/2026-12-11-2026-12-11-u2-arm-b-c88-1040m-chunk4096-silu-inplace-c1-c4-r3/` |
| 1.08M | ok (~9 min warm) | 3.48+3.48 GB | PASS (2.68 s, 31,993 prompt tokens) | — | `bench/runs/2026-12-11-u2-arm-b-1080m-chunk4096-32k-smoke/`, `run-c883073484e8-20261211T004549Z` |
| 1.12M | ok | 3.61+3.61 GB | PASS (2.67 s) | — | `bench/runs/2026-12-11-u2-arm-b-1120m-chunk4096-32k-smoke/`, `run-c883073484e8-20261211T005126Z` |
| 1.16M | ok (restore boot) | 3.73+3.73 GB | PASS (5.21 s restore; 5.23 s probe) | **PASS qualified** 144/144 per level: **C1 agg 242.5 med (242.1–243.0), C4 agg 499.5 med (498.4–504.5)**; decode med C1 295.9 / C4 147.8; TTFT p50 173.7/193.2 ms — **Arm B qualification cap** | `bench/runs/2026-12-11-2026-12-11-u2-arm-b-c88-1160m-chunk4096-silu-inplace-c1-c4-r3/`, `run-c883073484e8-20261211T010237Z` |
| 1.18M | re-probe **FAIL** (deterministic: 80 MiB @ 51.62 MiB free at qwen4_exp.py:2189, byte-identical signature to the prior attempt) | 3.80+3.80 GB allocated | HTTP 500 after 7.6 s | — | `bench/runs/2026-12-11-u2-arm-b-1180m-reprobe-chunk4096-32k-smoke/`, `run-c883073484e8-20261211T005918Z` |
| 1.18M on `cef507d17cb` (U2-37d) | ok (warm retry; cold boot failed 384 MiB FlashInfer workspace) | 3.80+3.80 GiB | **FAIL**: 34 MiB @ 27.62 MiB free at `qsa/kernel.py:241` (QSA indexer prefill expand); 37d removed the PLE site, ceiling moved | — | `bench/runs/2026-12-11-u2-37d-1180m-32k-smoke/`, `run-cef507d17cbb-20261211T024123Z`. **Ladder closed per owner review: headroom (~160 MiB reserved + 130 MiB graph pool at 0.92/reserve 0) is the limit, not one site. Qualified cap stays 1.16M.** |

Reading: the ladder re-qualifies the binding constraint empirically — each 40K
step adds ~0.28 GB KV price and the 1.08M/1.12M/1.16M smokes all pass where
1.18M dies with a byte-identical signature (80 MiB request, 51.62 MiB free) at
the `gated_value + conv_output` allocation. **The 1.18M failure is a hard
ceiling under the current allocation pattern, not fragmentation noise** (two
independent boots, same free-MiB number). **Ladder complete: Arm B
qualification cap = 1.16M** (KV 3.73+3.73 GB NVFP4), +120K tokens over the
1.04M control; the 1.16M ×3 is also faster than the 1.04M control (C1 242.5
vs 240.5, C4 499.5 vs 455.7). The ceiling breaks only through U2-37d
(in-place add removes the 80 MiB allocation) or the other listed root fixes.
The 1.04M full qualification is the first valid Arm B speed result and stays
below the 300/710 bar (C1 ≈65%, C4 ≈59–69% of the Hyperboost reference), so
the cap ladder is a KV-capacity question only; the speed gap is
decode/batching-side and routes through U2-37 (Arms C/D/E). At ladder end, the
largest smoke-passing cap receives the same fail-closed C1/C4 ×3; if only
1.04M qualifies at ×3, it remains the qualification cap per the owner's
≈1M fallback.
