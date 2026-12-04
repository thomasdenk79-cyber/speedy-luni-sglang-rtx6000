# U1 read-only review

## Scope

Reviewed T2 U1 stack `097455d990b..u1/sm120` (17 follow-up commits), plus `u1/sm120-nstg5@75230500070` and dirty worktrees. `097455...` is the merge of the HyperBoost/A0.5 stack onto upstream; the earlier `96024f...` ancestry is not counted as U1 follow-up. Binding references: architecture sections 1, 3, 5, 6 and T2 tasks T030/T031/T040-T049.

Overall: **HOLD-REWORK**. The native-NVFP4 direction is architecturally right, but the stack is not in upstream-PR form, lacks the required register/branch evidence, contains diagnostic/history commits, has an invalid real SM120 smoke, and the wide-M implementation has a serious prefill-performance hazard.

## Commit review

| Commit | Verdict | Reason |
|---|---|---|
| `097455d990b` | FIX | Merge commit imports the A0.5 stack as a bundle, not one clean family commit; no QFN card/evidence attached. Treat as a T2 bootstrap boundary, then rebuild families from `speedy/next`. |
| `5638d618f1e` | SQUASH | Useful boot/runtime fixes, but mixes unrelated model, graph, cache, detokenizer and a 16k-line FlashInfer overlay port. `tools/flashinfer-0.7.5-port` embeds backup/diff artifacts and makes `git diff --check` fail on trailing whitespace/EOF blank lines. Split by family or drop generated backup copies. |
| `bcb8608c8ff` | SQUASH | One-line SM120 guard removal appears valid and avoids the documented long-prefill OOM, but belongs with the RMSNorm/family commit. Missing focused SM120/numerical test and ABBA proof. |
| `4a885436bda` | FIX | HC seam concept is useful and tests are extensive, but it shares commit history with immediate fixes (`090dc...`) and should be squashed into one reviewed HC family. |
| `090dc4efa8c` | SQUASH | Hardening/topology correction for `4a885...`; good to retain, not land separately. |
| `36e6a814bed` | FIX | Refactors HC combine dispatch and adds tests. Likely okay, but belongs to the HC family; no P3-P8 evidence and wrappers should be checked for CUDA-graph/import/JIT behavior on the actual model. |
| `a0e6d325d14` | DROP | Diagnostic counter/trace infrastructure; not an upstream product patch. |
| `ab9da574ad8` | DROP | Pure named-reason instrumentation; squash only the minimum useful observability into the final functional GDN patch, otherwise remove. |
| `30305614d08` | SQUASH | Functional width-gate fix belongs with the direct-layout feature, not a separate bug chase commit. |
| `3503f65a1a6` | DROP | Shape inspection/debug logging commit. |
| `b582c3fedf3` | FIX | Activates logical `[N,K]` direct layout, but final code has an explicit inconsistency: the check-only branch compares `weight.shape[0]` to output width while the default static branch compares `weight.shape[1]` to both hidden and output width. For this non-square projection that makes the enabled-vs-disabled guard differ. Squash into one GDN commit and cover both `SGLANG_GDN_PROJ_DIRECT_LAYOUT_CHECK` values. |
| `d039f1bbfe4` | DROP | FP8 rejection diagnostics; development-only. |
| `88104624b62` | DROP | Follow-up to development diagnostics; redundant in landing history. |
| `30dcdb17d34` | FIX | Correct direction: reconstruct canonical block-scaled MXFP8 and repack GDN `qkvz` as native NVFP4, avoiding a retained duplicate after `1a...`. However conversion necessarily allocates a full BF16 `[16384,2560]` tensor (~80 MiB) per layer and returns packed copies for all 36 layers before release; startup peak retains ~36 packed sets plus the original MXFP8 population until all packing completes. Prefer layer-streaming with rollback-safe, bounded transient memory. Conversion is once-only but its conversion/quality cost must be documented. |
| `1a08808c0f3` | FIX | Releases MXFP8 `weight`/`weight_scale_inv` and switches the quant method, meeting the “no duplicate weight copies” steady-state rule. Not failure-atomic during the install phase: assignment/deletion can leave the module partially converted if a later owner fails. `_nvfp4_prepared` is set before packing, so a failed optional conversion cannot be retried. Squash with `30dc...`; add CPU tests for failed mid-install/rollback and verify state-dict/loader/TP behavior after replacing a registered parameter. |
| `dab27e44801` | FIX | Chunked BF16 b-a GEMV avoids one result copy, but it loops a low-M/GEMV kernel over wide M. Here b/a is tiny in output width, so benchmark it against a real BF16 GEMM/`mm`; tests only mock call slicing and prove no numerics/performance. Squash into the GDN functional family. |
| `dddafd3294b` | FIX | Intends native SM120 NVFP4 fused MoE SwiGLU and chooses one CTA/SM to reduce queue contention. The recorded real-kernel run at this SHA is **invalid: 0/48 at C1/C2/C4/C6/C8** and all broad prefill depths failed after 2K. No error trace was retained in the benchmark log, so the exact failure is uncertain. Do not land; add kernel numerics across real routing shapes, capture server failure, and run GPU smoke + ABBA. Keep only if upstream #48262 is not already sufficient. |
| `10b8195e963` | FIX | Architecturally aligns with native NVFP4, but removes the bounded row-chunk BF16/GEMM fallback and runs `ceil(M/limit)` W4A16 GEMV launches for **all M**. For `M=8192` and limit 16/32 this means 512/256 full-weight reads and launch sequences per projection/layer: likely catastrophic for large-M prefill. Unit tests assert only slice count. Restore a dequant-to-bounded-BF16 + real GEMM for large M, or implement a true NVFP4 wide-M GEMM, with prefill kernel-time measurements at representative M. |
| `75230500070` | FIX | Opt-in NSTG2=5 is isolated and reasonable as a tuning experiment, but the branch also reverts/removes the 40-line planner test relative to `u1/sm120` through unrelated history. The available `2026-12-04-u1-sm120-nstg5-c1-c8` identity records engine `dab27e44801`, not `752305...`, so it does **not** validate NSTG5. Requires a build at 752305, C1/C4/C8 ABBA, repeat, SM occupancy/shared-memory and numerical evidence. |

