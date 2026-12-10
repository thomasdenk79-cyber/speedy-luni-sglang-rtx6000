# U2 task plan — single development stream (owner decision 2026-12-05)

## Build order (owner 2026-12-05, binding)
`u2/next` is built **clean** on upstream/main `2b71d22` (05.12.) as a linear family stack — not as a U1 merge:
1. **Base:** upstream/main 2b71d22 (FlashInfer/Triton/SGLang as pinned upstream).
2. **Ours (checkpoint + KV):** FP4-Local loader/CSF/mixed MXFP8+NVFP4/PLE (A05), NVFP4-KV for QSA + Cake + FP8 scratch.
3. **HyperBurst family:** SM120 SwiGLU MoE, low-M MoE, W8A16/HC mix2, adaptive MTP 3..16, draft vocab, HotRS, MTP embed, GDN AOT, startup — exact parts only.
4. **Pennyroyal 3.2:** QSA grouped MQA/syncs/graph table, min_p, loader/RAM, stability fixes.
5. **Feature parity (U2-P)**, then speed (U2-3), lossy opt-ins (U2-4), HiCache (U2-5).
Porting source priority: **U1 (already adapted to upstream, 250 commits; merged reference `u1/merge-20261205`)** → A05/T1 → donor v3 → Penny/Lesilva. Each family = own commit series, env flag, stock fallback, tests.

## Memory/OOM rule (owner 2026-12-05, binding)
- OOM never blocks or drops a family: find the root cause and fix it (e.g. chunk work into small pieces when a large allocation is not available, stream/convert per layer, free transients early, atomic install).
- Until U2-4: run with a **reduced, fixed `--mem-fraction-static`** (headroom) so benches measure speed, not memory pressure. Same value for all A/B arms; record it in the bench identity. Memory accounting/KV capacity is tuned back up as its own task (QFN-R01-MEMACCT) after U2-4.
- **2026-12-10 amendment:** the headless launcher (`ee12c550cf`) sets `DISPLAY_RESERVE_GB=0`; WA=0.85 used to resolve to 0.806066945607 at 4.2 GB reserve. Freeze and verify the new effective value in both arms. U2-36 moves capacity diagnosis forward under `QFN-U2-MEMACCT`; size changes get their own controls, separate from kernel speed. No inference of a larger pool or sustainable concurrency from the reserve change alone.

## Test cadence (owner 2026-12-05, binding)
Test depth is a **per-case decision** by risk and novelty, not a fixed per-patch ritual:
| Change type | Test depth |
|---|---|
| Port of existing, already-tested patches (family takeover) | CPU/unit tests per commit; **one live test per family/bulk** |
| New kernel or new numerics (own SM120/NVFP4/MXFP8 kernel, fusion) | Microbench + exactness test, then its **own** live A/B |
| Lossy / output-changing | Own labelled A/B + accuracy check |
| Config/launcher/startup-only | Boot-time + smoke; no full bench unless it touches the hot path |
- **CPU is plentiful:** run CPU/unit tests freely and in parallel with everything else (agents may run them anytime).
- **GPU restart is the expensive unit:** per engine boot, run as many tests as possible (smoke, C1–C8 bench, exactness, accuracy, profile, runtime-toggleable flag A/Bs). Prefer runtime toggles over restart-only flags when designing new families.
- No restart per ported commit. On a bulk regression: bisect via family env flags (no rebuild), not per commit.
- **Startup first:** port startup optimizations early in F2 (see `reports/u2-startup.md`) so each live cycle is short; record boot time per live test; always keep the server log.
- After **each** complete quiet test/bench batch: commit sanitized evidence, dispatch the next implementation to `local/qwen3.8` and the immutable result to `hp/qwen4-35b` for review (Basalt gate first). Record any blocker. MAI + independent local review still clear the next bundle; drain agent traffic before the next measurement. Separate agent soak from benchmark traffic.

