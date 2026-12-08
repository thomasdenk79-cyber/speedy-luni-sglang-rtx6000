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

## Ground rules
- **Only dev stream:** `u2/next` (worktree `speedy-wt/U2`) = U1 (`u1/sm120` 54268da) + upstream/main merges. Upstream merged regularly (merge commits, no rebase).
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
Waived (not parity): HiCache `SGLANG_HICACHE_*` → U2-5; OEA `SGLANG_OEA_*` and singleton prune → U2-4 (lossy); ~~`FLASHINFER_MOE_PACK_GROUPS` is read by the FlashInfer CUDA overlay~~ (false until U2-P12); `SGLANG_QSA_META_PAGE_PARALLEL` is subsumed (U2 always page-parallel).
**RC2 result (2026-12-08, `u2/parity-rc1` b848f72, `evidence/rc2/summary.md`):** C2–C8 at 0.99–1.02 of A05, C1 0.94 (was 0.88), accuracy and teacher-forced numerics equal to B. Acceptance is not the cause (3.82 vs 3.70 tokens/step); the remaining gap is ~7% spec-step time → **U2-P09: nsys one C1 decode step A05 vs RC2, attribute per kernel, port or fix the delta** (first card of U2-3). Also: U2-P10 content-keyed FlashInfer JIT cache (first boot per SHA costs ~40 min), U2-P11 RC1 lesson: CUTLASS OOM split returned tensor (fixed 2f8d721).
**Gate (binding from now on):** before every candidate boot, `u2_flag_parity.py env` must have zero `UNREAD` without a waiver; after boot, `markers` must have zero `MISSING` versus the A05 log. Integration: merge P01–P05 into one candidate branch, one boot, short suite (below).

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
| U2-P13 | u2/p13-vt-moe fce97e9 | VT verify-tail MoE mask (`verify_moe_context`, `mask_verify_tail_`) | trace: fc1/fc2 59.5/32.1 vs A05 43.8/23.9 µs on identical kernels = tail rows routed | review PASS; RC4 short suite running |
| U2-P14 | u2/p14-router 425c7fc (A) + R7 + R6 | (A) root cause: `router_gemv` emits fp32 logits so `softmax_fast32` (bf16-only) never matched → `route_warp`; router logits `bf16_gemv` + `softmax_fast32` order; (B) A05 qwen4_exp pending-apply loop: R6 `SHARED_GATE_EARLY`, H2 `HC_LAYER_APPLY_FUSED`, R7 `HC_APPLY_MIX_FUSED` (flags exported =1 but no model caller in U2) | trace: ≈+23 ms/60 steps (`_router_gemv` + `route_warp` + `_fused_gate_sigmoid_mul_add`) | implementing |
| U2-P15 | launcher | provision Cake package per SHA (build from FlashInfer v0.7.4, `scripts/cake_qsa/build_cake_qsa_sm120.py`) and fail boot if `SGLANG_QSA_NVFP4_DECODE=cake` cannot load | RC3 needed a manual build | todo |
| U2-P16 | tools | land `tools/u2_kernel_parity.py` + A05 reference trace; make it a switch gate | this review | landed with this plan |
| U2-P17 | overlay | G1 pack: restore `num_groups` if fused prologue declines (reviewer finding 6, latent, also in A05) | review | todo (P2) |
**Stack integrity (review 2026-12-08):** linear `u2/next` 09ce273 → … → fce97e9 (138 commits), no reverts, no lost hunks (`git cherry` of side branches = 0).
Non-bisectable commits (near-empty trees from a misconfigured private index, repaired later by 2100fd7/52c6066/491de76): **804167b, 1b0b05c, fb5bc7f, aad561c** — `git bisect skip` them.
Open hygiene (U2-P18, P1, before G2 ACCEPT): register family `QFN-U2-PARITY` in `patches/families.yaml` (21 commits carry it; engine pre-push refuses unknown families),
add a trailer for 6e83968 (A06 R4), and promote families to ACCEPT only with G-gate evidence (status.md "ACCEPT" for A-cards means CPU/review ACCEPT, not family ACCEPT).
Lesson: A05/A06/A09 card ACCEPTs passed incomplete ports, so the kernel-parity gate above is mandatory for any port card.
| U2-P20 | after RC5 | H2 `HC_LAYER_APPLY_FUSED`: new boundary residual-update kind (`outlives_layer=True`) carrying the pending apply into the next layer's `read_attn_input` → `combine_then_mix`; forced plain combine at PLE/last/PP edges (A05 qwen4_exp :2095–2392). Architect-approved design; sized after RC5 kernel-parity residual | todo (P1 if residual ≥ 1% C1) |
| U2-P19 | misc | `layers/hc_mix2_triton.py` missing while `hyperconnection.py` imports it (`HC_MIX2=1` would crash; off in G2); A05 NVFP4-KV guard for `SGLANG_OPT_TRITON_DECODE_ATTN` (`server_args.py:6792`) missing | consumer audit | todo (P2; guard is P1 correctness) |
**Waiver corrections (consumer audit):** `SGLANG_FI_PINNED_SLAB` is read nowhere in U2 (OEA overlay lacks it) → reason is "OEA dropped, U2-4"; `SGLANG_QSA_META_PAGE_PARALLEL` is still env-gated in U2 `qsa/graph_metadata.py:35-51`, not unconditional.
**Branch rule:** candidates stack linearly `u2/parity-rc1` → p12 → p13 → p14; after G2 ACCEPT the head fast-forwards `u2/next`. No parallel parity branches off older bases.

