# U2-A06 R3 HP preflight review

- Reviewer: `hp/qwen4-35b`, bounded direct OpenAI API; MAI orchestrator rechecked each claim
  against the exact immutable trees.
- Inputs: `38e3fde2113` vs REF `0bacb363cf5`, scheduler/managers delta; no writes to U2.

## Verdict

**PASS for R3 with ownership exclusions.**

The HP initial suspicion that `refresh_deep_gemm_layout_memory_budget()` was newly narrowed to
draft-configured ranks was disproved: the identical
`model_execution_config(ModelRole.DRAFT) is not None` guard and call exist in both U2 and REF.
It is not an A06 port hunk and must not be hoisted.

The real A06 scheduler delta is limited to:

- call `draft_worker.validate_dl_length_storage()` when present;
- wrap target/draft graph capture in `graph_capture_gc_phase()`;
- retain the existing target → DeepGEMM budget refresh → draft order unchanged.

`graph_capture_gc_phase` must be ported with R2 before the scheduler wrapper lands. The
`validate_dl_length_storage` producer belongs to later A09 SPEC; the `getattr` consumer safely
ports now.

Keep A04 `pb_recovery_fence` behavior and upstream step-span behavior when reconciling manager
hunks. Do not pull front-timing launch markers or C05 GC/loader behavior into R3 merely because
they occur in the same full-file REF diff: `_front_timing.py` is owned by startup/C01, while
orphan runtime environment keys remain governed by their first consumers.

Required CPU proof: compile/import every touched manager; the pinned `unittest` manager suites;
A05 MODEL regressions; A04 QSA suites; and `git diff --check`. GPU proof remains target/draft graph
capture at G1.