## Ground rules
- **Only dev stream:** clean U2 family stack on upstream `2b71d22`. `u2/next` is the measured integration ref; immutable RC branches extend the newest candidate. U1 is a donor, not the base.
- **Frozen reference code (read/port only):** tags `freeze-20261205/*` — A05/T1, t1/f-*, speedy/v3, speedy/next, feat/v3-upstream-fixes, u1/*, T1-hc-exact, T1-mxfp8. Plus remotes donor, pennyroyal, lesilva, rc2 archive. No new commits there.
- **Lab engine:** no production; every engine runs on port 30000, one at a time. Always the newest U2 candidate; no fallback restore (fix and reboot). One GPU owner, serialized bench queue.
- **Family rule:** one task = one commit (or small series) on `u2/next`, env flag + stock fallback, test, `families.yaml` entry keyed `QFN-U2-*`. Exact first; lossy only as labelled opt-in.
- **Accept rule:** ABBA ×2 vs current U2 ref, gain > 2× CV, exactness pass, CUDA graphs ok. Neutral/slow → HOLD-REWORK with cause.

## Phase U2-0 — Base (no GPU)
| ID | Task | Out |
|---|---|---|
| U2-00 | Merge upstream 2b71d22 into u2/next, CPU tests | running (`u2-merge.md`) |
| U2-01 | Gap list U1 vs T1/HB-v3/Penny 3.2/Lesilva | running (`u2-gap.md`) |
| U2-02 | Docs: master plan + this file onto notes `main`; superseded banners (architecture-2026-12, plan-v3, concept-v3, v3-tasklist, plan-t1-next, strategy-t1-next, handover State) | commit |
| U2-03 | plan.yaml: park T030–T056, T1 tasks, status-less tasks; add U2-* tasks | commit |
| U2-04 | Gates: engine pre-push covers `u2/next`; bench-run env-knob capture + label fix; launcher for U2 (verify ignored artifacts: flashinfer-vt, rust .so); lossy defaults off (`PRUNE_TAU=0`) | commit |
| U2-05 | Secure evidence: commit bench/runs 12-03..05 + acc tooling via private index (secret check), clear staged untracking with owner | commit |
| U2-06 | Retire dirty worktrees F05/F08/U1-sm120 after snapshot-diff check; remove stale T1-* worktrees (tags kept) | clean tree list |

## Inventory warnings (engine-inventory.md)
- U1 good numbers (326–332 / 815–842) are from `dab27e4`/`36e6a81` **without** a real SM120 kernel; the real SM120 runs (`dddafd3`, `54268da`) were **0/48 (OOM/fail)**. u2/next starts with SM120 SwiGLU **gated off** until U2-25.
- U1 converts MXFP8 GDN qkvz → NVFP4 (output-changing; quality differs from off). U1's speed edge may partly come from that lossy path → U2-13 must measure U1/U2 **exact** (GDN NVFP4 off).
- Open U1 review defects: non-square gate mismatch, ~80 MiB transient per-layer conversion, non-atomic install, wide-M GEMV prefill hazard → U2-11/U2-24 fix list.
- Canonical sources: FP4-Local/PLE = A05; SM120 SwiGLU qualified route = A05 donor (135a7a0/995d232 + fixes), most complete new-line = u1/sm120; MTP embed = f04/embed; HotRS = f04/hotrs. F05/F06/F07/F08, gate/embed, f04/mtp23/56 = duplicates/abandoned.

## Phase U2-1 — Boot + baseline (GPU window ~2 h)
| ID | Task | Gate |
|---|---|---|
| U2-10 | Boot u2/next with FP4-Local ckpt, NVFP4 KV, CUDA graphs, MTP; fix boot blockers | /health + 48/48 smoke |
| U2-11 | Resolve memory accounting / OOM root cause (QFN-R01-MEMACCT, dddafd3 OOM) | no OOM at C8, KV capacity ≥ T1 |
| U2-12 | Exact T1 ref ×3 (PRUNE_TAU=0, GDN_QKVZ_NVFP4=0) → noise floor | median/CV |
| U2-13 | U2 exact ×3 + output exactness vs T1 | U2 ≥ T1 −1 %, no output diffs beyond E1 |
| U2-14 | **Tag U2 LKG** if U2-13 passes (tag `lkg/u2-…`) | owner OK |

## Phase U2-2 — Port gaps (order fixed by `u2-gap.md`; expected)
| ID | Family | Source |
|---|---|---|
| U2-20 | Correctness S-pack: SGLang #55385, #53163 (if not upstream yet), FI #10149, Penny 47377f1, EOS guard, mamba pingpong | upstream/penny/lesilva |
| U2-21 | FP4-Local loader / CSF / NVFP4 PLE gaps | A05 |
| U2-22 | NVFP4 KV / Cake / QSA fixes gaps (Penny 3.2 QSA family) | t1/f-penny32-qsa, lesilva 0001–0002 |
| U2-23 | Adaptive MTP 3..16, dynamic draft vocab, HotRS, MTP embed table | A05, f04/* |
| U2-24 | HB v3 exact: GDN WY AOT, low-M MoE, clone gating, startup | 1e281be (exact parts), t1/f-hyperboost-v3-exact |
| U2-25 | SM120 SwiGLU MoE canonical version (dedupe) | u1/sm120 vs 135a7a0/F08 |

## Phase U2-P — Feature parity (inserted 2026-12-07 by Opus review, blocks G2 ACCEPT and U2-3)
G2 on `299b6b8` showed C1 at 0.87–0.88 of A05 while C4–C8 reached 0.96–0.99. Root cause is not the speed phase: the A-card port
left A05 features without call sites, so the launcher sets 36 `SGLANG_*/FLASHINFER_*` flags that nothing reads
(`tools/u2_flag_parity.py env`, evidence `docs/u2/evidence/parity/`), and six A05 activation markers are missing from the U2 boot log
(`tools/u2_flag_parity.py markers`). Porting a module plus a "module imports" test is not a port; every card now needs a wiring test.
| ID | Branch | Feature (A05 reader) | Path | State |
|---|---|---|---|---|
| U2-P01 | rc2 | draft MoE NVFP4 GEMV (`SGLANG_OPT_DRAFT_MOE_GEMV`) | draft decode, C1 | GPU PASS (RC2) |
| U2-P02 | rc2 | FP8 W8A16 GEMV + shared gate_up/SiLU + scratch slot + prealloc | dense/shared expert/lm_head, C1 | GPU PASS (RC2) |
| U2-P03 | `u2/p03-gdn` abb51a3 | GDN AOT/DSL persist: subsumed by the FlashInfer 0.7.5 per-SHA CuTe disk cache (prefill kernels only, not decode); conv chain parallel already read. Wiring test only; waive the two dead flags | startup | CPU PASS; confirm cache fill on GPU |
| U2-P04 | rc2 | PLE side stream (part a) + meta, expert map index | decode overlap | GPU PASS (RC2); part b (full-row verify) open |
| U2-P05 | rc2 | MTP prefetch/lock, direct read, readahead, PLE early chunks, swizzle (subsumed) | startup only | GPU PASS (RC2); MoE bulk load + index plan open (needs GPU check mode) |
| U2-P06 | rc3 | Cake QSA NVFP4 decode | decode | **waiver was false** (A05 trace: 720 `kernel_cake_qsa_nvfp4`); package built from FlashInfer v0.7.4 into `$CACHE/cake`, RC3 trace 720 calls — PASS. Launcher must provision it (U2-P15) |
| U2-P07 | rc2 | Triton record/replay preload (launcher af43668) | TTFT, OOM risk | landed; replay effective from second boot of a SHA |
| U2-P08 | rc2 | runtime version from `SGLANG_ENGINE_SHA` | identity | landed |

Waived (not parity): HiCache `SGLANG_HICACHE_*` → U2-5; OEA `SGLANG_OEA_*` and singleton prune → U2-4 (lossy). The VT overlay reads `FLASHINFER_MOE_PACK_GROUPS` since P12; `SGLANG_QSA_META_PAGE_PARALLEL=1` is subsumed (U2 always page-parallel).

**RC2 screen (`u2/parity-rc1` b848f72, `evidence/rc2/summary.md`):** C1 0.94 (was 0.88); accepted tokens/step 3.82 vs 3.70. P09 attributed the remaining spec-step gap by kernel before U2-3. P10 content-keyed FlashInfer JIT cache is startup work; P11 accepted tensor-valued OOM chunk results (`2f8d721`); the separate four-slot and scale issues are P22.

**Switch prerequisites:** before each candidate boot `u2_flag_parity.py env` must have zero unwaived `UNREAD`; after boot `markers` must have zero unwaived missing or negative markers. See the additional behavioral gates below.

**Architect review 2026-12-08 (Opus, U2-P09 result).** Three A05 features were dropped although every name-based gate passed:
Cake QSA decode (package never provisioned, waiver false), G1 MoE group packing (env set, never read by the U2 overlay, waiver false),
and the VT verify-tail MoE mask (VT env read for attention, MoE consumer sites missing). A fourth, the router path, is open.
Root cause: `u2_flag_parity.py` proves a *name* is read somewhere, not that the A05 *consumer* exists. Rule from now on:
- **Kernel-parity gate (binding):** every candidate gets one C1 torch-profiler trace (60 spec steps, `/start_profile`) and
  `tools/u2_kernel_parity.py <a05-trace> <candidate-trace>` must report no unwaived `MISSING`/`SLOWER` kernel family (≥2 ms/60 steps).
  Reference trace: `docs/u2/evidence/p09/` (A05 071fe46). A waiver needs code evidence (file:line), never a belief.
- Waiver claims are re-verified by an independent consumer audit (A05 env → consumer sites vs U2), not by the author.

| Card | Branch/SHA | Scope | Evidence | State |
|---|---|---|---|---|
| U2-P09 | — | C1 step profile A05 vs RC2 | span 735 vs 805 ms/60 steps; MoE layer 117 vs 146 µs; tactic theory **refuted** (sweep used fused finalize; engine runs it off; default tactics optimal) | done |
| U2-P12 | u2/p12-packgroups 16bf9c4 | G1 pack groups wired into vt overlay + packed-slot fixes | review PASS; microbench M=1 44→40 µs; RC3 C1 231 (0.95) | GPU PASS, exact (tf-logprob = RC2) |
| U2-P13 | u2/p13-vt-moe fce97e9 | VT verify-tail MoE pre-mask | RC4 matrix 247.3/324.5/502.0/602.5/652.4 | C1 point recovered; P21 closes FI consumer |
| U2-P14 | u2/p14-router af5b8ac | BF16 router (`425c7fc`), R7 (`e1704cf`), R6 (`82136df`), SP guard (`af5b8ac`); H2 separate | RC5 is a measurement of this tree only | P19 fixes R7 import order; measure routes |
| U2-P15 | launcher (`b7bd074bbf`) | atomic Cake staging/manifest/probe in `container/run-u2.sh` + fail boot if `SGLANG_QSA_NVFP4_DECODE=cake` cannot load | `tests/test_run_u2.py` 4/4 PASS, `bash -n` PASS | CPU PASS; GPU boot check |
| U2-P16 | notes tools (`1d1e7c2a2b`, `66b8559ca6`, `9aa45a2737`) | hardened `u2_tf_logprob.py` (fail-closed + thresholds), `u2_kernel_parity.py` (narrow template norm + code-cited `REPLACE` + `--engine`), canonical v2 `acc-run.sh`/`acc_eval.py`/`acc_compare.py` | 3/3 TF + 19/19 kernel-parity unit tests PASS; A05 vs RC6b trace pinpointed Defect #1 (`kernel_mha`) | CPU PASS; trace verify on `d5d115f1a86` |
| U2-P17 | `0f87073` | fallback already rebuilds both value-copy layouts | static decline test | CPU PASS |
| U2-P18 | notes `14e4b17` | family registered HOLD; clean FF integration series from `u2/next` folding 6 snapshots + whitespace | dry-run hook finds three per-commit whitespace failures | before final identity freeze |
| U2-P19 | `2c3f3e4` | ship A05 MIX2 provider and guard import in exact-off R7 | CPU import-guard test; NVFP4 split-K guard already present | CPU PASS |
| U2-P20 | `4445614` (eligibility only) | H2 ownership and side-stream join (off-profile with `MIX2=0`) | deferred to `U2-35` (HC exact fusion) | deferred off-profile |
| U2-P21 | `ce406ec` | pass live VT lengths into FI prologue | single-node/A2A/EP/off dispatch test | CPU PASS; GPU trace check |
| U2-P22 | `196f57f` + `2d6d794b8d2` | four-slot OOM return (`P22`) + `_split_cutlass_moe_input_sf` for unscaled/FP8-block/linear/128×4 swizzled scales (`P22b`) | `test_flashinfer_cutlass_oom_retry_sf.py` + existing suites 19/19 PASS | CPU PASS |
| U2-P23 | `5b481cc` | restore direct draft logits write eligibility and flag-off behavior | positive and negative quantized write tests | CPU PASS |
| U2-P24 | loader | H2D stager has no expert copy consumer | actual 0 copies vs A05 245760+4608 | startup-only (`U2-34`) |
| U2-P25a | `a6c4df739e9` (`u2/p18-ff-review2`) | QSA `_triton_decode_attn` precedence over `_try_fused_kv_attention` + fail-closed `RuntimeError` when `cake` unloadable | 6/6 CPU tests; br08 Cake probe 4/4; marker route present; 48/48 at C1/C2/C4/C6/C8 | GPU route PASS; kernel trace still blocked by admin auth |
| U2-P25b | `eb996556535` (`u2/p18-ff-review2`) | upstream `#54948` backport: `qwen4_exp.py` `drop_prefetch()` clears `_prefetch_state` + `_rnd_side_state` on abort | 8/8 CPU tests; br08 long screen completed without abort-state failure | GPU screen PASS; profile gate still outstanding |

