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

### Final three-repeat medians (C1–C8)

BetterBench medians over run-1..3 (48 requests/level):

| Level | native agg | FP8 agg | dense-fixed agg | native wall | FP8 wall | native decode |
|--:|--:|--:|--:|--:|--:|--:|
| C1 | 354.1 | 346.5 | 351.9 | 56.3 s | 57.8 s | 446.2 |
| C2 | 518.0 | 508.1 | 515.7 | 38.3 s | 39.2 s | 319.1 |
| C3 | 614.8 | 614.2 | 608.8 | 32.6 s | 32.7 s | 250.0 |
| C4 | 689.4 | 694.2 | 688.5 | 28.7 s | 28.7 s | 208.3 |
| C5 | 693.4 | 701.1 | 689.6 | 28.8 s | 28.6 s | 162.1 |
| C6 | 736.2 | 743.0 | 733.9 | 27.2 s | 26.7 s | 147.8 |
| C7 | 778.1 | 791.2 | 774.2 | 25.6 s | 25.3 s | 129.8 |
| C8 | 805.0 | 824.8 | 803.1 | 24.9 s | 24.2 s | 120.1 |

Corrected reading: the dense-fixed control is **not** regressed in the median
(its run-1 dip was an outlier). Native ≈ dense-fixed across all levels;
vs FP8 baseline native is +2.2/+1.9/+0.1/−0.7/−1.1/−0.9/−1.7/−2.4 % in
aggregate and −2.5/−2.2/−0.3/0.0/+0.9/+1.8/+1.5/+3.1 % in batch wall.
C1–C4 is parity to slight gain; C5–C8 is slightly behind FP8. No level is a
clear win beyond noise; no >1000 t/s at C8.

Ramp (agent mixed load, C1–C4, completed): tool prefill 61k–110k tok/s,
refill 24k–34k, compact 171k–179k; decode tool 387–479 t/s; one c4-refill
decode of 1541.7 t/s is **n=1** and not a reliable measurement.
`kv_max` 141760, `vram_max` 92736 MiB, `queue_max` 0 in all levels —
no OOM, no queue buildup. These ramp numbers are not comparable to cold
prefill or BB aggregate.

### Advantage assessment (2026-11-25)

Against the FP8 baseline P0.2c shows **no throughput win**: C1–C4 aggregate
is +2.2/+1.9/+0.1/−0.7 %, E2E −2.5/−2.2/−0.3/0.0 %, C8 is −2.4 % and
805 t/s (stretch >1000 not reached). Accuracy is neutral. TTFT p50 is worse.
The remaining advantages are:

1. **KV/VRAM**: 932288 tokens vs the FP8 baseline's 866496 (+7.6 %) at
   unchanged quality — more context/concurrency headroom per GPU.
2. **Regression closure**: cold-prefill recovered from the dense-fixed
   control's 11864/12096/12750/12734 to 15213/15063/15564/15715 tok/s;
   the broken dense-NVFP4 arm is usable again. This is recovery, not a net
   win over the qualified baseline.
3. **Architecture / prerequisite**: one canonical packed FP4 weight, no
   persistent FP8/BF16 copies, switch off by default. It is the enabling
   step for Phase A, MIN-M, native MoE and the upstream ports.

Owner-confirmed reading (2026-11-25): **+7.6 % KV at performance parity and
unchanged quality is an advantage**, and because P0.2c is the necessary base
for the further native work it is the preferred direction, not a dead end.
It is still a **candidate and prerequisite, not a promoted release baseline**:
the unexplained 15 min `acc` phase and the switches-off control must first
confirm that no other axis is silently regressed. Under the binding
weighting (speed and quality co-equal, VRAM/KV third) this qualifies as a
KV gain without throughput loss — not as a raw throughput win.

### Switches-off control — decisive result (2026-11-25)

`donor-nvfp4-dense-native-control-20261125T130135Z`: same worktree/binary
`e5d63e6`, all flags identical except native OFF. KV 947392.

| Metric | native ON | control OFF | reading |
|---|---:|---:|---|
| `acc` phase | 15m11s | **2m04s** | native flag causes the 7x slowdown |
| accuracy | 240/222 | 241/218 | neutral |
| C1–C8 aggregate | 354.1…805.0 | 354.1…816.8 | parity (within noise) |
| C1–C8 wall | 56.3…24.9 s | 56.5…24.6 s | parity (within noise) |
| KV slots | 932288 | **947392** | native costs −1.6 % vs its own control |

