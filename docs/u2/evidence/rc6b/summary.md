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

## Repeat isolation

The initial C4 result was an outlier, not a persistent P14/P21/P23 regression. Two immediate same-boot repeats at identical identity were 524.7 and 513.0 tok/s. Across 439.7/524.7/513.0 the median is 513.0, or 1.009× A05. No RC6b C4 path change is justified by this data.

C2 shows the same first-run transient: 343.6/361.5/370.4, median 361.5 = 1.003× A05. C6 is 578.0/514.1/599.4, median 578.0 = 0.979×; C8 is 637.5/577.9/651.7, median 637.5 = 0.977×. The middle repeat at each of C6/C8 is the slow outlier, with correspondingly worse TTFT (241.9 ms and 213.9 ms), so G2 still needs ABBA/CI rather than a single-screening verdict.

A C4 torch-profiler trace was captured under four concurrent requests: 149,391 GPU events, 1,224.85 ms busy. The largest family was CUTLASS grouped GEMM (375.44 ms), followed by MXFP8 GEMM (230.64 ms); both scale with concurrency and are not unique P14/P21/P23 additions. P14's runtime opt-ins (`SGLANG_ROUTER_GEMV`, `SGLANG_SHARED_GATE_EARLY`, `SGLANG_HC_APPLY_MIX_FUSED`) are unset/default-off in the measured container. P23 `SGLANG_DRAFT_LOGITS_OUT` is also off. Thus the measured C4 path cannot be attributed to those P14/P23 consumers. P21's verify-tail length is the only active correction, but the repeated parity point refutes a persistent C4 regression from it.

**Performance conclusion:** point medians pass A05 at C1/C2/C4, while C6/C8 remain 2.1–2.3% below and require the formal control series. G2 remains blocked by exactness and kernel family FAIL, not by the original C4 point.

## Correctness

- GSM8K: 245/250 (98.0%), within the A05/G2 screening range.
- MMLU: 220/250 (88.0%), within the A05/G2 screening range.
- Teacher-forced logprobs against G2 A4: 447 positions, top-1 agreement `0.9507829977628636`, mean absolute delta `0.06308942315496219`, p99 `0.7573206424713135`, max `1.5509612560272217`.
- Exactness remains a blocker: the logprob signature is unchanged from RC4 and is far from the A05-vs-A05 repeat oracle (top-1 447/447 exact).

## Decision and failure mode

**HOLD-REWORK for G2.** RC6b fixes the RC5 graph-capture boot failure and proves C1, but the P14/Astra integration does not satisfy full throughput parity. Relative to RC4, C2 improves while C4–C8 regress; the largest gap is C4.

The hardened C1-profile comparator is also HOLD: reference busy 940.2 ms versus candidate 915.6 ms, with `RESULT FAIL 2`. Generated CUTLASS tactic names are normalized into consumer families, leaving a 4.3 ms slower fused sigmoid/multiply family and a 2.4 ms slower MXFP8 quantization family. New `kernel_mha` and `_gemv_kernel` calls are reported but do not alone fail the inventory gate. These findings are diagnostic, not a G2 PASS; the total busy-time advantage does not override family-level regressions.

Next proof is a C4 trace comparison against A05 and RC4. Isolate P14 router/R6/R7 and the P21/P23 consumers by family/runtime flag before changing kernels. No family is dropped for slow behavior. Numerical exactness and the hardened kernel-parity gate are still required before a release-candidate G2 run.

## Evidence

- `boot-server.log`, `boot.tsv`, `boot-result.env`, `first-inference.json`
- `smoke.json`, `quiet.json`, `review-gate.txt`, `run.log`
- `../../../../bench/runs/u2-rc6b/`
- `../../../../bench/runs/2026-12-08-u2-rc6b-accuracy-nvfp4/`
- `tf-logprob.jsonl`, `tf-logprob-vs-a4.json`, `metrics-after.txt`
- `kernel-parity-a05.txt` and `../p09/traces/rc6b/1796754377.2847493-TP-0.trace.json.gz`
- C4 trace: `../p09/traces/rc6b-c4/1796754617.786458-TP-0.trace.json.gz`
- Same-boot repeats: `../../../../bench/runs/u2-rc6b-r2`, `u2-rc6b-r3`, `u2-rc6b-c2-r2`, `u2-rc6b-c2-r3`, `u2-rc6b-c6-r2`, `u2-rc6b-c6-r3`, `u2-rc6b-c8-r2`, and `u2-rc6b-c8-r3`