**Integrity:** See [the independent audit of all 145 exported switches and repairs](reports/U2-parity-architecture.md). Six non-bisectable snapshots: `804167b`, `1b0b05c`, `fb5bc7f`, `aad561c`, `e03f4cc`, `a34e41b`. `6e83968` has a family line accepted by the real hook. Three repair commits fail per-commit whitespace checks. Preserve measured history; prepare a new FF series from `u2/next` with repairs folded, compare full trees, qualify the exact final SHA. No rewriting RC refs, accepting unmeasured families or bypassing the hook. G2 establishes measured integration; G4 remains the owner tag gate.

## Exactness gate (revised 2026-12-07)
Free-running greedy text is not an exactness measure on this stack: identical sequential requests on one idle engine match only 4–6/12
(adaptive verify width and radix hits change kernel shapes; NVFP4 decode KV vs prefill KV adds up to ~3 nats on rare tokens), while the
decode path itself emits target top-1 (5/543 mismatches, all exact ties) — greedy is honored. Replace token equality by teacher-forced
scoring (`tools/u2_tf_logprob.py`) of the pinned A1 sequences: a same-engine repeat must be bit-identical (Δ=0), and A vs B report top-1
agreement plus mean/p99/max |Δlogprob|. Exact families must match A05 within the A-vs-A noise floor; free-running equality stays informational.

