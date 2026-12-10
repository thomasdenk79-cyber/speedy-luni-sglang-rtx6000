# U2-31 v5 Persistent-Only Screen

## Decision

**HOLD-REWORK — functional and path-hit proof passed, but decode performance failed.**

The persistent path executes successfully at M=1, 2–8 and remains isolated from v3, but its
end-to-end decode throughput is too low for acceptance. Keep production serving on the stock
path with `SGLANG_SM120_LOWM_MOE=0`.

## Identity

- Engine: `a2bb0b9d542f0d0eae7559125f844953b3d86f34`
- Container: `speedy-prod`
- Port: `30000`
- Image: `localhost/speedy-nightly-base:47c790c8`
- Checkpoint: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- NVFP4 KV capacity: 317248 tokens
- `SGLANG_SM120_LOWM_MOE=1`
- `SGLANG_SM120_MOE_PERSISTENT=1`
- `SGLANG_SM120_MOE_PERSISTENT_MAX_M=8`
- `SGLANG_SM120_MOE_V3=0`

## End-to-end result

| Run | C1 tok/s | C8 tok/s | C1 OK | C8 OK |
|---|---:|---:|---:|---:|
| U2-31 stock control | 241.3 | 595.2 | 48/48 | 48/48 |
| U2-31 v5 persistent-only | 80.4 | 66.0 | 48/48 | 48/48 |

Persistent-only versus stock control: C1 **0.333x** and C8 **0.111x**. C1/C8 therefore fail
for severe end-to-end decode regression despite successful requests and no OOM.

## Path and correctness proof

- Server logs contain 19 `active persistent_1k` captures for M=1 and M=2–8, including CUDA-graph
  capture and replay paths.
- The extension reported `persistent=1(max_m=8) v3=0(min_m=16,var=0)` at load time.
- All 48 requests at both concurrency levels completed successfully.
- Existing v5 GPU parity/determinism suite remains passing for isolated persistent M=1,4,8, but
  that micro-level proof does not override this end-to-end performance failure.

## Evidence

- `bench/runs/2026-12-10-u2-31-v5-persistent-c1-c8-r1/`
- `bench/runs/2026-12-10-u2-31-v5-persistent-c1-c8-r1/summary.md`
- `bench/runs/2026-12-10-u2-31-v5-persistent-c1-c8-r1/path-hits.log`
- `bench/runs/2026-12-10-u2-31-v5-persistent-c1-c8-r1/server.log`

## Next proof

1. Profile persistent FC1, FC2, routing, quantization, and finalization costs in the serving
   graph, separating CUDA-graph replay overhead from kernel execution.
2. Compare M=1,4,8 persistent timing against the stock fused-MoE stages under the same candidate.
3. Test v3 independently only as a separate `persistent=0, v3=1` gate.
4. Keep `SGLANG_SM120_LOWM_MOE=0` for serving until end-to-end performance and output parity both
   pass on one immutable candidate.
