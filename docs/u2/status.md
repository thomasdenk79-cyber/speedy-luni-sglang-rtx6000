# U2 card status

> **REDIRECTED 2026-12-12 (owner order, replan):** the U2 card stream is closed; the engine is not discarded. `u2/next` `fe535a818ecd` (exact, 1.0M NVFP4 KV, C1 233.7 / C4 487.1) is the first `serve-lkg` engine for local agents, the exact quality baseline and the fallback base (path B). New direction: hybrid with a measured base switch — see [`docs/plan-2026-12-12.md`](../plan-2026-12-12.md); active cards and state: [`docs/tasks-2026-12-12.md`](../tasks-2026-12-12.md); close-out: `reports/U2-closeout-2026-12-12.md`. The table below is frozen history; do not edit it and do not execute its cards.

Was the single source of truth for U2 card state until 2026-12-12. Only the orchestrator edited this file (via `tools/u2-notes-commit.sh`).
States: `todo` → `running` → `review` → `ACCEPT` | `REWORK` | `ESCALATED` | `HOLD-REWORK`.
Refs: `u2/wip` = original A-card stack; parity work continues linearly on the latest RC. `u2/next` = measured integration only after G2 and family-hook proof; G4 = owner LKG tag. A-card ACCEPT below means CPU/card review, not family ACCEPT.

