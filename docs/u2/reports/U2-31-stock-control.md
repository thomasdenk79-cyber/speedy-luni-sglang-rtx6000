# U2-31 Stock Control

## Decision

**PASS — stock-path isolation confirmed; U2-31 remains HOLD-REWORK.**

Booting the same `fde4f4ffd0ad0f77733a774f2d1a4fb77ec6ee01` candidate with
`SGLANG_SM120_LOWM_MOE=0` restores baseline-class decode performance. The severe regression
observed in the enabled screen is therefore isolated to the U2-31 custom MoE path rather than
the surrounding U2 candidate.

## Identity

- Engine: `fde4f4ffd0ad0f77733a774f2d1a4fb77ec6ee01`
- Container: `speedy-prod`
- Port: `30000`
- Image: `localhost/speedy-nightly-base:47c790c8`
- Checkpoint: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- NVFP4 KV capacity: 317248 tokens
- `SGLANG_SM120_LOWM_MOE=0`
- No `hb-sm120-lowm-moe` activation logs

## Matched C1/C8 screen

| Run | C1 tok/s | C8 tok/s | C1 OK | C8 OK |
|---|---:|---:|---:|---:|
| G2 B1 accepted baseline | 242.4 | 624.8 | 48/48 | 48/48 |
| U2-31 enabled screen | 40.8 | 61.7 | 48/48 | 48/48 |
| U2-31 stock control | 241.3 | 595.2 | 48/48 | 48/48 |

Stock control versus G2 B1: C1 0.995x and C8 0.953x. This is close enough to confirm that the
~90% degradation is caused by the enabled custom path, while the C8 difference requires no
acceptance conclusion without a same-run stock repeat.

Enabled U2-31 versus stock control: C1 0.169x and C8 0.104x.

## Evidence

- `bench/runs/2026-12-10-u2-31-stock-control-c1-c8-r1/`
- `bench/runs/2026-12-10-u2-31-stock-control-c1-c8-r1/benchmark-identity.json`
- `bench/runs/2026-12-10-u2-31-stock-control-c1-c8-r1/summary.md`
- `bench/runs/2026-12-10-u2-31-stock-control-c1-c8-r1/boot.log`

## Next proof

1. Benchmark the v5 persistent path in isolation at M=1,4,8 and v3 at M=16,32,52.
2. Attribute per-stage FC1, FC2, routing, quantization, and finalization cost.
3. Keep `SGLANG_SM120_LOWM_MOE=0` as the serving default until custom-path performance and parity
   gates pass on the same immutable candidate.