## Measurement cadence (revised 2026-12-07)
Short iterations screen a head: health, flag/marker checks, kernel trace, C1/C8 (include C2/C4 while unresolved), teacher-forced repeat, GSM8K. An iteration cannot grant G2. RC4's one matrix divided by **all four** committed A medians gives **1.009 / 0.900 / 0.988 / 1.021 / 1.000**. Medians from `bench/runs/g2-a{1,2,3,4}/*/*/run-1/results.json` (`concurrency[0].aggregate_tps`) are 245.079 / 360.592 / 508.207 / 590.178 / 652.526. A1 C2=321.328 is a real observation; neither discard RC4's low C2 nor select A1 as its comparator.

**G2 qualification protocol (freeze before collecting evidence):**

1. Freeze checkpoint/image/engine/overlay/Cake hashes, benchmark driver revision/corpus/session cap, warmup/cache regime, matrices, trace recipe and analysis rule. Quiet window; 48/48 at C1/2/4/6/8 for every arm, healthy boots, no OOM. Identify cap-limited C6/C8 as offered load. Compare products across different images; no single-kernel attribution from whole-product throughput. A05 boots are control windows only.
2. On the same immutable final B use balanced A/B boot pairs (AB and BA; `ABBA` blocks). Keep every eligible run; store per-boot aggregate throughput, acceptance, steps/s and cache/width mix. Keep the ≥0.99 point **and** lower 95% bound per level. Unit of replication is the paired boot, not the 48 overlapping requests. Predeclare method, pairing and sample size: e.g. four independent `ABBA` blocks, eight independent pairs if design/boot reset supports it; second-smallest B/A pair ratio is a conservative one-sided 95% lower bound for the median paired ratio (96.5% coverage under independence). Also require ratio of arm medians ≥0.99. With only four pairs even the minimum gives 93.75%, not 95%; if block correlations invalidate pair independence use independent blocks or enlarge the fixed design before running. Crossing = inconclusive, keep the head on HOLD. No optional stopping or C2-only waiver; a new confirmation batch has a frozen plan. Old B, RC3, RC4 and RC5 are never pooled.
3. Require both pinned suites (250/250 each, zero errors, ≤4 fewer correct per suite versus the preselected control), and TF on **all 12 IDs / 447 reference positions**, no duplicate ID, missing top-1, missing/nonfinite logprob or truncated row. Require B repeat exact, top-1 and mean/p99/max drift within the independently established A/A floor. `u2_tf_logprob.py compare` success status alone enforces no such thresholds. A4 repeat is bit-exact; RC2 vs A4 = 425/447 top-1, mean .0631 / p99 .7573 / max 1.551 nats. Equal to old B is not A05 parity. Diagnose by prompt/position/path; validate cold cross-boot A/A and a decode/verify golden (TF is a **prefill**). Any different product tolerance needs an owner decision *before* qualification.
4. P16: reject missing/empty/ambiguous traces; verify SHA, phase, exactly 60 comparable C1 spec steps, graph/eager state, shapes/verify widths and work before comparing. Record spans separately from overlapping kernel busy time. `u2_kernel_parity.py:10–39` can pass two empty inventories and ignores reduced nonzero call counts; truncating/demangling can collapse distinct tactics. Pin expected profile-active routes (including Cake, VT pre-mask/prologue, router and shared join), counts per eligible layer/step, variant/shape and fallback; test empty, partial, one-of-many, wrong phase, normalized-name collisions and exact self-comparison. Missing/reduced eligible route or an unexplained slowdown blocks; exact replacement/fusion needs a named scoped mapping, output oracle and latency evidence. A source-name waiver is never a kernel waiver.

