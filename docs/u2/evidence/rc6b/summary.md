# U2 RC6b screening result

- Candidate: `9dbd74c2238141aae65389b50d528d5e7658f95d`
- Base: `af5b8ace6984002fbf45391b80c7886e81fd1018` (RC5, boot-failed)
- Review: MAI plus independent local reviewer, PASS/PASS
- Boot: PASS on `speedy-prod`, port 30000
- Smoke: 20/20 requests complete
- Profile: `WA_MEM_FRACTION=0.85`, display reserve 4.2 GiB, warm cache, `OEA=0`, all parity opt-ins at their canonical exact values

## Short benchmark matrix

A05 reference medians are the four approved control boots. RC6b values are the qualified 48/48 point medians from this screening boot.

| Level | A05 median tok/s | RC6b tok/s | Ratio | Result |
|---:|---:|---:|---:|---|
| C1 | 245.08 | 250.3 | 1.021 | PASS point parity |
| C2 | 360.59 | 343.6 | 0.953 | HOLD: below 0.99 |
| C4 | 508.21 | 439.7 | 0.865 | HOLD: material regression |
| C6 | 590.18 | 578.0 | 0.979 | HOLD: below 0.99 |
| C8 | 652.53 | 637.5 | 0.977 | HOLD: below 0.99 |

This is one screening boot, so ratios are point estimates and are not a G2 confidence-interval result.

## Correctness

- GSM8K: 245/250 (98.0%), within the A05/G2 screening range.
- MMLU: 220/250 (88.0%), within the A05/G2 screening range.
- Teacher-forced logprobs against G2 A4: 447 positions, top-1 agreement `0.9507829977628636`, mean absolute delta `0.06308942315496219`, p99 `0.7573206424713135`, max `1.5509612560272217`.
- Exactness remains a blocker: the logprob signature is unchanged from RC4 and is far from the A05-vs-A05 repeat oracle (top-1 447/447 exact).

## Decision and failure mode

**HOLD-REWORK for G2.** RC6b fixes the RC5 graph-capture boot failure and proves C1, but the P14/Astra integration does not satisfy full throughput parity. Relative to RC4, C2 improves while C4–C8 regress; the largest gap is C4.

Next proof is a C4 trace comparison against A05 and RC4. Isolate P14 router/R6/R7 and the P21/P23 consumers by family/runtime flag before changing kernels. No family is dropped for slow behavior. Numerical exactness and the hardened kernel-parity gate are still required before a release-candidate G2 run.

## Evidence

- `boot-server.log`, `boot.tsv`, `boot-result.env`, `first-inference.json`
- `smoke.json`, `quiet.json`, `review-gate.txt`, `run.log`
- `../../../../bench/runs/u2-rc6b/`
- `../../../../bench/runs/2026-12-08-u2-rc6b-accuracy-nvfp4/`
- `tf-logprob.jsonl`, `tf-logprob-vs-a4.json`, `metrics-after.txt`
