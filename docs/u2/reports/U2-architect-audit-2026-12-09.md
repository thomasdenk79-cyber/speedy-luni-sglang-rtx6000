# U2 Architect Audit & Ecosystem Modernization Report (2026-12-09)

## Contents
- [1. Executive verdict](#1-executive-verdict)
- [2. Direct fixes landed (engine + notes)](#2-direct-fixes-landed-engine--notes)
- [3. Ecosystem research (2026-12-07..09)](#3-ecosystem-research-2026-12-0709)
- [4. Plan adjustments](#4-plan-adjustments)
- [5. Next GPU steps](#5-next-gpu-steps)

## 1. Executive verdict
1. **Why U2 is still far behind HyperBurst:** U2-P (`~245 tok/s` C1) is currently gated on **A05 feature parity**, not on the speed stack. The real 245 → 350–400+ tok/s gap comes from HyperBurst v4/v5 exact SM120 low-M MoE, CUDA 13 `WHILE` draft-fast kernels, v5 1-launch MoE/dense kernels, and Lesilva/Quasar `v0.19.9` SM120 kernels — none of which are enabled in U2-P yet.
2. **Parity blockers closed:** Forensic inspection of the engine (`370febbba9b`), RC6b trace (`a05-071fe46-c1` vs `rc6b`), and notes tooling uncovered real parity defects (QSA decode hijacked by `_try_fused_kv_attention` -> 225× `kernel_mha` instead of `_qsa_decode_attn_kernel`; silent Cake fallback; broken 128×4 swizzled scale splitting on OOM retry; missing upstream `#54948` PLE abort cleanup; unhardened TF/kernel-parity gates; stale v1 `acc-run.sh` on `origin/main`). All CPU-verifiable defects have now been fixed, unit-tested, and committed.
3. **Plan adjustment:** Stop burning 16 reboots (4× ABBA) proving 0.99× parity on a 245 tok/s control. Use streamlined G2 (1–2× balanced ABBA + matched C1 trace + v2 `thinking=off` accuracy + TF exactness) on the clean P18 FF head, and pivot immediately to the modernized `U2-30..U2-35` speed stack. Reserve heavy 4× ABBA for G3/G4.

## 2. Direct fixes landed (engine + notes)

### Engine branch `u2/p25-audit-fixes` (base `370febbba9b`, pushed to `origin`, CPU-tested in `13a05020f335`)
| Card | Commit | Summary | Tests |
|---|---|---|---|
| `U2-P25a` | `66a5d94e8d2` | Give `_triton_decode_attn` precedence over `_fused_kv_pool_eligible`/`_try_fused_kv_attention` in `qwen_sparse_attn_backend.py`; fail-closed `RuntimeError` when `SGLANG_QSA_NVFP4_DECODE=cake` cannot load | `test_qsa_decode_precedence_and_cake_failclosed.py` (6/6 PASS) |
| `U2-P22b` | `2d6d794b8d2` | Implement `_split_cutlass_moe_input_sf` in `flashinfer_cutlass.py` for unscaled, DeepSeek FP8 block-scale, linear 1D/2D (incl. square), and 128×4 swizzled scales (zero-copy M-tile split `rows>128`, unswizzle/zero-pad/re-swizzle `rows<=128`) | `test_flashinfer_cutlass_oom_retry_sf.py` + existing suites (19/19 PASS) |
| `U2-P25b` | `d5d115f1a86` | Backport upstream `#54948`: `qwen4_exp.py` `drop_prefetch()` clears both `_prefetch_state` and `_rnd_side_state` on abort | `test_qwen4_exp_ple_drop_prefetch.py` + side-stream suite (8/8 PASS) |

### Notes branch `wip/u2-audit-20261209` (base `origin/main` `5ab630002e`)
| Card | Commit | Summary | Tests |
|---|---|---|---|
| `U2-P15` | `b7bd074bbf` | Atomic Cake staging, manifest, and dual-import probe in `container/run-u2.sh` | `tests/test_run_u2.py` (4/4 PASS), `bash -n` PASS |
| `U2-P16` (TF) | `1d1e7c2a2b` | Fail-closed validation & threshold gates in `tools/u2_tf_logprob.py` | `tests/test_u2_tf_logprob.py` (3/3 PASS) |
| `U2-P16` (Kernel) | `66b8559ca6` | Narrow upstream/PyTorch 2.14 template normalizations + code-cited `REPLACE` rules + `--engine` lookup + latency guard in `tools/u2_kernel_parity.py` | `tests/test_u2_kernel_parity.py` (19/19 PASS); A05 vs RC6b diagnostic confirmed Defect #1 (`kernel_mha` +4.3 ms / 225 calls) |
| `U2-P16` (Acc v2) | `9aa45a2737` | Land canonical v2 `tools/acc-run.sh`, `tools/acc_eval.py`, `tools/acc_compare.py` (port `30000`, `FP4-Local`, GSM8K 1319, MMLU 1000, `--thinking off`, long-context needles) | `bash -n`, `py_compile` PASS |

### Deferred / documented design decisions
- **Upstream `_qsa_draft_graph_metadata_kernel`:** keep upstream implementation.
- **`U2-P20` (H2 layer-boundary pending-update):** off-profile while `SGLANG_HC_MIX2=0`; deferred to `U2-35`.
- **C2 jitter / JIT warmup:** mandate multi-concurrency warmup (`C1/C2/C4/C8`) before timed runs rather than modifying `sparse_rs.py`.
- **Rootless Podman `RLIMIT_MEMLOCK`:** expected host clamp; do not add `--ulimit memlock=-1`.

## 3. Ecosystem research (2026-12-07..09)
- **HyperBurst v4 + v5 (`donor/flash-next-fast` `29c4bb9f90d`):** exact `sm120_lowm_moe.cu` v2.6 deterministic, `sm120_draft_fast.cu` + CUDA 13 `WHILE` loop, `hybrid_pld.py` W=32, v5 1-launch MoE/dense kernels, `14.5–18.8s` fast startup; opt-in lossy `SGLANG_PLE_Q4` & `SGLANG_THINK_GUARD`.
- **Lesilva/Quasar `v0.19.9` (`Lesilva/quasar` `314b87b`):** bit-exact fused `qf_moe_tc.cu`, `0009` in-place NVFP4 QSA decode, `0011` GDN verify `BV=8`, `0013` HC boundary fusion, `0014` SM120 sparse prefill+router, `0015` +1.56 GiB VRAM reclaim, `0017/0021/0026/0032` NVFP4 HiCache + Mamba prompt-end checkpointing, `0023` B12x prefill MoE, `0029` FP4 tile-union QSA prefill, `0031` dynamic FR-Spec (lossy opt-in).
- **Upstream SGLang (`2b71d22..aedbce50`):** `#54948` (PLE abort — already backported in `U2-P25b`), `#56455` (QSA MTP draft-decode valid-first; U2 already has `SGLANG_ENABLE_QSA_SHARED_TAIL_PREFIX`), `#42688` (ReplaySSM mask), `#51065` (PLE THP), `#56491`, `#53285`, `#56457`, `#39745`/`#51685`.
- **FlashInfer (`v0.7.6.post1` / `v0.7.7rc1`):** upgrade base image from `0.7.5.post1` to `0.7.6.post1` in `U2-30` for SM120 CUTLASS/MXFP8/NVFP4 fixes.
- **Pennyroyal 3.2 (`4742b8e40e2`):** no new engine commits after 2026-12-05.
- **Triton (`3.8.0`):** not a bottleneck because SM120 MoE/decode hot paths are native CUDA C++.
- **Local H4 MTP checkpoint:** `/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local-H4` and `Qwen3.8-Flash-Next-MTP-H4` are already on disk for `U2-33`.

## 4. Plan adjustments
Updated `docs/u2/plan.md`, `docs/u2/status.md`, and `docs/u2/tasks.md`:
- Streamlined G2 protocol (1–2× balanced ABBA + matched trace + v2 `thinking=off` accuracy + TF gate; mandatory `C1/C2/C4/C8` warmup).
- Modernized `U2-30..U2-35` speed stack prioritizing HyperBurst v4/v5 (`U2-31`), Lesilva/Quasar `v0.19.9` (`U2-32`), Local H4 MTP (`U2-33`), Startup/VRAM (`U2-34`), and residual fusions (`U2-35`).
- Updated `U2-4` (lossy opt-ins) and `U2-5` (HiCache + Quasar Mamba prompt-end checkpointing).

## 5. Next GPU steps
1. Independent PASS/PASS pre-switch review of `u2/p25-audit-fixes` (`d5d115f1a86`) + notes `wip/u2-audit-20261209`.
2. Acquire `gpu.lock`, boot `d5d115f1a86` on `:30000` via updated `container/run-u2.sh`, run `C1/C2/C4/C8` JIT warmup.
3. Capture C1 trace (`record_shapes=1`, 60 steps) and verify via `u2_kernel_parity.py` that `kernel_mha`/`_qsa_fused_kv_prepare` are eliminated and `_qsa_decode_attn_kernel` + `kernel_cake_qsa_nvfp4` match A05; run C1–C8 screen, TF repeat/compare, and v2 `thinking=off` accuracy.
4. `U2-P18` clean fast-forward rebuild is now available as `origin/u2/p18-ff-integration` (`1504b762d88`), with the six sparse-index snapshots folded and final tree byte-equal to `d5d115f1a86`; targeted final-tree CPU tests are 13/13 PASS and `git diff --check 09ce273be2d..HEAD` is clean. Manifest `br08-p18-p25-gpu-screen.yaml` is frozen pending the two independent reviews required before boot. `family_gate.py land` intentionally remains HOLD until the families receive measured GPU ACCEPT evidence.
