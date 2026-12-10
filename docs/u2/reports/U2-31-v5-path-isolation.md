# U2-31 v5 Path-Isolation Fix

## Problem

The persistent-only end-to-end screen enabled both the persistent M<=8 path and an unintended
`v2_w4a16` fallback for M>8. A 20-step live torch-profiler capture proved the unintended path:

- 980 `hb_fp4moe::fc1_unified_wk_2d_kernel` invocations, 1054.033 ms total
- 980 `hb_fp4moe::fc2_unified_2d_kernel` invocations, 527.894 ms total
- server logs showed `v2_w4a16` at M=9,12,16,20,24,28,32

Therefore the persistent microbenchmark was not representative of the serving graph: most
large verify matrices still used the slow v2 custom path even though persistent mode was selected.

## Fix

Engine commit `6d9696f0fd5` adds strict path selection:

- persistent-only: persistent M<=8; stock runner above M=8
- v3-only: stock runner below the v3 minimum; v3 at/above the minimum
- both v5 switches: persistent for the low band, stock for any gap, v3 for the high band
- neither v5 switch: preserve the legacy v2 path

## CPU proof

```text
test_cpu_opt_in_paths_do_not_silently_fall_through_to_v2 ... ok
test_cpu_module_import_and_disabled_default ... ok
test_cpu_eligibility_rejects_without_loading_extension ... ok
test_disabled_path_falls_back_before_extension_load ... ok

Ran 4 tests in 7.949s
OK
```

`git diff --check` and `compileall` also passed.

## Isolated persistent sweep

The measured CTA count and PDL do not explain the serving regression. At M=8, isolated persistent
time was 0.3517 ms at 188 CTAs, 0.2939 ms at 282 CTAs, and 0.2387 ms at 376 CTAs; PDL changed
it by less than 0.002 ms. The problem is the unexpected v2 fallback in serving, not CTA count or
PDL.

## Evidence

- Live profile: `/srv/llm-cache/speedy/u2/a2bb0b9d542f/logs/persistent-profile-c1/`
- CTA sweep: `/srv/llm-cache/speedy/u2-hb31-v5-dev/cta-sweep.log`
- Engine commit: `6d9696f0fd5c6fdc9a155e629edd367e7f1c326c`

## State

CPU isolation fix is landed. End-to-end persistent C1/C8 and parity remain pending on the new
immutable candidate; v3-only remains a separate pending gate. Production serving remains
stock-path with `SGLANG_SM120_LOWM_MOE=0` after experimental measurements.