## Correctness / design highlights

- **Native NVFP4:** `30dc...` + `1a...` are a good steady-state result: MXFP8 qkvz is replaced, not duplicated, and runtime dispatch writes directly into split qkv/z destinations.
- **Conversion cost:** repacking from MXFP8 still needs BF16 dequantization. This is a load-time hardware/format bridge and must be costed in startup/RAM/VRAM; current all-layer packing is not ideal. Do not describe it as zero-cost native checkpoint loading.
- **Wide prefill:** `10b...` is the highest performance risk. The loop preserves packed weight, but a GEMV loop over 16/32 rows is not a substitute for a GEMM at 2K-64K M.
- **SM120 MoE:** `dddafd...` is not release-qualified. The only “real” run is 0/48. It also changes queue occupancy globally rather than retaining evidence-based autotuning by shape.
- **Debug history:** GDN observe/inspect/diagnose commits (`a0e6`, `ab9d`, `3503`, `d039`, `8810`) should not enter the upstream PR. Opt-in counters and atexit logging remain in final code; reduce to a small, purposeful trace API if retaining any.
- **Tests run:** Could not rerun in this session because the host interpreter has neither `pytest` nor `torch`; use of the prebuilt runtime environment was unavailable. Static `git diff --check` fails for the 16k-line overlay artifacts in `5638...`. Existing new tests are mostly CPU mocks/slicing and do not close GPU numerics/performance gaps.

## Dirty WIP worktrees