**G2 streamlining (architect audit 2026-12-09):** A05 (~245 tok/s C1) is a parity control, not the speed target (HyperBurst v4/v5 is at 350–400+ tok/s). Do not spend 16 reboots (4× ABBA) proving 0.99× parity on a 245 tok/s intermediate head. On the clean P18 FF head, qualify G2 with: (a) mandatory multi-concurrency JIT warmup (`C1/C2/C4/C8`) before timed runs so Triton/JIT autotune never skews C2; (b) **1–2× balanced ABBA** at C1/2/4/6/8 (48/48, ratio ≥0.99); (c) matched C1 trace (`record_shapes=1`, 60 steps) via `u2_kernel_parity.py`; (d) canonical v2 `thinking=off` accuracy + fail-closed `u2_tf_logprob.py` repeat/compare. Reserve the heavy 4× ABBA statistical qualification for **G3/G4** on the fast `U2-3` stack. Note: rootless podman `RLIMIT_MEMLOCK` clamp is expected host behavior — do not add `--ulimit memlock=-1`.

**G2 interpretation (2026-12-10):** retain the `38f758db5c39` throughput/quality observations. One ABBA has two pairs and no qualified 95% lower bound. A1/A2 and B repeats were bit-identical; 425/447 is **A05 vs U2**, not an A/A allowance. The saved cross-product PASS does not reproduce with the B1 command's rounded thresholds (see [audit](reports/U2-astra-review-2026-12-10.md)). Preserve that discrepancy. For new exact features require same-product stock controls and target decode/verify as well as prefill TF. Freeze full-precision limits, comparator revision and inputs **before** measurement; never derive a tolerance from the candidate result.