The +7.6 % KV advantage was against the FP8 baseline; against the *direct*
control the native path actually loses 1.6 % KV (extra swizzled scale copy).
Combined with no throughput gain and the 7x deterministic-suite slowdown,
**P0.2c in its current form is Pareto-worse than its own switches-off
control and is not promotable**. This is **HOLD, not a final rejection**:
the owner explicitly cautions that this patch may be required as the base
for further native work, so no final verdict about the direction may be made
until a fixed variant (explicit backend + Phase-A MIN-M gate) has been
tested inside the assembled group. A cold-prefill-only measurement on the
same control binary is running to close the last comparison gap.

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
being ignored or treated as the sole gate.

The 15 min `acc` phase is **not** a measured benchmark metric for the agent
workload (BetterBench C1–C8, ramp, agent, telemetry) and must not gate agent
qualification. It is the wall-clock cost of the separate 500-question quality
suite (912 s vs ~125 s, roughly +13 min per campaign) and a diagnostic hint
about sequential short/medium requests. Notably BB C1 does **not** reproduce
it (wall 56.3 s vs 57.8 s for FP8), so the two workloads are not comparable.
Owner correction (2026-11-25): a deterministic suite that becomes ~7x slower
is a **real negative finding for this task**, even though it is not an
agent-throughput metric. It is not an agent-performance gate, but it **is** a
regression gate for the existing quality suite. Full qualification of P0.2c
stays on HOLD until the switches-off control on the same binary explains it:
if native OFF also takes ~15 min, the cause is outside the native patch; if
native OFF takes ~2 min, the native path regresses this workload and must be
fixed (backend / MIN-M gate) before qualification. The 15 min `acc` phase remains a separate throughput anomaly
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

## G-DENSE clean variant (rejected P0.2/P0.2b removed) — prepared

Owner asked whether the questionable early patches can be taken out with the
chain still working. Answer: functionally yes — the native branch in
`_wide_m` returns before the FP8 branch, and at pack time the swizzled-scale
(native) and FP8-cache branches are mutually exclusive (`if`/`elif`). Source
level it is **not** a pure flag flip: cherry-picking `3d8cc98 7ba3f47 c3a7545
38169a7` onto the pre-P0.2 base `c7d5a51` conflicts in `nvfp4_dense.py`
(same `_wide_m`/pack region).

Clean variant built at `cd706a1` in `/tmp/opencode/sglang-donor-nvfp4-clean`
(cherry-picks `6a0b3cc`, `0c5c344`, `e8dfffc`, `cd706a1`, conflicts resolved
to keep only the native path). Verified: no `FP8_CACHE_ENV`/`nvfp4_fp8_w`,
all native flags/backend/MIN-M present, syntax + CPU helper test OK.
Run worktree `/tmp/opencode/sglang-donor-nvfp4-clean-run` and screen script
`/tmp/opencode/run-gdense-clean-screen.sh` were prepared and the screen has
now run (`donor-nvfp4-dense-gdense-clean-20261125T170139Z`, `fail=0`,
`engine_sha=cd706a1`). It **matches** the `38169a7` candidate: cold-prefill
within 0.6 %, BB C1–C8 within 1 %, accuracy discordance within noise
(McNemar p≈0.5). The rejected P0.2b patch is physically absent; the original
P0.2 switch remains in the base `c7d5a51` but is unreachable in the measured
arms because `FP8_PREFILL_ENV` is off and the native branch returns early.
Note: clean reverted the P0.2 hardening commits, so enabling
`FP8_PREFILL_ENV` on the clean variant would reintroduce the old ABI form —
keep that flag off. Both rejected patches are dropped from the release chain.
The frozen qualification protocol now names `cd706a1`
as candidate A.

**Baseline correction (2026-11-25):** the original qualified baseline is
**LKG `f9bf31a`** with `LAB_KV_DTYPE=nvfp4` and KV **866496**
(`donor-cl-base-20261125T050612Z`, `donor-st-base-*`), *not* `0248b5a`.
`0248b5a` is an older arm with hardcoded FP8 KV and 509760 tokens. The first
ABBA cycle therefore aborted at arm B2's startup smoke
(`--kv-cache-dtype fp8_e4m3`, assertion failed, `donor-abba-c1-B2-…`); no
benchmark ran, no fallback was used, the wrong server was stopped explicitly.
A clean LKG worktree `/tmp/opencode/sglang-donor-lkg-base` at `f9bf31a` was
created and the ABBA driver corrected. ABBA against `f9bf31a` is next.

