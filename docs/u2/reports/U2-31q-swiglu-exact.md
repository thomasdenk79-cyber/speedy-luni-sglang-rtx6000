# U2-31q donor SM120 SwiGLU exactness gate

## Identity

- Engine: `c0deb365275464171a988dd492faeecf9029133c`
- Parent: `c9761b7670736e6bc6528d5b6bf2236b257f18e7`
- Image: `13a05020f335` / `localhost/speedy-nightly-base:47c790c8`
- Feature flag remains disabled by default (`SGLANG_DONOR_SM120_SWIGLU=0`).
- Log SHA-256: `97c2d5cef0d70c2442ca10fff6ea4da2a62f76ba2ec6aa15d8163061c8823308`

## Gate

```text
test/registered/kernels/ops/gemm/test_sm120_nvfp4_moe_swiglu.py
Ran 4 tests in 2158.277s
OK
```

Coverage includes:

- bitwise output parity against FlashInfer CUTLASS for two expert/hidden/intermediate shapes;
- token counts `1, 2, 7, 31, 32, 33, 128, 333, 512` and input scales `1, 8`;
- skipped experts, hot expert, and all-experts-skipped rows;
- CUDA graph replay parity for three fresh input/routing sets;
- unsupported-input decline paths.

## Decision

Exactness gate: PASS. This does not enable the route or provide speed credit. The next proof remains a same-head, graph-warm, M=1/4-oriented performance comparison and then paired C1/C4 service qualification. The stock CUTLASS route remains the serving default.
