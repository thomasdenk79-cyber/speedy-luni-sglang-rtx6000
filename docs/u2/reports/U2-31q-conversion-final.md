# U2-31q conversion fast-path report

## Identity

- Parent: `c9761b7670736e6bc6528d5b6bf2236b257f18e7`
- Commit: `c0deb365275464171a988dd492faeecf9029133c` on `u2/upstream-20261211`
- Image: `13a05020f335` (`localhost/speedy-nightly-base:47c790c8`)
- Diff SHA-256: `a86583d2a9074f1a5541322daf9a750d3e9347490a46a947908da71d157072f0`
- Built `.so` SHA-256: `db511af456cdbcef83f5339ed1a54ed80085a07a93f44ef8a7a85db572c7ec83`

## Scope

- SM120 `cvt.rn.f16x2.e4m3x2` conversion path with existing `<1200` software fallback unchanged.
- Test-only `--test-bindings` build switch; production binding remains absent.
- Exhaustive 65,536 E4M3-pair BF16 bit oracle, including signed-zero and NaN policy encodings.
- Stock parity coverage adds M=5 and M=9; CUDA graph adds M=8 boundary.
- No FC2 or production dispatch hunk is included. Donor register-direct FC2 remains rejected.

## Gates

- `git diff --check`: PASS.
- `py_compile`: PASS.
- `ruff --select I`: PASS.
- Final test extension build: PASS (`final2-build.log`).
- Isolated GPU suite: 7/7 PASS in 7.706 s (`final2-suite.log`).
- HP independent review of actual final diff: P0 none, P1 none; P2 naming/type-punning comments. Naming comment fixed in final rebuild.
- MAI review: production FC2/dispatch unchanged; exact conversion gate passes all 65,536 pairs.

## Decision

`HOLD-REWORK` remains the serving state for the LOWM route as a whole. This conversion/test commit is landed independently, but `SGLANG_SM120_LOWM_MOE=0` remains required until stock-oracle performance and full C1/C4 e2e qualification pass.
