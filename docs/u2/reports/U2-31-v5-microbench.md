# U2-31 v5 GPU Proof

## Scope

Experimental proof for `a2bb0b9d542` on branch `u2/u31-v5-hb`. This is not family acceptance and
keeps the serving default at `SGLANG_SM120_LOWM_MOE=0`.

## Build

The `sm_120a` extension built successfully as a 6,065,872-byte shared object. Donor inline PTX
conversions unsupported by the installed CUDA 13.1 assembler were replaced with equivalent
portable arithmetic/LUT paths.

## Correctness

- Persistent M=1,4,8 versus v2: PASS.
- Persistent 20-run determinism: PASS at M=1,4,8.
- FP4 TC v3 M=16,32,52 versus v2: PASS within the bounded v3 tolerances.
- FP4 TC v3 20-run determinism: PASS at M=16,32,52.
- Suite runtime: 8.195 seconds.

## Microbenchmark

50 iterations after 10 warmups on RTX PRO 6000 Blackwell:

| M | v2 ms | variant | variant ms | ratio |
|---:|---:|---|---:|---:|
| 1 | 0.452 | persistent | 0.457 | 1.012x |
| 4 | 0.755 | persistent | 0.128 | 0.169x |
| 8 | 1.208 | persistent | 0.239 | 0.198x |
| 16 | 1.042 | v3 | 0.054 | 0.052x |
| 32 | 1.170 | v3 | 0.066 | 0.057x |
| 52 | 1.744 | v3 | 0.085 | 0.049x |

These figures demonstrate a strong isolated kernel reduction but do not prove end-to-end wins or
stock-output quality. The full end-to-end U2-31 v4 path remains `HOLD-REWORK` from the 40.8/61.7
tok/s enabled C1/C8 regression.

## Next proof

Boot the immutable v5 candidate with one path opt-in at a time:

1. Persistent only at M<=8.
2. v3 only at M>=16.
3. Verify path-hit logs, full C1/C8 completion, and stock-output parity before any acceptance.

Evidence: `docs/u2/evidence/u2-31-v5-microbench/`.
