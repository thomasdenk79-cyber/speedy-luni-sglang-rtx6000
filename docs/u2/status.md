# U2 card status

Single source of truth for card state. Only the orchestrator edits this file (via `tools/u2-notes-commit.sh`).
States: `todo` → `running` → `review` → `ACCEPT` | `REWORK` | `ESCALATED` | `HOLD-REWORK`.
Refs: `u2/wip` = executor backup (every commit), CPU-reviewed work and GPU candidate; `u2/next` = measured integration/LKG only, fast-forwarded at G4.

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
| G2 | HOLD-REWORK | orchestrator (Opus) | 299b6b8d2f7 | reports/U2-G2.md | C1 0.88 of A05: dropped A05 features (U2-P); A4 running |
| P01–P08 | done (RC2 live on :30000) | Opus + subagents | u2/parity-rc1 b848f72 | evidence/rc2/summary.md | C1 0.94, C2–C8 ≥0.99; next U2-P09 step profile |
| P09 | done | Opus | — | evidence/p09/ | MoE layer +29 µs; tactic theory refuted; root causes P12/P13/P14 |
| P06 | ACCEPT (RC3) | Opus | 16bf9c4 | plan.md | waiver was false; Cake runs 720/60 steps |
| P12 | GPU PASS | subagent + review PASS | 16bf9c4 | plan.md | G1 pack groups; RC3 C1 231 |
| P13 | review PASS, RC4 measuring | Opus + review PASS | fce97e9 | plan.md | VT MoE tail mask |
| P14 | running | subagent | u2/p14-router | | router path parity |
| P15–P17 | todo | | | plan.md | cake provisioning, kernel gate, pack fallback |
| B01, B03–B06 | todo | mai-code-2 | | | verify-then-port |
| C02–C06 | todo | see tasks.md | | | |
| G3 | todo | orchestrator | | | bulk |
| G4 | todo | owner | | | tag measured U2 LKG; newest candidate remains :30000 regardless |