| Worktree | Status / contents |
|---|---|
| `F05-sm120` | 3 modified/2 untracked paths; standalone SM120 NVFP4 MoE SwiGLU kernel + CUTLASS runner wiring, plus kernel and gate tests (~166 net tracked lines). Likely predecessor/source for `dddafd...`; overlaps it and should not be independently integrated. |
| `F06-hotrs` | 8 modified plus 4 untracked paths (~455 tracked additions, 101 deletions); combines F05 SM120 SwiGLU with hot sparse rejection-sampling changes across `eagle_info/utils/worker_v2/spec_utils` and a CUDA `sparse_rs` op/tests. Two unrelated families are mixed; split. |
| `F07-draft-tail` | 2 modified + 1 untracked path; same F05 SM120 kernel/runner changes (~166 net lines), despite branch name “draft-tail”. No draft-tail diff is present, likely stale/cross-contaminated. Rebase or discard. |
| `F08-sm120` | 2 modified + 4 untracked paths (~235 tracked additions, 83 deletions); F05 SM120 kernel/runner plus a `kunit16` test and fuller kernel tuning variant. Overlaps `dddafd...`/`752305...`; reconcile into one measured MoE family. |
| `U1-sm120` | Branch clean. (The main `speedy-sglang` checkout is unrelated and very dirty; not part of U1 review.) |

## Plan / section 5 conformance

1. **P0 register card: not followed.** No U1 QFN entries (`id QFN-NNNN`, source/WHY/files/risk) were found in `patches/register.yaml`; its later entries remain older catalogue rows. U1 SHA subjects do not appear.
2. **Branch base: not followed.** Work is on `u1/*`/`wip/u1-*`, not `feat/<QFN>-<slug>` branches from `speedy/next`. `speedy/next` is `2f163ec...`, while U1 is based on the T030-style nightly base.
3. **Family form: not followed.** There are 17 incremental U1 commits plus an unrelated merge stack, not one clean commit per family. HC, GDN FP8/NVFP4, dense wide-M, and SM120 MoE must each be reconstructed as separate PR-shaped commits.
4. **P2 static: partial/fail.** `git diff --check` fails on generated FlashInfer patch artifacts in `5638...`; test rerun unavailable in this host Python. No clear record of ruff/py_compile for the U1 family.
5. **P3 tests: partial.** New tests exist, but broad GPU numerical tests, TP/PP/state-dict tests, and failed-conversion rollback are missing. Diagnostic commits do not substitute for end-to-end tests.
6. **P4 GPU smoke:** base U1 booted, but the real `dddafd...` SM120 run failed 0/48. There is no valid 20-request smoke for that commit in the cited evidence.
7. **P5 accuracy:** U1 NVFP4 quality evidence names exist, but review did not find P5 results for every family; no accuracy gate can be inferred for `dddafd...`/`10b...`/`752305...`.
8. **P6/P7 ABBA vs T1:** not met as a gate. Existing runs are mostly C1-C8 and same-commit repeats, not the required C1-C12 ABBA sequence vs the T1 control. A0.5 is used as a source/base line, but family qualification is not recorded. NSTG5 evidence is identity-mismatched.
9. **P8 land:** not done: no integration into `speedy/next`, no `gpu_validated: true` register rows, and no linked evidence path.
10. **Plan relation:** U1 overlaps catalogue families F05/F06/F07/F08, not just one ticket. T030/T031/T040 require an upstream base, loader gate, and expanded one-family tickets; the branch advanced across families without that per-family gate structure.

## Top 5 recommended actions

1. **Stop landing U1 as-is.** Rebase/rebuild on `speedy/next` as QFN family branches and produce one commit each for HC, GDN direct layout/NVFP4 conversion, dense wide-M, and SM120 MoE; delete diagnostic/scratch commits and generated backup blobs.
2. **Fix and benchmark wide-M dispatch.** Restore a real large-M GEMM path for `10b...` (bounded BF16 dequantization is acceptable if needed for hardware), while reserving the 16/32-row GEMV loop for CUDA-graph/decode-size M. Measure 2K/8K/16K/32K/64K prefill.
3. **Qualify or revert SM120 SwiGLU.** Reproduce the 0/48 `dddafd...` failure with retained logs; run real numerics/routing/workspace tests. Validate `752305...` at its actual SHA—current NSTG5 benchmark did not.
4. **Make NVFP4 conversion atomic and bounded.** Squash `30dc...`/`1a...`, add rollback and state-dict/TP tests, stream conversion so peak VRAM/RAM does not retain the full old population plus all 36 packed outputs, and record measured bytes/time.
5. **Restore section 5 evidence.** Add QFN cards, branch provenance, py_compile/ruff/diff checks, 20-request smoke, 250+250 accuracy, and C1-C12 ABBA versus T1 for each family; gate merge to `speedy/next` only on accepted evidence.
