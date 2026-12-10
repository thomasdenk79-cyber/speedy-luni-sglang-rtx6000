# Speedy integration results (2026-12-10)

## Status

**In progress — P1a complete enough to gate ports; Arm B GPU qualification pending.** No Hyperboost/Wide Verify/Grouped QSA/Penny packing change has been enabled yet. The serving path remains stock FlashInfer MoE with custom low-M MoE disabled.

## Identity and invariants

- Engine under qualification: `b54ab2ad8b6d` (`/srv/community-repos/speedy-wt/U2-u31c`).
- Model: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`.
- Runtime profile: NVFP4 target KV, FP8 draft KV, page 64, `max_total_tokens=1400000`, TP1, port 30000, container `speedy-prod`, 3600-second boot budget.
- Owner qualification override: `SPEEDY_WA_MEM_FRACTION=0.92`, `SPEEDY_DISPLAY_RESERVE_GB=0`.
- Custom paths: `SGLANG_SM120_LOWM_MOE=0`, persistent MoE `0`, v3 MoE `0`, donor SM120 SwiGLU `0`, HC MIX2 `0`.
- Admin API key remains environment-only. No secret values are recorded here.
- Landing for launcher forwarding, tests and P1a audit: `f4fbd73106` on `origin/main`, with explicit paths:
  - `container/run-u2.sh`
  - `tests/test_run_u2.py`
  - `docs/u2/reports/U2-P1a-kernel-audit-2026-12-10.md`
- CPU gates: launcher unittest **9/9 PASS**, `bash -n` PASS, `git diff --check` PASS.

## Primary reference

Hyperburst's published 2026-10-27 `flash-next-fast normal` BetterBench 0.6.0 result is the measurement bar: **C1 369.9 tok/s**, **C4 710.2 tok/s aggregate**, TTFT p50 101 ms, 32K prefill 12,796 tok/s. It used public token maps, stock checkpoint MTP head, `CONC=4`, greedy generation and screen off. The source notes disclose that complete raw run files for this comparison were not published. No immutable local Hyperboost image digest has yet been recovered, so a reproduced Arm A remains unclaimed.

## P1a deduplication result

See `docs/u2/reports/U2-P1a-kernel-audit-2026-12-10.md`.

- Wide Verify dense FP8 (`226930aa9de` / `1e968ca96f1`) is absent for 17–128 rows; this is the Arm C candidate.
- The grouped-QSA kernel is already present in B54 through upstream `49b9657aba9`, but declines the active page-64/SM120 shape. `0e0db602754f` is a two-condition dispatch allow, not a new kernel; this is the Arm D candidate.
- Fused GDN verify is active and is not interchangeable with Wide Verify.
- Stock FlashInfer MoE remains active. Hyperboost low-M/v3/persistent MoE changes are excluded by the profile and are not eligible after U2-31c exactness failure.
- Penny 3.2.1 scale packing is missing and requires the complete paired loader, codec, selector and FlashInfer patch. It remains Arm E only.
- Basalt DMTP is a native C++ pack/scheduler cascade (MTP T1 then DFlash2 T2–T7), not a simultaneous Combo-Drafter. It hard-rejects Flash-Next and no compatible Flash-Next DMTP/DFlash2 checkpoint was found. No prototype is justified.

## A/B status

| Arm | Definition | Status | Result |
|---|---|---|---|
| A | Published/reproduced Hyperboost normal | Documentation recovered; local immutable reproduction not established | Reference 369.9 C1 / 710.2 C4 |
| B | B54 Speedy stock, all existing functions | Boot in progress through first-build FlashInfer SM120 compilation | Pending health, smoke and warm 32K C1/C4 ×3 |
| C | B + only missing Wide Verify | Not ported | Pending B profile and exact rows |
| D | C + only Grouped-QSA dispatch missing on page 64 / SM120 | Not ported | Pending C and graph/dispatch proof |
| E | D + Penny 3.2.1 scale packing | Not ported | Pending compatibility and exactness gates |

## Current blocker and exact next step

The B54 stock container is inside its exclusive GPU quiet window and has allocated 1.4M-token NVFP4 target and FP8 draft KV pools. The first-boot FlashInfer MoE module is still compiling, so `/health` is unavailable. Preserve the boot. As soon as `/health` returns, run one inference probe, record runtime identity, then execute Arm B C1/C4 warm 32K with no parallel GPU work. Do not switch code or launch another engine before that baseline is captured.

## Rollback

- Keep the stock B54 engine and stock FlashInfer MoE path.
- Keep custom low-M, persistent and v3 MoE disabled.
- Revert any future one-factor port by removing its launcher flag/commit while retaining NVFP4 KV and the 1.4M cap.
- Do not restore a display reserve or lower the fraction without an owner-authorized, measured qualification result.
