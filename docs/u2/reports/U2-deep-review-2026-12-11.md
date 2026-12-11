# U2 deep review + architecture check (2026-12-11)

Scope: engine `u2/u31c` @ `cef507d17cb` (commits since 2026-12-06; U2-36/U2-37d in depth, others trailer-level) and notes/tools repo @ `0bd19ea23f`. Two independent read-only reviewers; orchestrator judged and applied the fixes. No P0.

## Engine
- **U2-37d in-place add (`qwen4_exp.py:2181/2196`): PASS.** No race with the PLE side stream (joined via `_rnd_join_side` before `gated_value` exists); `gated_value` is always a fresh main-stream buffer; no later reader except the early-return fused path; same-dtype bf16 add is bit-identical; CUDA-graph safe.
- **P1 family label mismatch:** commits tagged `QFN-R01-MEMACCT` (ACCEPT) vs status/ledger `QFN-U2-MEMACCT` (HOLD-REWORK) → U2-36b.
- **P1 next 1.18M+ OOM predicted:** `_add_ple_embedding` `residual + ple` full copy (`:2545/:2547`) → U2-37e.
- **P1 no GPU proof yet** for 37d; cold-JIT 384 MiB graph-init workspace is a separate failure mode.
- P2: SP-branch/decode-fast-path tests missing; chunk 8192→4096 is a launch lever, root cause stays in MEMACCT.
- Remaining transient hotspots: `_pad_token_rows` new_zeros (`:653`), `padded_seq` + `torch.cat` (`:1785/1789`), out-of-place `F.silu` decode/generic (`:1777`), gate temporaries (`:2114-2116`), hc `torch.cat` (`:2462`), `empty_like(residual)` (`:2531`); outside file: GDN `initial_state` 280 MiB, `causal_conv1d` 118 MiB, DeltaRule workspace → U2-36c pool.

## Tools / plan
- P1 sampler could leak on abort (only mock trap) → **fixed** (shared `cleanup_all` trap, interruptible sleep, zero-sample warning). Manifest hash still open (U2-PROV-b).
- P1 redaction gaps (`Authorization: Bearer`, `sk-`/`hf_`/`ghp_`/`glpat-`, URL credentials, short values) → U2-PROV-c.
- P2 double-date run dirs; stale lines in `tasks.md`/results doc → U2-PROV-d, tasks.md corrected.
- Checks: `bash -n`, `py_compile`, `family_gate check` OK (22).

## Why not Hyperboost speed (C1 242.5/369.9 = 66 %, C4 499.5/710.2 = 70 %)
Kernel-path gap, not memory: qualified profile runs stock FlashInfer MoE (`LOWM_MOE=0`); HyperBurst v5 low-M MoE is landed but unqualified (U2-31q); Arms C/D/E (wide verify, grouped QSA page-64, Penny scale packing) not ported; no per-component attribution yet (U2-37g, run before Arm C). Cap 1.16→1.18M is worth little speed.

## Revised order
37d GPU proof (+37e as same MEMACCT factor) → U2-36b family fix → U2-37g profile → U2-31q low-M MoE → Arm C (if row histogram warrants) → Arm D (port companion) → Arm E → U2-37h MTP sweep. In parallel (CPU): PROV-b/c/d, 37f, 36c.