## G-DENSE assembled-group screen — status (2026-11-25)

The last screen `donor-nvfp4-dense-gdense-mingate-20261125T151935Z` ran the
**assembled G-DENSE group** at feature HEAD `38169a7`: P0.2c native GEMM,
canonical flag + alias, explicit `b12x` backend, the shared packed-weight /
swizzled-scale ABI and the Phase-A MIN-M gate in one binary. P0.2 and P0.2b
are present but OFF by design (not group members in the active arm).

It is a **group screen, not a group qualification**. Still required before any
promotion: ABBA ≥3 vs the original qualified baseline, paired quality with a
predefined noninferiority margin, full GSM8K/MMLU/coding/JSON/tool suite,
graph/concurrency/no-fallback/OOM stress, and the R01 combined stack with
G-KV/G-MOE/G-FI on the official U01 base. Earlier runs (ungated native,
switches-off control, first MIN-M attempt, Phase A) were isolation/single
variable diagnostics, not group tests.

## Phase A + MIN-M gate (in progress, 2026-11-25)

- Same-binary control server stopped cleanly after all acc/BB/cold-prefill
  evidence was captured (`hb-checkpoint stop`, GPU freed for Phase A).
- `bench_nvfp4_phase_a.py` M-sweep 1…8192, explicit `b12x`/`cutlass`/`cudnn`,
  timing + profiler + graph replay + `cuobjdump -sass`, running on t15.
  Two harness defects fixed before the run: `fp8_scaled_mm` needs a
  column-major `mat_b` and float32 `scales_b`; the feature import path must
  be `.../sglang-donor-nvfp4kv/python`.
- Feature worktree `38169a7` adds `SGLANG_NVFP4_DENSE_PREFILL_NATIVE_MIN_M`
  (default 0 = current behaviour, invalid values fail open to 0), CPU-tested.
  Candidate worktree `/tmp/opencode/sglang-donor-nvfp4-feat` prepared at that
  commit; screen script `/tmp/opencode/run-gdense-mingate-screen.sh` takes the
  Phase-A backend/threshold as parameters.
- Gate: no full benchmark until Phase A closes the crossover and the
  MIN-M screen shows whether the 7x `acc` slowdown is removed.

## Parallel CPU-only work

