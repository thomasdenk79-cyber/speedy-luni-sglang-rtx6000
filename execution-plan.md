# Execution plan — after handover 2026-11-25

Binding order: `/tmp/opencode/handover/00-ARBEITSAUFTRAG.md`. Groups:
`patch-groups.md`. Source lock: `source-lock.json`.

## Contents
- [Current GPU work](#current-gpu-work)
- [Queue (serial on t15)](#queue-serial-on-t15)
- [Stretch goal](#stretch-goal)
- [Parallel CPU-only work](#parallel-cpu-only-work)
- [Governance](#governance)

## Current GPU work

`donor-nvfp4-dense-native-fp4-c1c8-mixed` on the live candidate `e5d63e6`,
port 8001, no server restart: `probe bb ramp agent telemetry`, levels 1–8,
3 repeats, ramp C1–C4, agent mixed load. Run 1/3 C1–C8 is complete:

| Level | aggregate t/s | decode med t/s | TTFT p50 ms |
|--:|--:|--:|--:|
| C1 | 352.6 | 441.9 | 165.7 |
| C2 | 512.7 | 310.4 | 174.3 |
| C3 | 614.8 | 251.4 | 173.1 |
| C4 | 686.6 | 208.3 | 185.5 |
| C5 | 683.7 | 161.9 | 193.2 |
| C6 | 732.4 | 142.4 | 196.8 |
| C7 | 784.4 | 129.8 | 192.8 |
| C8 | 805.0 | 121.7 | 199.1 |

Owner focus: **C1–C4 is the primary workload; C4 is the sweet spot.**
C4 is throughput-parity with the FP8 baseline (−0.6 % aggregate, +1.1 %
decode) but TTFT p50 is ~10 % higher. Single run only — do not judge until
the three-repeat medians exist.

### Owner metric decision (2026-11-25)

TTFT is a real metric like any other, with **context-dependent weight**: low
for agent workloads (the agent consumes the **complete** response), much
higher for interactive chat where a user reads along. TTFT can be lowered
with the decode-interval parameter if needed. In this campaign it has
**lower priority**, not zero priority.
BetterBench exposes this as `wall_s` per concurrency level. E2E comparison
(run 1, 48 requests per level):

| Level | native `wall_s` | vs FP8 baseline | vs dense-fixed |
|--:|--:|--:|--:|
| C1 | 56.3 s | −2.5 % | −10.3 % |
| C2 | 39.0 s | −1.3 % | −12.1 % |
| C3 | 32.6 s | −0.7 % | −7.1 % |
| C4 | 29.1 s | +1.7 % | −18.3 % |
| C5 | 28.9 s | +1.0 % | −13.7 % |
| C6 | 27.3 s | +0.6 % | −10.2 % |
| C7 | 25.6 s | +1.5 % | −12.5 % |
| C8 | 24.9 s | +2.7 % | −16.5 % |

Thus the +6–10 % TTFT p50 penalty does **not** become an E2E penalty at the
agent sweet spot: C1–C3 are slightly faster, C4 is +1.7 % (noise). TTFT/ITL
are reported separately and weighted by use case — low weight for agent
qualification, high weight for interactive-chat qualification — rather than
being ignored or treated as the sole gate. The 15 min `acc` phase remains a separate throughput anomaly
on a sequential short-request workload and is still explained via the
switches-off control and Phase A.

## Queue (serial on t15)

1. **Finish** the running C1–C8/mixed invocation (BB 3 repeats, ramp, agent,
   telemetry). Do not interrupt; no second candidate in parallel.
2. **Switches-off control on the same binary `e5d63e6`** (native flag OFF,
   all other flags identical): matched `acc` + C1–C4. This is required before
   attributing the 15 min acc phase or the TTFT delta to the native patch —
   the binary also carries P0.2/P0.2b commits (off by default).
3. **Phase A** (`/tmp/opencode/phase-a/bench_nvfp4_phase_a.py`): M sweep
   1…8192, explicit `b12x`/`cutlass`/`cudnn`, quant+GEMM+output, graph
   replay, `cuobjdump -sass` proof of native SM120 MMA. Determine the
   GEMV↔GEMM crossover.
4. **MIN-M gate**: one new candidate in the feature worktree, default keeps
   current behaviour; short screen C1–C4 + acc with the Phase-A threshold.
5. **Full qualification of group G-DENSE** only if all gates pass vs the
   original qualified baseline: cold-prefill ≥ baseline, KV ≈ 947392/932288,
   paired accuracy noninferiority, C1–C4 TTFT/ITL/decode/aggregate, graph,
   concurrency, no fallback/OOM. Otherwise REJECT or HOLD — no promotion
   "because one axis is faster". The qualification candidate must be the
   **assembled group at feature HEAD** (canonical flag, explicit backend,
   MIN-M gate), not the partial `e5d63e6` screen build; a partial group is
   screening only.
6. Then continue the binding order with G-KV/G-MOE/N02/M01… and **R01**:
   validate the combined stack (G-DENSE + G-KV + G-MOE + G-FI ports) together.
   A patch that depends on or influences other groups is not qualified until
   that combined test exists.

## Stretch goal

Owner target (2026-11-25): **>1000 tok/s aggregate at C8**. Current C8 is
805 t/s; FP8 baseline 824.7; dense-fixed control 667.9. That is ~+24 %
over baseline and cannot come from the dense P0.2c path alone. It likely
needs the later MoE/SwiGLU, GDN/state and combined-release work
(M01–M04, G01/G02, R01). Record as stretch, **not** as a P0.2c gate.

## Parallel CPU-only work

- U01 isolated stack: pinned `0fde0356` + torch 2.14.1 / FI 0.7.4 /
  cutlass-dsl 4.8.0 / kernel 0.4.11; never in-place, HOLD local
  `108c00266f` (reapplies rejected #50156).
- Port by `patch-groups.md`, presence check per symbol/content, no duplicates.
- Task cards update-in-place per `/tmp/opencode/handover/task-mapping-20261125.md`.

## Governance

No push main/dev, no queue activation, no `git add -A`, no shared-tree
clean/checkout, no `gpu_validated: true` without GPU, no operator gate.
Compare only to the original qualified baseline, never a regressed
intermediate. Single candidate per GPU test; switches-off == donor FP8
baseline.