## Exactness gate (revised 2026-12-07)
Free-running greedy text is not an exactness measure on this stack: identical sequential requests on one idle engine match only 4–6/12
(adaptive verify width and radix hits change kernel shapes; NVFP4 decode KV vs prefill KV adds up to ~3 nats on rare tokens), while the
decode path itself emits target top-1 (5/543 mismatches, all exact ties) — greedy is honored. Replace token equality by teacher-forced
scoring (`tools/u2_tf_logprob.py`) of the pinned A1 sequences: a same-engine repeat must be bit-identical (Δ=0), and A vs B report top-1
agreement plus mean/p99/max |Δlogprob|. Exact families must match A05 within the A-vs-A noise floor; free-running equality stays informational.

## Measurement cadence (revised 2026-12-07)
Full ABBA ×8 only for a release candidate (G4). Parity/speed iterations use a short suite on one boot: health, flag/marker parity,
C1 and C8 (48 req), teacher-forced logprobs, GSM8K 250. Compare against the G2 A-arm medians (A1–A4) instead of re-booting A05 each time.
C6/C8 are offered load with `max_running_requests=8` and the bench session cap 4; label them cap-limited.

## Phase U2-3 — Speed, by profile weight (re-profile U2 first: U2-30)
| ID | Family | Profile block |
|---|---|---|
| U2-30 | Torch profile C1/C8 on U2 LKG | — |
| U2-31 | Wide-verify (instrument path hits first) | GEMV, BF16 fallback |
| U2-32 | Small-M MXFP8 GEMM tiles / FI tactics | dense GEMM ~26 % |
| U2-33 | GDN Lesilva 0005 + fused draft sampler | GDN |
| U2-34 | HC exact fusion (U1 hc-fused 36e6a81 + T1-hc-exact) | HC |
| U2-35 | Router / in_proj_ba / PLE small BF16 GEMM → GEMV | BF16 |
| U2-36 | MXFP8 act-quant fusion | quant |
| U2-37 | qfuse T≤12 window (HOLD revisit) | MoE |

## Phase U2-4 — Lossy opt-in profiles (labelled, separate benches)
Pruning, GDN-NVFP4, FR-Spec, HC-FP8 — never in exact profile.

## Phase U2-5 — HiCache/NIXL
Port t1/hicache-nvfp4 + rc2 + Penny #193–207 after U2-3 LKG.

## Recurring
- Upstream merge into u2/next weekly (or on relevant SM120/NVFP4/Qwen4 PRs), CPU tests + smoke ABBA.
