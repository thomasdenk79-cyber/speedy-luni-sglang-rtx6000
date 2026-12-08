# RC2 short suite (u2/parity-rc1 b848f72ac89, 2026-12-07/08)

Content: 299b6b8 + U2-P01..P05 (P05 partial), P07 preload, P08 version, CUTLASS OOM split fix (2f8d721).
Tools: shared-tree bench-run.sh (same method as G2 arms). `bench/runs/u2-rc2` used newer origin/main tools and is NOT comparable.

| Level | RC2 tok/s | A median (A1–A4) | ratio | B median |
|---|---:|---:|---:|---:|
| C1 | 229.7 | 245.0 | 0.94 | 215.7 |
| C2 | 358.1 | 362.6 | 0.99 | 350.5 |
| C4 | 514.8 | 508.2 | 1.01 | 495.0 |
| C6 | 589.7 | 590.3 | 1.00 | 583.1 |
| C8 | 668.8 | 652.5 | 1.02 | 648.6 |

- Accuracy: GSM8K 244/250, MMLU 219/250 (gate PASS).
- Teacher-forced logprobs: repeat Δ=0 (bit-exact); vs A4 top-1 0.951, identical to B4 → parity ports change no numerics.
- Flag parity: 0 unwaived UNREAD; markers 0 unwaived MISSING.
- C1 analysis: tokens/step RC2 3.82 vs A4 3.70 (acceptance not the cause); spec steps/s 71.1 vs A4 76.3 vs B4 67.9.
  Parity recovered ~60% of the per-step gap; the remaining ~7% step time is U2-3 profiling work (nsys of one C1 decode step A vs RC2).
- Incidents: RC1 crashed on CUTLASS OOM split contract (fixed 2f8d721); first boot per SHA JITs FlashInfer fused MoE ~40 min (cache keyed by SHA path; copying the cache dir does not help → content-keyed FI cache is a follow-up).
