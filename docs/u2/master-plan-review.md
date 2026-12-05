# Master plan — review verdict 2026-12-05 (Opus)

> **OWNER DECISION 2026-12-05 (supersedes the T1-base parts below):** engine base = **U1 upstream line**,
> new integration branch `u2/next` (worktree `speedy-wt/U2`) = `u1/sm120` 54268da + merge of upstream/main 2b71d22 (05.12.).
> Reason: U1 measured equal/better than T1 (C1 326–332 vs 309, C8 815–842 vs 815) and gets upstream SGLang/FlashInfer/Triton fixes directly.
> Port into u2/next only what U1 lacks (HyperBurst exact parts, Penny 3.2, FP4-Local/NVFP4-KV if missing) — see `u2-gap.md`.
> T1/A05 stays production on :30000 until u2/next passes the gates (exact ref, ABBA, CUDA graphs, no OOM).
> Phase 0 (cleanup) and Phase 1 (noise floor, ABBA rules) remain valid; Phase 1 measures u2/next vs the exact T1 ref.

Inputs: `notes-review.md`, `external-catalog.md`, `engine-inventory.md` (pending), profile/strategy docs.

## 1. Diagnosis — why it feels like chaos
| Problem | Evidence | Consequence |
|---|---|---|
| 4 base changes in 4 days | T2 → U1 → v3 → T1; old docs have no "superseded" banner | agents follow stale plans (plan.yaml T030–T056 still T2) |
| Too many parallel lines | ~200 branches, 6 open T1 family branches, dirty F05/F08/U1-sm120 | duplicate work (SM120 SwiGLU exists ≥5×) |
| No valid baseline | "exact" ref still had PRUNE_TAU=0.08; single runs; spread 1–2 % | **every 12-05 A/B is inside noise** → no decision was actually possible |
| Evidence not durable | all 12-04/05 bench/runs untracked; staged untracking of reports in main | evidence can be lost by one peer commit |
| Gates miss the active line | engine pre-push guards `speedy/*`, not `t1/*` | the integration branch is ungated |
| Live GPU contention | agents restarted prod | outages, mismeasurements |

Verdict: the technical direction (T1 base, exact families, HiCache last) is right. What failed is **measurement and serialization**, not ideas. More patches now would add noise, not speed.

## 2. Architecture (binding, one page)
- **Runtime:** `t1/next` = A05 `071fe46` + accepted families only. Prod = tagged LKG of `t1/next`.
- **Families:** one branch `t1/f-<name>` each, off `t1/next`, one env flag, stock fallback, `families.yaml` entry (T1-keyed).
- **Sources (read-only mines):** v3/donor, Penny 3.2, Lesilva, upstream SGLang/FI/Triton, U1/rc2/F0x. Never runtime bases.
- **Exactness classes:** E0 bit-exact · E1 ulp/reduction-order · L lossy (pruning, GDN-NVFP4, FR-Spec, W4A16, HC-FP8) — L only as labelled opt-in, never in the exact profile.
- **One GPU owner:** a single bench queue (one agent/me); nobody else touches port 30000 or starts containers.

## 3. Plan
### Phase 0 — Cleanup, no GPU (½ day)
1. Freeze: no new agent dev work until Phase 1 done.
2. Docs: land strategy/plan-t1-next on `main`; superseded banners on architecture-2026-12, plan-v3, concept-v3, v3-tasklist, handover State table.
3. plan.yaml: park T2 tasks (T030–T056), give the 34 status-less tasks a status, add T1 family tasks; patch-watch triage per notes-review §2.
4. Evidence: commit bench/runs 12-04/05 (wrapper.env checked for secrets) on `wip/*` via private index; resolve staged report untracking with its owner.
5. Gates: engine pre-push also for `t1/next`, `t1/f-*`; serve-fast default `PRUNE_TAU=0` (lossy must be explicit); bench-run records env knobs + fixes double-date label; run-fast.sh verifies ignored artifacts (flashinfer-vt, rust .so).
6. Inventory decision (from engine-inventory): one canonical SM120 SwiGLU, archive the rest as `archive/*` refs; dirty F05/F08/U1-sm120 snapshot-verified then retired.

### Phase 1 — Measurement baseline (1 GPU window)
1. True exact T1 ref: `PRUNE_TAU=0 PRUNE_IN_PROLOGUE=0 GDN_QKVZ_NVFP4=0`, C1–C8, 3 repeats → **noise floor** (median, CV).
2. Prod-cfg ref 3 repeats → cost/benefit of the lossy knobs is known for the first time.
3. Rule: A/B = ABBA ×2 minimum; accept if gain > 2× CV and exactness test passes. Small gains (0.5–2 %) are kept when they meet this.
4. Re-run penny32 / qfuse / wide-verify against it (cheap: branches exist).

### Phase 2 — Stability family `t1/f-fixes` (S items, E0)
SGLang #55385, #53163; FI #10149 overlay; Penny `47377f1`; EOS guard / mamba pingpong check. Gate: tests + 1 ABBA (no regression). Merge to `t1/next` → new LKG.

### Phase 3 — Speed, ranked by profile weight
| # | Family | Hits (C1/C8) | First step |
|---|---|---|---|
| 1 | Wide-verify (exists) | GEMV 12/3, BF16 fallback 0/11 | **instrument why neutral**: log verify widths/path hits; claim +31–50 % vs our ±1 % means the path is not taken or shape-mismatched (NVFP4 layers) |
| 2 | Small-M MXFP8 GEMM tiles | 26/22 (largest) | microbench 64-tile/no-split-K at M=1..64 vs current 128; resume `T1-mxfp8` WIP |
| 3 | GDN Lesilva 0005 + fused draft sampler | GDN 4/9 | port, E0 check |
| 4 | Router/GDN in_proj/PLE small BF16 GEMMs → GEMV | part of 0/11 | after #1 shows what's left |
| 5 | HC exact (`T1-hc-exact`) | HC 11/3 | resume only if #1 doesn't cover it |
| 6 | MXFP8 act-quant fusion | 3/2 | later |
| 7 | HB v3 exact (GDN AOT etc., `t1/f-hyperboost-v3-exact`) | startup | merge when gated |
Rule: one family on the GPU at a time; HOLD-REWORK with cause, never drop.

### Phase 4 — Toolchain: FI 0.7.5 + CuTe 4.8 as its own family (overlay re-validation).
### Phase 5 — HiCache/NIXL (`t1/hicache-nvfp4` + rc2 + Penny #193–207), only after Phase 3 LKG.

## 4. Immediate next 3 actions (need owner OK)
1. Phase 0 items 2–5 (docs/gates, no GPU, no prod impact).
2. Phase 1 baseline (≈1.5 h GPU; prod is down only while measurements run, then restored on the same A05).
3. Wide-verify instrumentation (cheap, decides the biggest claimed lever).
