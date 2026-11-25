# SM120 kernel test / profile status (2026-11-25)

Status legend: **PROFILED** = dedicated timing + route/numerics evidence;
**TESTED** = exercised in an engine benchmark but no dedicated kernel trace;
**BUILT** = compiled/JIT-visible only; **OPEN** = not yet validated.

`ncu`/`nsys` are not installed. Where a route proof is needed we use CUDA
events, `torch.profiler` and `cuobjdump -sass` on JIT `.so` files instead.
Static SASS proves the compiler emitted an instruction, **not** that it ran
for a measured shape; route classification in the profile JSON is
presence-based, and the old `instructions` field counted three `/*...*/`
markers per instruction (3× too high — true counts: moe_swiglu 2968,
qsa_mqa_decode 736, moe_route 1864). All counts are static fatbin aggregates.

| Kernel / path | Status | Evidence | Remaining |
|---|---|---|---|
| Dense NVFP4 `mm_fp4:b12x` prefill GEMM | **PROFILED (numerics partial)** | `phase-a-report.md`, `/srv/llm-cache/qwen38-flashnext/phase-a/results-20261125-corrected.json`; M=1…8192 sweep, 3 backends, graph replay, exact FlashInfer `.so` at `~/.cache/flashinfer/0.6.17/120f/cached_ops/fp4_gemm_cutlass_sm120/` with 4736× `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X` | claim "cutlass/cudnn slower" is false: cudnn is slower at most points, **cutlass is mixed** (wins M=16/2048/4096/8192); b12x chosen for 8192 + explicit-backend control. Quoted cosine 0.991 / L2 0.134 are narrative-only, not in the JSON. All four FP4 backends have byte-identical `error` dicts → no independent per-backend numerics |
| W4A16 decode GEMV (M≤16) | **TESTED (screened)** | same Phase A **corrected** JSON: 0.162–0.196 ms for M=1…16, `unavailable` for M≥32 | MIN-M `1024` is a diagnostic screen value, **not** a measured crossover; no GEMV data at M=1024. Keep 1024 (see `execution-plan.md`) but do not call it production-qualified; needs control-path microbenchmark + per-M sweep |
| FP8 `fp8_scaled_mm` path | **TESTED / REJECTED** | memory `beob…md` P0.2 ABI fix + full prefill slower than control; P0.2 OFF | no further work; do not ship. P0.2 switch is unreachable in measured arms only — keep `FP8_PREFILL_ENV` off |
| MoE NVFP4 SwiGLU | **BUILT** | JIT dirs `sgl_kernel_jit_sm120_nvfp4_moe_swiglu_*` in `/srv/llm-cache/qwen38-flashnext/sglang/jit/sm120f/`; static SASS route proof in `sass-route-profile.json`: 48× OMMA E2M1 in `persistent_main`, no HMMA/TCGEN05 | dedicated CUDA-event timing + numerics + `FUSED_FINALIZE=0` dynamic route trace (static SASS only) |
| MoE finalize / routing | **TESTED** | `FUSED_FINALIZE=0` in both arms; ABBA arms run with it; static SASS for `moe_route` (no MMA) | profile stage timing inside MoE |
| QSA Cake decode | **TESTED** | `donor-nvfp4-cake-sm120-*`, `donor-nvfp4-cake-nofinalize-*`, agent telemetry decode lines; static SASS 8× `HMMA.16816.F32.BF16`, 0 OMMA — FP4 KV storage is orthogonal to BF16 decode MMA | kernel-level hit/latency trace + dynamic route |
| GDN state (QFN guards, #50008/#50752/…) | **BUILT / TESTED** | patch ports in `cd706a1` base `c7d5a51`; long-prefix agent run `kv_used_max` 194368 | dedicated state-replay correctness **still missing**: no logit/output oracle for fork/compact/evict vs no-cache → HOLD (long-context audit) |
| NVFP4 KV cache + compressed scales | **TESTED** | KV 932288 (candidate) vs 866496 (baseline), `device_hit_delta_max=0` in cold-prefill; KV delta is capacity/density, not throughput | dedicated bandwidth/traffic profile; Mamba auxiliary-pool hit policy (`trailing_pages`) unverified |
| MTP draft / NEXTN adaptive | **TESTED** | tokenmap `public_49152.pt`, adaptive `w16_c4.json`, draft mixed lm_head smoke | draft-path kernel timing (M04); MTP SwiGLU symbol discovery is documented, not guessed |
| Other static SASS routes (`qsa_indexer`, `hicache`, `kvcache`, `transfer_mamba`, `activation`, `fast_topk`) | **BUILT (route records only)** | `sass-route-profile.json` | no timing or numerics — do **not** promote above BUILT/TESTED |

## Plan for the remaining kernels

All remaining profiles are single-candidate, switch-gated and run only when
`:8001` is free (after the ABBA campaign and full quality suite). Harness
`/tmp/opencode/profile-kernels.py` (gate `LUNI_KERNEL_PROFILE_ENABLE=1`,
validated with `--help`, `--list`, `--self-test`-equivalent import smoke) uses
CUDA events + `torch.profiler` per kernel, plus `cuobjdump -sass` for route
proof, and writes into `/srv/llm-cache/qwen38-flashnext/kernel-profiles/`.
No `ncu` dependency. `/tmp/opencode/sass-profile.sh` was corrected (FlashInfer
cache roots added, instruction metric fixed) and rerun: all 10 families now
report `OK`, including `dense_fp4_gemm` (4736 OMMA, 212304 instruction lines);
the old `MISSING` entry and the 3× inflated instruction counts are gone.

Order: MoE SwiGLU/finalize → QSA Cake → GDN state replay → KV traffic → MTP
draft. A kernel is **PROFILED** only when its timing, route **and** numerics
are recorded; engine-level benchmark presence alone stays **TESTED**.

HiCache readiness (`hicache-readiness.md`) is prepared but stays **PREPARED**
until every row above is PROFILED/closed and R01 passes. The screen harness
`/tmp/opencode/hicache-screen.sh` is default-off (`HICACHE_ARM_OK=1`) and CPU
validated; `file` backend chosen, NIXL nearly usable but no namespace meta
wheel.