- U01 isolated stack **built and verified**: worktree `/tmp/opencode/u01-stack`
  at pinned `0fde0356`, venv `/tmp/opencode/u01-stack-venv`. Exact tuple
  torch 2.14.1+cu130 / FI 0.7.4 / cutlass-dsl 4.8.0 / kernel 0.4.11 /
  tvm-ffi 0.1.11 / cuda-python 13.5; `uv pip check` clean, import smoke OK.
  Private JIT caches via `/tmp/opencode/u01-env.sh`; never in-place, HOLD local
  `108c00266f` (reapplies rejected #50156). No GPU run on U01 yet.
- Port by `patch-groups.md`, presence check per symbol/content, no duplicates.
- Task cards update-in-place per `/tmp/opencode/handover/task-mapping-20261125.md`.

## G-DENSE qualification protocol — FROZEN 2026-11-25 (before ABBA results)

The work order requires the paired noninferiority margin to be **predefined**.
These gates are frozen here before any full ABBA comparison is run, so they
cannot be tuned after seeing numbers. The owner may tighten but not loosen
them retroactively.

- **Candidate (A):** assembled G-DENSE clean variant `cd706a1` — native NVFP4
  GEMM, canonical flag + handover alias, explicit backend `b12x`, MIN-M gate
  `1024`; P0.2/P0.2b removed (inactive in the previous candidate anyway).
- **Comparator (B):** original qualified FP8 donor baseline **LKG `f9bf31a`**
  with NVFP4 KV, KV 866496 (e.g. `donor-cl-base-20261125T050612Z`), never a
  regressed intermediate. Correction 2026-11-25: an earlier draft named
  `0248b5a`, but that arm uses hardcoded FP8 KV (509760 tokens) and is not
  the qualified baseline. This is a comparator-identity fix only — the frozen
  thresholds are unchanged.
- **Design:** ABBA ≥3 cycles (ABBA, BAAB, ABBA), warmup 3, same prompts,
  seed, model, real thermal/power of one t15 GPU, single candidate on :8001.
  Report median **and** spread per mode; never compare BB-weighted C1 with
  aggregate.
- **Reported separately:** TTFT, ITL, decode tok/s, E2E `wall_s`, aggregate,
  KV slots, quality. E2E/aggregate carry primary weight for the agent load;
  TTFT is real but context-dependent (low weight for agents, high for
  interactive chat).

Gates (all must pass; speed within noise is parity, not a win):

| Gate | Frozen criterion |
|---|---|
| G1 cold-prefill | median ≥ baseline median × 0.98 at 8/16/32/64K (2% noise band). The old "+21–28% headroom" rationale compared against the regressed dense-fixed control and is void; against the qualified comparator the screen delta is ~+2%, just above the band |
| G2 E2E/aggregate | C1–C8 aggregate and `wall_s` not worse than baseline by >2%; C4 sweet spot reported separately |
| G3 TTFT/ITL | at C1–C4 no regression >5%. Only TTFT is measurable from BB concurrency artifacts; ITL/`update_gaps_ms` exists only in `single_stream`. Missing ITL = HOLD for the ITL part, not a silent pass |
| G4 decode | no regression worse than −3 % vs baseline; **gains are not failures** (the work order rejects unrecoverable *regressions*, and "speed within noise is parity"). Clarified before campaign completion; the aggregate tool's symmetric ±3 % reading would falsely REJECT a +12 % gain |
| G5 KV/robustness | KV slots ≥ 932288; no OOM, NaN, corruption, wrong graph or hidden FP8/BF16 fallback (verify native MMA route via trace/SASS) |
| G6 quality | paired item-level, full GSM8K (1319) + MMLU 1000 (fixed-seed stratified subset, seed 20261118): margin δ = **1.0 pp absolute** per benchmark (candidate − baseline ≥ −1.0 pp), McNemar two-sided p ≥ 0.05 for harmful direction, bootstrap 95% CI lower bound ≥ −1.5 pp; coding/JSON/tool suites no regression >1 pp; long retrieval/state rollback no corruption |
| G7 combined | R01 (G-DENSE + G-KV + G-MOE + G-FI on U01 pin `0fde0356`) passes G1–G6 on the same comparators; G7 is a release-stage gate and never a substitute for a missing G1–G6 measurement |

### G6 implementation freeze (recorded before any G6 result)

`/tmp/opencode/quality_gate.py` sha256 prefix `b5c7e463a5ba4c1627158656`,
parameters BOOT=10000, SEED=20261125, per-task reseed `SEED:task`, CI index
250. Thresholds are unchanged. An independent audit found and this freeze
fixes three implementation defects, not criteria: (1) McNemar is applied only
when `delta < 0` — the frozen wording "for harmful direction" otherwise
rejected large *beneficial* differences; (2) both arms must contain identical
item-key sets in the required counts; duplicates and missing items now FAIL
instead of being silently dropped; (3) bootstrap is deterministic per task.
MMLU wording: the frozen phrase "full MMLU" is operationally the predefined
1000-item fixed-seed subset; the item count is now enforced by the gate.
The synthetic cases from the audit pass/fail as intended (`better40` PASS,
`worse40` FAIL, `boundary` FAIL via the −1.5 pp CI bound, partial coverage
FAIL). Do not edit the gate after the first real G6 result.

### G6x addendum — native path must actually be exercised

The accuracy screens do **not** exercise the native prefill path: with
`MIN_M=1024` and short GSM8K/MMLU prompts, A1 `acc` took 2m03s, identical to
the control, while ungated native took 15m11s on the same 250 items. A G6 PASS
under these flags would be control-vs-control and is **vacuous for the path
under review**. Therefore, in addition to the frozen G6, a paired G6x arm is
required before promotion: same 1319+1000 prompts on both arms with a neutral
long prefix so each item produces an `M>=1024` prefill chunk (or a dedicated
`MIN_M=0` measurement arm), native route proven in the server log, identical
item keys, same paired gate script. G6x is an additional gate, not a change to
G6 thresholds. Without it the candidate stays **HOLD**.

Verdict: **QUALIFIED** only if G1–G7 all pass plus G6x. Unrecoverable metric regression →
**REJECT**; missing/ambiguous data → **HOLD**; "faster on one axis" alone is
never sufficient. The 250-item screen (243/250 GSM8K, 220/250 MMLU) is
directional only and not equivalence evidence.

## Governance

No push main/dev, no queue activation, no `git add -A`, no shared-tree
clean/checkout, no `gpu_validated: true` without GPU, no operator gate.
Compare only to the original qualified baseline, never a regressed
intermediate. Single candidate per GPU test; switches-off == donor FP8
baseline.
