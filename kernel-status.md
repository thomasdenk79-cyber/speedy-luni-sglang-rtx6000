# SM120 kernel test / profile status (2026-11-25)

Status legend: **PROFILED** = dedicated timing + route/numerics evidence;
**TESTED** = exercised in an engine benchmark but no dedicated kernel trace;
**BUILT** = compiled/JIT-visible only; **OPEN** = not yet validated.

`ncu`/`nsys` are not installed. Where a route proof is needed we use CUDA
events, `torch.profiler` and `cuobjdump -sass` on JIT `.so` files instead.

| Kernel / path | Status | Evidence | Remaining |
|---|---|---|---|
| Dense NVFP4 `mm_fp4:b12x` prefill GEMM | **PROFILED** | `phase-a-report.md`, `/srv/llm-cache/qwen38-flashnext/phase-a/results-20261125-corrected.json`; M=1…8192 sweep, 3 backends, graph replay, SASS 4736× `OMMA.SF.16864.F32.E2M1.E2M1.UE4M3.4X` | none for candidate gate; `cutlass`/`cudnn` slower |
| W4A16 decode GEMV (M≤16) | **PROFILED** | same Phase A table (0.055–0.114 ms), MIN-M gate `1024` derived from crossover | none |
| FP8 `fp8_scaled_mm` path | **TESTED / REJECTED** | memory `beob…md` P0.2 ABI fix + full prefill slower than control; P0.2 OFF | no further work; do not ship |
| MoE NVFP4 SwiGLU | **BUILT** | JIT dirs `sgl_kernel_jit_sm120_nvfp4_moe_swiglu_*` in `/srv/llm-cache/qwen38-flashnext/sglang/jit/sm120f/` and `donor-sm120-unit-live-reference-*` | dedicated CUDA-event timing + `FUSED_FINALIZE=0` route trace; see `G-MOE` |
| MoE finalize / routing | **TESTED** | `FUSED_FINALIZE=0` in both arms; ABBA arms run with it | profile stage timing inside MoE |
| QSA Cake decode | **TESTED** | `donor-nvfp4-cake-sm120-*`, `donor-nvfp4-cake-nofinalize-*`, agent telemetry decode lines | kernel-level hit/latency trace |
| GDN state (QFN guards, #50008/#50752/…) | **BUILT / TESTED** | patch ports in `cd706a1` base `c7d5a51`; long-prefix agent run `kv_used_max` 194368 | dedicated state-replay correctness + graph profile |
| NVFP4 KV cache + compressed scales | **TESTED** | KV 932288 (candidate) vs 866496 (baseline), `device_hit_delta_max=0` in cold-prefill | dedicated bandwidth/traffic profile |
| MTP draft / NEXTN adaptive | **TESTED** | tokenmap `public_49152.pt`, adaptive `w16_c4.json`, draft mixed lm_head smoke | draft-path kernel timing (M04) |

## Plan for the remaining kernels

All remaining profiles are single-candidate, switch-gated and run only when
`:8001` is free (after the ABBA campaign and full quality suite). Harness
`/tmp/opencode/profile-kernels.sh` will use CUDA events + `torch.profiler`
per kernel, plus `cuobjdump -sass` for route proof, and write into
`/srv/llm-cache/qwen38-flashnext/kernel-profiles/`. No `ncu` dependency.

Order: MoE SwiGLU/finalize → QSA Cake → GDN state replay → KV traffic → MTP
draft. A kernel is **PROFILED** only when its timing, route and numerics are
recorded; engine-level benchmark presence alone stays **TESTED**.

HiCache readiness (`hicache-readiness.md`) is prepared but stays **PREPARED**
until every row above is PROFILED/closed and R01 passes.