| Card | State | Model | u2/wip SHA | Report | Note |
|---|---|---|---|---|---|
| A00 | ACCEPT | Opus-launched agent | 09ce273be2d | reports/U2-A00.md | 4 hand-port commits kept |
| A01 | ACCEPT | local/qwen3.8 | 09ce273be2d | reports/U2-A01.md | 444 = 296A+143M+5D; DIFF 9; SAME 11; self-verified |
| A02 | ACCEPT | mai-code-2 draft + Opus signed | 09ce273be2d | reports/U2-A02-draft.md | OPUS SIGN-OFF ACCEPT; 444 paths |
| A13 | ACCEPT | mai-code-2 | n/a | reports/U2-A13.md | 21 families; 4 tests; hook source updated |
| A03 | ACCEPT | mai-code-2#medium | f018975ef34 | reports/U2-A03.md | 3 commits + independent scope review; boot deferred to G1 |
| A03b | ACCEPT | mai-code-2#medium | 4055fbae1a6 | reports/U2-A03b-final.md | 3 commits; direct CPU tests and static gates PASS; G1 boot pending |
| A04 | ACCEPT | mai-code-2#medium | 0e21d33605c | reports/U2-A04.md | 16 pushed commits; B02 PASS; Opus hunk audit; GPU boot at G1 |
| A05 | ACCEPT | local/qwen3.8 | 7fc644bbf98 | reports/U2-A05.md; reports/U2-A05-C5-review.md | MODEL; Qwen PASS + MAI PASS; 108 CPU tests |
| A06 | ACCEPT | local/qwen3.8 (MAI orchestrates) | eed7f5813c3 | reports/U2-A06.md | R0–R6; MAI PASS + local PASS; GPU/T2 remain G1 bundle gates |
| A07 | ACCEPT | local/qwen3.8 (MAI orchestrates) | 614eff5ca18 | reports/U2-A07.md | 7 scoped commits; MAI + independent PASS; routes off; T2 GPU exactness pending |
| A08 | ACCEPT | mai-code-2 (Opus design → MAI executor) | f2d40cbbdf4 | reports/U2-A08.md | 0.7.5.post1 six-file VT/VTOEA overlays; MAI + independent PASS; GPU/T2 remain G1 |
| A09 | ACCEPT | local/qwen3.8 | bd2d1f6880a | reports/U2-A09.md | 16 commits; 163-test battery + rework gate PASS; MAI/local PASS; GPU pending |
| A12 | ACCEPT | mai-code-2 | b1c0a0aa1c9 | reports/U2-A12.md | protected blobs unchanged; 29 CPU tests; MAI + local PASS |
| A10 | ACCEPT | local/qwen3.8 | e00d0085aae | reports/U2-A10.md | 8 commits; 67+16 CPU tests; MAI + independent PASS; GPU pending |
| A11 | ACCEPT | mai-code-2 | c027ea6d6ab | reports/U2-A11.md | 20 REF markers + 5 extractor tests; MAI + local PASS |
| C01 | ACCEPT | mai-code-2 | 1073e515ac6 | reports/U2-C01.md; reports/U2-C01.review.md | CuTe provider 3/3; runner 2/2 + 5/5; CPU print PASS; GPU pending |
| G1 | ACCEPT | orchestrator | 64728c8b620 | reports/U2-G1.md | health + first inference + 20/20 smoke, including 6400-token prefix reuse; no OOM |
| G2 | ACCEPT (streamlined throughput); cross-product exactness unresolved | orchestrator / Astra audit | `38f758db5c39` | reports/U2-G2-38f758db.md; reports/U2-astra-review-2026-12-10.md | Historical A1,B1,B2,A2: 48/48 per level, ratios >0.99, no lower bound. TF 447/447 within product, 425/447 across products; recorded threshold replay fails. Matched quality within 1, full quality/needles retained. Remote `u2/next` points here. |
| P01–P08 | measured RC2, partial | Opus + subagents | u2/parity-rc1 b848f72 | evidence/rc2/summary.md | C1 ~0.94; P04b/P05 startup consumers outstanding; TF repeat exact, cross-arm different |
| P09 | done | Opus | — | evidence/p09/ | MoE layer +29 µs; tactic theory refuted; root causes P12/P13/P14 |
| P06 | ACCEPT (RC3) | Opus | 16bf9c4 | plan.md | waiver was false; Cake runs 720/60 steps |
| P12 | GPU PASS | subagent + review PASS | 16bf9c4 | plan.md | G1 pack groups; RC3 C1 231 |
| P13 | RC4 screening matrix complete | Opus | fce97e9 | plan.md | VT Python mask; FI prologue lengths still missing on this SHA |
| P14 | RC5 candidate | orchestrator | af5b8ace698 | reports/U2-parity-architecture.md | router, R7, R6 + SP guard; distinct from review branch |
| P15 | CPU PASS | architect audit | notes `b7bd074bbf` | reports/U2-architect-audit-2026-12-09.md | atomic Cake staging/manifest/probe + fail-closed boot in `run-u2.sh` (`tests/test_run_u2.py` 4/4) |
| P16 | CPU PASS | architect audit | notes `1d1e7c2a2b`, `66b8559ca6`, `9aa45a2737` | reports/U2-architect-audit-2026-12-09.md | hardened TF gate (3/3), kernel-parity narrow norm + `REPLACE` (19/19), canonical v2 `acc-run.sh`/`acc_eval.py`/`acc_compare.py` |
| P17 | CPU PASS | Astra | 0f87073e59e | reports/U2-parity-architecture.md | fallback rebuilds stock layouts; regression test |
| P18 | ACCEPT (measured integration) | integration owner | `38f758db5c39` (`u2/p18-ff-review2`) | reports/U2-G2-38f758db.md; evidence/p18/38f758db-summary.md | RecoverSSM mask + stock fallback; two passing 60-marker traces, r2 retained as diagnostic. Complete ABBA, within-product TF repeat, matched/full accuracy and needles; see G2 for cross-product TF limitation. |
| P19 | CPU PASS | Astra | 2c3f3e4db84 | reports/U2-parity-architecture.md | R7 exact-off import order fixed, A05 provider supplied; NVFP4 guard already active |
| P20 | deferred (`U2-35`) | Astra / architect | 4445614e98b | reports/U2-architect-audit-2026-12-09.md | off-profile (`MIX2=0`); deferred to `U2-35` HC exact fusion |
| P21 | CPU PASS | Astra | ce406ec22e1 | tasks.md | VT lengths reach single-node CUTLASS; verify prologue/decline on GPU |
| P22 | CPU PASS | Astra + architect | 196f57faffb + `2d6d794b8d2` | reports/U2-architect-audit-2026-12-09.md | four-slot OOM return (`P22`) + `_split_cutlass_moe_input_sf` (`P22b`, 19/19 CPU tests) |
| P23 | CPU PASS | Astra | 5b481cc5a7b | tasks.md | quantized direct logit buffer control and fallback eligibility |
| P24 | deferred (`U2-34`) | loader owner | | tasks.md | target/draft H2D stager scopes record zero copies; startup-only bundle |
| P25a | CPU PASS | architect audit | `66a5d94e8d2` (`u2/p25-audit-fixes`) | reports/U2-architect-audit-2026-12-09.md | QSA `_triton_decode_attn` precedence over `_try_fused_kv_attention` + fail-closed `cake` (6/6 CPU tests) |
| P25b | CPU PASS | architect audit | `d5d115f1a86` (`u2/p25-audit-fixes`) | reports/U2-architect-audit-2026-12-09.md | upstream `#54948` PLE abort `drop_prefetch()` backport (8/8 CPU tests) |
| U2-PROV | running (P0); sampler `0bd19ea23f` + trap fix landed; open: PROV-b manifest hash, PROV-c redaction patterns, PROV-d run-dir dates, .so pinning, sanitize-before-hash, history-rewrite owner decision | notes/tooling owner | `ee12c550cf` notes base | reports/U2-astra-review-2026-12-10.md; reports/U2-PROV-credential-exposure-2026-12-11.md | **2026-12-11:** two admin keys found exposed in 2026-12-09 G2 evidence; both rotated (invalid), 8 files sanitized in working tree, commit gate hardened for JSON/uppercase shapes (`756feab3fc`). Comparator argv/exit persistence landed in `tools/acc-run.sh` (`1465494582`, function-tested, sanitize-before-record). History rewrite needs owner decision (pushguard refuses force-push). Remaining: sanitize-before-hash ordering, loaded `.so` pinning, in-window traffic reconciliation. |
| U2-COR | review PASS, GPU-pending | local/qwen3.8 → independent review | `a4751e2bbff` on `u2/cor` | reports/U2-COR.md | QSA page ceiling, B04 adaptive confidence/rollback, NEXTN min_p tests, argv redaction and donor notices; 67/67 CPU, independent PASS. B03/C02 remain separate before next full qualification. |
| U2-30-stock | todo (P0) | orchestrator | corrected head, LOWM=0 | tasks.md | PROV + COR first. Reserve=0, effective fraction verified; warm + repeated stock matrix, target/quality checks. Old 4.2 GB screens superseded as controls. |
| U2-30 | todo (P1) | orchestrator | same head/image as 30-stock | tasks.md | C1/C8 stock traces after warmup, ranked ms/output token; image upgrade separate. |
| U2-31 | HOLD-REWORK | Opus / Astra | `c08b7c1af70` | reports/U2-31-opus-review-2026-12-10.md; reports/U2-astra-review-2026-12-10.md | LOWM=0. Mixed r1; isolated r2 was `6d9696f0fd5`, aggregate 0.73×/0.72× vs older stock, C8 decode median 0.96×. G2 family ACCEPT covers disabled path only. |
| U2-31a | HOLD-REWORK (safety PASS; persistent timing 11/12 slower) | fe535a818ecd → profile report | | `reports/U2-31a-qualification-2026-12-11.md` | Guaranteed grid progress and stream safety pass; persistent remains default-off pending ≤0.90x stock proof and exact stock parity. |
| U2-31b | todo (P0 before exact claim) | local/qwen3.8 → HP review | | tasks.md | Stock FC scales and outputs, including v3 static sparse-expert branch; W4A16/dyn-gs excluded from exact. |
| U2-31c | todo (blocked on safe, parity-tested route + 30) | local/qwen3.8 → HP review; orchestrator GPU | | tasks.md | Representative graph microbench ≤0.90× stock time in enabled band before paired e2e. |
| U2-31d/e, U2-33 | todo (profile-ranked) | local/qwen3.8 → HP review | | tasks.md | Draft-fast/PLD, v5 dense, H4 draft: independent of low-M MoE; same-target verification. |
| U2-36 | ladder HOLD (owner review); family label resolved (R01 of record, head unchanged); ledger GiB/draft arithmetic corrected | orchestrator → HP review | `QFN-U2-MEMACCT` | tasks.md; reports/U2-36-memory-ledger-2026-12-11.md | Ledger landed from Arm B OOM evidence (10-row failure ladder, fixed boot ledger, chunk scaling). Binding constraint: contiguous free at first long prefill must cover max late alloc + ~170 MiB fragmentation slack. **Result: qualification cap 1.16M** (C1/C4 ×3, 144/144 per level, warm: C1 agg 242.5 med, C4 agg 499.5 med; 1.04M control 240.5/455.7). 1.08/1.12/1.16M smokes pass; **1.18M hard ceiling** (deterministic 80 MiB @ 51.62 MiB free at qwen4_exp.py:2189, two boots). Ceiling break = U2-37d. Family head advance for QFN-R01-MEMACCT pending with U2-37d. |
| U2-37 | in-progress (P0 per owner review 2026-12-11): 37d GPU: 1.18M FAIL at new site (QSA indexer 34 MiB) → cap stays 1.16M, ladder closed; current **37g profile complete** on upstream-rebased `c9761b767073` at 1.0M: C1/C4 ×3 qualified (230.743 / 477.891 med aggregate), C4 first repeat was 373.380 outlier; ranked C1 bottlenecks dense 37.7%, MoE 31.5%, C4 MoE 43.9%, dense 29.9%; QSA only 2.0/2.1% | local/qwen3.8 implement → HP review; orchestrator GPU | | tasks.md §U2-37; reports/U2-c976-runtime-profile-2026-12-11.md | Arm C is not the C4 priority: stock grouped MoE and dense GEMM rank first. **U2-37d LANDED `cef507d17cb`** (in-place PLE terminal add, 8/8 CPU + negative control, Family: QFN-R01-MEMACCT). U2-31q register-direct FC2 is rejected for C_d=80 (+48.7%). Minimal exact-conversion/test delta landed `c0deb365275` on `u2/upstream-20261211`: final isolated build and 7/7 GPU suite PASS (65,536 pair gate), HP actual-diff P0/P1 none. Keep LOWM=0 pending stock-oracle/e2e proof; report `reports/U2-31q-conversion-final.md`. One factor per boot. |
| B01, B03, B04, C02 | todo (COR) | see U2-COR | | tasks.md | Existing min_p consumers need coverage; QSA partial page, linear scales, activation/rollback and shard selection due before next qualification. Other B01 perf hunks remain verify-first. |
| B06 | ACCEPT (port already present) | A09 / independent source audit | `38f758db5c39` | reports/U2-A09.md | `DonorLRUVocab` consumer + REF-identical helper/test. Close duplicate port; opt-in CUDA replay/quality still required for enablement. |
| B05, C03–C06, U2-32/34/35 | todo | see tasks.md | | | Ranked after profile; retain startup and off-profile owners. |
| G3 | todo | orchestrator | | plan.md | Same-config stock; per-family and combined exactness/perf with independent boot replication. |
| G4 | todo | owner | | | tag measured U2 LKG; newest candidate remains :30000 regardless |
