# Speedy integration results (2026-12-10)

## Status

**In progress — P1a complete; Arm B GPU qualification PASSED at the 1.16M cap (48/48 ×3 warm, 2026-12-11; C1 242.5 / C4 499.5 agg med).** No Hyperboost/Wide Verify/Grouped QSA/Penny packing change has been enabled yet. The serving path remains stock FlashInfer MoE with custom low-M MoE disabled. Arm B remains below the 300/710 bar (C1 ≈66%, C4 ≈70% of reference); the cap ceiling (1.18M hard fail) routes to U2-37d and the Arm C–E ports.

## Identity and invariants

- Engine under qualification: `b54ab2ad8b6d` (`/srv/community-repos/speedy-wt/U2-u31c`).
- Model: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`.
- Runtime profile: NVFP4 target KV, FP8 draft KV, page 64, TP1, port 30000, container `speedy-prod`, 3600-second boot budget. The 1.4M/1.3M startup caps failed; 1.2M at chunk 8192 and 1.2M through 1.09M exposed runtime allocator pressure. The corrected chunk-4096 experiment next tests 1.18M, only 20K below 1.2M.
- Owner qualification override: `SPEEDY_WA_MEM_FRACTION=0.92`, `SPEEDY_DISPLAY_RESERVE_GB=0`.
- Custom paths: `SGLANG_SM120_LOWM_MOE=0`, persistent MoE `0`, v3 MoE `0`, donor SM120 SwiGLU `0`, HC MIX2 `0`.
- Admin API key remains environment-only. No secret values are recorded here.
- Landing for launcher forwarding, tests and P1a audit: `f4fbd73106` on `origin/main`, with explicit paths:
  - `container/run-u2.sh`
  - `tests/test_run_u2.py`
  - `docs/u2/reports/U2-P1a-kernel-audit-2026-12-10.md`
- CPU gates: launcher unittest **9/9 PASS**, `bash -n` PASS, `git diff --check` PASS.

## Primary reference

Hyperburst's published 2026-10-27 `flash-next-fast normal` BetterBench 0.6.0 result is the measurement bar: **C1 369.9 tok/s**, **C4 710.2 tok/s aggregate**, TTFT p50 101 ms, 32K prefill 12,796 tok/s. It used public token maps, stock checkpoint MTP head, `CONC=4`, greedy generation and screen off. The source notes disclose that complete raw run files for this comparison were not published. No immutable local Hyperboost image digest has yet been recovered, so a reproduced Arm A remains unclaimed.

## P1a deduplication result

See `docs/u2/reports/U2-P1a-kernel-audit-2026-12-10.md`.

- Wide Verify dense FP8 (`226930aa9de` / `1e968ca96f1`) is absent for 17–128 rows; this is the Arm C candidate.
- The grouped-QSA kernel is already present in B54 through upstream `49b9657aba9`, but declines the active page-64/SM120 shape. `0e0db602754f` is a two-condition dispatch allow, not a new kernel; this is the Arm D candidate.
- Fused GDN verify is active and is not interchangeable with Wide Verify.
- Stock FlashInfer MoE remains active. Hyperboost low-M/v3/persistent MoE changes are excluded by the profile and are not eligible after U2-31c exactness failure.
- Penny 3.2.1 scale packing is missing and requires the complete paired loader, codec, selector and FlashInfer patch. It remains Arm E only.
- Basalt DMTP is a native C++ pack/scheduler cascade (MTP T1 then DFlash2 T2–T7), not a simultaneous Combo-Drafter. It hard-rejects Flash-Next and no compatible Flash-Next DMTP/DFlash2 checkpoint was found. No prototype is justified.

## A/B status

| Arm | Definition | Status | Result |
|---|---|---|---|
| A | Published/reproduced Hyperboost normal | Documentation recovered; local immutable reproduction not established | Reference 369.9 C1 / 710.2 C4 |
| B | B54 Speedy stock, all existing functions | In-place PLE SiLU (`c883073484e8`); **1.16M/chunk-4096/MTP-embed-off = qualification cap** | **Valid 144/144 ×3 warm:** C1 agg 242.5 med (242.1–243.0), C4 agg 499.5 med (498.4–504.5); 1.04M control 240.5/455.7; 1.18M hard ceiling (U2-37d next) |
| C | B + only missing Wide Verify | Not ported | Pending valid B profile and exact rows |
| D | C + only Grouped-QSA dispatch missing on page 64 / SM120 | Not ported | Pending C and graph/dispatch proof |
| E | D + Penny 3.2.1 scale packing | Not ported | Pending compatibility and exactness gates |

## Arm B runtime-memory finding

The 1.2M-token B54 engine became healthy and answered an inference smoke. The first BetterBench C1/C4 ×3 attempt is **invalid**: the scheduler crashed during the ~8K prefill phase, before the concurrency sweep. `torch.empty_like(x)` in the GDN causal convolution required 118 MiB while only 105.69 MiB remained. C1 and C4 each recorded `0/48`; repeats 2 and 3 found no server. BetterBench exited zero on request failures, and the wrapper incorrectly marked the run qualified. Raw evidence is retained in `bench/runs/2026-12-10-u2-arm-b-b54-stock-c1-c4-32k-r3/` and `/srv/llm-cache/speedy/u2-logs/run-b54ab2ad8b6d-20261210T214748Z/`.

A fail-closed harness change rejects missing levels, incomplete request counts, and zero aggregate throughput. The 1.19M retry also failed before concurrency: after single-stream and part of the 2K/8K prefill work, FlashInfer GDN `gdn_prefill_qkv_prepare_fwd` requested a 72 MiB `v_out` with only 25.69 MiB free. That run is retained in `bench/runs/2026-12-10-u2-arm-b-b54-stock-119m-c1-c4-32k-r3/`; C1/C4 remained `0/48`. At 1.18M, JIT-compiled kernels consumed the initial headroom and the FlashInfer GDN extension path requested 280 MiB for `initial_state_fi.new_empty` with only 27.69 MiB free. Evidence is retained in `bench/runs/2026-12-10-u2-arm-b-b54-stock-118m-c1-c4-32k-r3/`. At 1.14M, the allocation point moved farther into the same GDN prefill path, but its lazy DeltaRule workspace still requested 36 MiB with only 5.69 MiB device-visible free while PyTorch held 145.36 MiB reserved but unallocated. Evidence is retained in `bench/runs/2026-12-10-u2-arm-b-b54-stock-114m-c1-c4-32k-r3/`. The 1.09M probe retained 0.92 memory fraction, reserve 0, NVFP4 target KV, FP8 draft KV, stock FlashInfer MoE, and `SGLANG_MTP_EMBED_TABLE=0`. At 1.09M the benchmark advanced through 2K, 8K and 16K prefill, then failed in the PLE short-convolution path: `F.silu` requested 160 MiB with 63.69 MiB device-visible free and 161.54 MiB reserved but unallocated. Evidence is retained in `bench/runs/2026-12-10-u2-arm-b-b54-stock-109m-c1-c4-32k-r3/`. An interrupted 1.04M run is not evidence and is superseded. The corrected one-factor probe returns to the largest 1.2M pool and changes only `FLASH_NEXT_CHUNK` from 8192 to 4096. The isolated 32K request reduced the failing fused short-conv allocation from 160 MiB to 80 MiB, but it still found only 67.69 MiB free; an authenticated `empty_cache()` returned only 24 MiB and the repeat again failed at 80 MiB with 71.69 MiB free. This confirms allocator fragmentation/slack, not insufficient total KV capacity. The next probe keeps chunk 4096 and reduces the cap by only 20K to 1.18M, enough to add roughly 160 MiB without approaching the prior 1.0M descent. That probe also failed at the same PLE short-convolution site: `F.silu` requested 80 MiB with 49.69 MiB free and 173.55 MiB reserved but unallocated (`/srv/llm-cache/speedy/u2-logs/run-b54ab2ad8b6d-20261210T225730Z/`, retained in `bench/runs/2026-12-11-u2-arm-b-1180m-chunk4096-32k-smoke/`). The root cause is the second full activation copy: the fused varlen short-conv result is passed through a non-in-place SiLU. Commit `c883073484e8` (`u2/u31c`, CPU test 7/7 PASS, independent review PASS/PASS) runs `F.silu(conv_output, inplace=True)`, which reuses the convolution buffer and removes the 80 MiB allocation entirely; the exactness test asserts zero-tolerance equality plus pointer reuse. The first `c883073484e8` boot (1.18M, chunk 4096) paid the full cold-cache FlashInfer JIT cost for the new SHA (~40 min of nvcc, `fused_moe_120_u2_vt` and friends) and then died at 00:54:58 during draft-worker CUDA-graph init: `FlashInferAttnBackend.workspace_buffer` requested 384 MiB with only 25.62 MiB free (`/srv/llm-cache/speedy/u2-logs/run-c883073484e8-20261210T230619Z/`, `init_cuda_graphs` → `build_adaptive_runtime_state` → `attention_backend_setup.py`). The in-place SiLU removed the runtime 80 MiB PLE failure as designed; this is a separate boot-time failure caused by cold-cache lazy JIT/module loading consuming headroom before graph capture. The JIT cache for this SHA is now fully built (all `.so` present), so the retry is the same code and profile with only the cache state changed: boot `c883073484e8` at 1.18M/chunk-4096, expect graph init to match the warm-cache b54 boots, then isolated 32K smoke, then fail-closed C1/C4 ×3. The warm-cache retry (`run-c883073484e8-20261211T000624Z`) passed graph init and reached serving, confirming the cold-cache JIT headroom consumption as that blocker's cause. The isolated 32K smoke then failed one allocation later, in the PLE activation chain: `output = gated_value + conv_output` (qwen4_exp.py:2189) requested 80 MiB with 51.62 MiB free while PyTorch held 93.82 GiB allocated. The in-place SiLU removed its own 80 MiB copy as designed; the remaining chain (gated_value, gated_value_normed, conv_output, output) still needs contiguous headroom at 1.18M that the pool does not leave. Per the owner's fallback (≈1M tokens is acceptable for qualification), the next single-factor probe keeps code `c883073484e8` and chunk 4096 and lowers only the cap to 1.04M, freeing roughly 0.9 GB (140K tokens × ~6.9 KiB) for the activation chain. That probe **passed**: the 1.04M boot allocated NVFP4 KV K/V 3.35+3.35 GB with 4.68 GB post-pool free, and the isolated 32K request returned HTTP 200 in 4.5 s (31,993 prompt tokens, `finish_reason=stop`; `bench/runs/2026-12-11-u2-arm-b-1040m-chunk4096-silu-inplace-32k-smoke/`). This confirms the 1.18M failures were contiguous-headroom exhaustion in the PLE activation chain, not a code defect. The fail-closed warm C1/C4 ×3 qualification is now running on this boot; after it, the cap can be re-raised in 40K steps (1.08M/1.12M/1.16M/1.18M) with the same 32K smoke as the gate. The full byte ledger is `docs/u2/reports/U2-36-memory-ledger-2026-12-11.md`. Do not claim an Arm B speed result until C1/C4 complete 48/48 in all three repeats.

## Arm B first valid speed result (2026-12-11)

**Final qualification: 1.16M cap** (largest demonstrated NVFP4 KV). Run `2026-12-11-u2-arm-b-c88-1160m-chunk4096-silu-inplace-c1-c4-r3`, wrapper `tools/bench-run.sh` fail-closed, status **qualified** (all levels present, 48/48 per level per repeat, non-zero throughput). Pooled across three repeats: **C1 144/144, aggregate 242.1/242.5/243.0 (med 242.5), decode med 295.9, TTFT p50 173.7 ms; C4 144/144, aggregate 498.4/499.5/504.5 (med 499.5), decode med 147.8, TTFT p50 193.2 ms.** Prefill (24 samples/depth): 2K med 8,543; 8K med 12,282; 16K med 10,731; 32K med 9,253; 64K med 8,491 tok/s. The earlier 1.04M run (`...1040m-chunk4096-silu-inplace-c1-c4-r3`, C1 med 240.5 / C4 med 455.7) remains valid as the lower-cap control; 1.16M is both faster and larger, so it supersedes it as the Arm B qualification cap. Cap ladder result: 1.08M/1.12M/1.16M smokes pass; **1.18M is a hard ceiling** (deterministic 80 MiB @ 51.62 MiB free at `qwen4_exp.py:2189`, two independent boots); breaking it requires U2-37d (in-place add) or the other ledgered root fixes.

Run `2026-12-11-u2-arm-b-c88-1040m-chunk4096-silu-inplace-c1-c4-r3`, wrapper `tools/bench-run.sh` fail-closed, status **qualified** (all levels present, 48/48 per level per repeat, non-zero throughput). Pooling all three repeats: C1 144/144 (aggregate min/med/max 239.7/240.5/241.9), C4 144/144 (417.2/455.7/488.2). The committed `summary.md` of this run used the old single-repeat convention (last repeat only); `tools/bench-run.sh` now pools all repeats into min/med/max and was verified against this run's raw files and a mock-mode rerun. Identity: engine `c883073484e8ba2d85ace97de49c872dff2febbd` (`/srv/community-repos/speedy-wt/U2-u31c`), image `localhost/speedy-nightly-base:47c790c8` (`sha256:1568069e…`), checkpoint `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6…`, 127 SGLANG_* vars, cache state **warm**, port 30000, container `speedy-prod`. Profile: 1.04M cap, chunk 4096, NVFP4 target KV, FP8 draft KV, `SGLANG_MTP_EMBED_TABLE=0`, `SGLANG_SM120_LOWM_MOE=0`, mem fraction 0.92, reserve 0.

| Level | OK | Aggregate tok/s (r1/r2/r3) | Median | Decode med tok/s | TTFT p50 ms |
|---:|---:|---|---:|---:|---:|
| C1 | 48/48 ×3 | 240.5 / 239.7 / 241.9 | 240.5 | 295.1 | 176.4 |
| C4 | 48/48 ×3 | 417.2 / 455.7 / 488.2 | 455.7 | 145.8 | 194.4 |

Prefill (8 samples/depth): 2K 4,214–7,970; 8K 8,684–12,797; 16K 13,348–13,683; 32K med 12,092 tok/s — 32K prefill is near parity with the Hyperboost reference (12,796).

Against the bar (C1 >300, C4 710; Hyperboost reference 369.9/710.2): **C1 ≈65%, C4 ≈59–69% of reference.** C1 aggregate is very repeat-stable (±1%), C4 varies 417→488 across repeats. The gap is decode/batching-side, not prefill. Next levers in order: cap re-raise for the largest qualifying KV (1.08→1.18M, 32K smoke gate each step), then Arm C (Wide Verify 17–128), Arm D (page-64/SM120 QSA allow), Arm E (Penny scale packing), and the optional in-place `gated_value + conv_output` fix (qwen4_exp.py:2189) as a separate family commit to lift the activation-chain ceiling.

## Rollback

- Keep the stock B54 engine and stock FlashInfer MoE path.
- Keep custom low-M, persistent and v3 MoE disabled.
- Revert any future one-factor port by removing its launcher flag/commit while retaining NVFP4 KV and the largest explicit cap proven through boot and workload.
- Do not restore a display reserve or lower the fraction without an owner-authorized, measured qualification result.