## Phase U2-3 — Speed, modernized after 2026-12-09 ecosystem audit
The 12-09 [donor inventory](reports/U2-architect-audit-2026-12-09.md) remains the source list. Its MoE-first order and comparison to old G2 numbers are **superseded**. Correctness + provenance first; qualify stock on the corrected descendant of `c08b7c1af70` and profile that same head before choosing speed work. Measure startup separately. G3/G4 use same-config stock and balanced independent boot evidence; G4 requires owner approval after soak.

**Target:** 350–400+ **C1 aggregate output tok/s** on the pinned BetterBench workload, exact target and no C2–C8 regression. At the old 241.3 reference this would require 1.45–1.66×, or 31–40% less wall time/output token at fixed work and acceptance. Recompute from headless stock. Report decode median separately; a donor number without the same workload, profile, cache and token definition is not a baseline. Rank each lever by critical-path time saved and accepted output/step; credit overlaps only once.

| ID | Family / Source | Target lever |
|---|---|---|
| U2-PROV / U2-COR | Redacted runtime/binary + traffic provenance; B01/B03/B04/C02 correctness, argv redaction and donor notices. CPU gates + independent review before next release; run regression cases in its stock arm. | Trustworthy control and target verification |
| U2-30-stock / U2-30 | Same SHA stock CUTLASS (LOWM=0), headless reserve, fixed exact config, warmup + repeated full matrix. Profile C1/C8 prefill/draft/verify separately on the existing FI `0.7.5.post1`. The earlier combined FI `0.7.6.post1` upgrade and upstream `2b71d22..aedbce50` picks get a later separate A/B. | Measured time budget and ranked levers |
| U2-31a/b/c | `29c4bb9f90d` low-M MoE only. Safety → stock numerics → realistic stock kernel timing. Default off; enabled paths HOLD-REWORK until all three pass. | Win in a measured M band, then prove e2e gain |
| U2-31d/e | Independent draft-fast/WHILE + W=32 hybrid PLD, and v5 dense decode. Inventory consumer, fallback and target semantics per hunk. | Draft cost/acceptance or dense ms/step, as traced |
| U2-32 | **Lesilva/Quasar `v0.19.9` exact SM120 kernels** (`Lesilva/quasar` `314b87b`: bit-exact fused `qf_moe_tc.cu`, `0009` in-place NVFP4 QSA decode, `0011` GDN verify `BV=8`, `0013` HC boundary fusion, `0014` SM120 sparse prefill+router, `0023` B12x prefill MoE, `0029` FP4 tile-union QSA prefill) | Prefill, QSA decode, GDN verify, exact MoE |
| U2-33 | **Local H4 MTP head qualification** (`/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local-H4` + `MTP-H4`, exact target verification) | Higher accepted tokens/step |
| U2-34 | **Startup & VRAM bundle** (HyperBurst fast startup + Quasar `0015` + `P24`/`P10`; C02 selector correctness moved to U2-COR, timing stays here) | Boot latency & KV headroom |
| U2-35 | **HC exact fusion (`P20` H2 and the two HC Triton deferrals)** + router/in_proj_ba/PLE small BF16 GEMV + MXFP8 act-quant fusion + wide-verify; earlier `B01..B06` grouping superseded by U2-COR/B06 disposition | Residual decode overhead |
| U2-36 | KV/Mamba capacity ledger + long-prefix continuation tests. Old G2: 317248 KV tokens, 40 Mamba slots, max-running 8. Test which resource binds; keep pool/graph/admission changes out of decode A/B. | Reusable prefix depth, recompute, TTFT and completed work at sustainable concurrency |

## Phase U2-4 — Lossy opt-in profiles (labelled, separate benches)
Pruning, GDN-NVFP4, HC-FP8, HyperBurst `SGLANG_PLE_Q4` & `SGLANG_THINK_GUARD`, low-M v3 dynamic global scale, Quasar `0031` dynamic FR-Spec — never in exact profile.

## Phase U2-5 — HiCache/NIXL
Port `t1/hicache-nvfp4` + Quasar `0017/0021/0026/0032` (NVFP4 HiCache + Mamba prompt-end checkpointing) + `rc2` + Penny `#193–207` after `U2-3` LKG. Must demonstrate KV **and** Mamba restoration across device/host/storage with exact output and reduced recomputation before increasing admission.

## Recurring
- Upstream merge into `u2/next` weekly (or on relevant SM120/NVFP4/Qwen4 PRs), CPU tests + smoke ABBA. Note: Pennyroyal 3.2 (`4742b8e40e2`) has no new engine commits after 2026-12-05; Triton `3.8.0` is not a bottleneck because SM120 MoE/decode hot paths are native CUDA C++.
