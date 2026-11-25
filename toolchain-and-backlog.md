# Toolchain lock and post-campaign backlog (2026-11-25)

## Contents
1. Frozen tool versions
2. CPU tools built this session
3. Post-campaign backlog
4. Governance boundary

## 1. Frozen tool versions (do not change mid-campaign)

| Tool | Pinned identity | Rule |
|---|---|---|
| BetterBench | `d00ad5e` (v0.6.0) | Frozen for all ABBA arms, full quality and G6x. Its evidence hashes and metric definitions must stay comparable. Do **not** apply the hardening patch until the campaign and all quality gates have produced their final artifacts. |
| Frozen G6 gate | `/tmp/opencode/quality_gate.py`, sha256 prefix `b5c7e463a5ba4c1627158656` | Implementation fixed **before** any real G6 result; thresholds unchanged. No edits after first real G6 run. |
| Frozen comparator | LKG `f9bf31a`, `LAB_KV_DTYPE=nvfp4`, KV 866496 | Never compare to regressed intermediates (`0248b5a`, dense-fixed control). |
| SASS profiler | `/tmp/opencode/sass-profile.sh`, CUDA 13.5 `cuobjdump` | Corrected roots/metric; all 10 families `OK` in `sass-route-profile.json`. Static evidence only. |

The BetterBench audit found four real defects (unvalidated config, fabricated
throughput when `usage` is missing, single-shot concurrency aggregation with
`wall_s` dropped from Markdown, and unconditional `--out` overwrite). The
reviewed patch is at `/tmp/opencode/betterbench-audit/proposed.patch`
(`git apply --check` clean, 15/15 scratch checks); it is **parked, not applied**.

## 2. CPU tools built this session (all default-off, no GPU action taken)

| Path | Purpose | Validation |
|---|---|---|
| `/tmp/opencode/profile-kernels.py` | Per-kernel CUDA events + `torch.profiler` + SASS for 5 families | `--help`, `--list`, import smoke, gate-off inert |
| `/tmp/opencode/sass-profile.sh` | Static route/hash/instruction profile | rerun: 10/10 families OK, 4736 OMMA dense |
| `/tmp/opencode/tools/verify-evidence.py` | Artifact SHA/identity/known-bad-arm verifier | `--self-test` 7/7 |
| `/tmp/opencode/tools/aggregate-verdict.py` | ABBA aggregation + G1–G5, G6/G7 attestation | `--self-test` 28/28; real smoke HOLD (G5/G6/G7 unproven) |
| `/tmp/opencode/hicache-screen.sh` | Gated file-backend screen via direct launch | `bash -n`, 5 embedded Python blocks compile, `check` plan |
| `/tmp/opencode/telemetry-capture.sh` | Independent 1 Hz GPU telemetry, started for cycles 2–3 | CSV written under `ab-night/telemetry-continuous.csv` |
| `/tmp/opencode/telemetry-summary.py` | Per-arm telemetry parity report with decoded throttle reasons | Partial CSV run found A4 SW Power Cap (14 samples, 92.1 C / 589 W, SM 2520 MHz) |
| `/tmp/opencode/state-rollback-test.py` | G6 long-context/state oracle: greedy paired prefix vs no-cache continuation, first-divergence + corruption checks, Mamba/KV telemetry, default-off | `py_compile`, `--help`, `--self-test` 24/24, gate-off exit 2 |
| `/tmp/opencode/run-quality-native-exposed.sh` | G6x paired quality with native path active; per-item neutral prefix, token-length oracle, unchanged frozen gate | `bash -n`, `check`, `selftest` 4/4, `prepare` 2319 items / 0 id-gold mismatches; `run` gate-off exit 2 |
| `/tmp/opencode/r01-assemble.sh` | Assemble G-DENSE/G-KV/G-MOE diffs into `r01-combined` at pin `0fde0356`; `--check` default, `--apply` needs `R01_ASSEMBLE_OK=1` | `bash -n`, `--help`, `--check` correctly refuses before group commits exist |
| `/tmp/opencode/r01-verify.py` | Mechanical scan of group worktrees: pin ancestry, forbidden #50156/FP8 content, provider shadow, `gpu_validated`, per-group symbol presence | `py_compile`, initial run all 3 worktrees PASS (0 commits) |
| `/tmp/opencode/r01-fi/assemble-cake-payload.sh` | FI Cake payload assembler: `--check` read-only, `--apply` needs `FI_CAKE_OK=1` + explicit dest; refuses site-packages and the live `SGLANG_QSA_CAKE_PATH` | `--check` PASS 12 verified files, `--self-test` PASS, live-path guard smoke refused |
| `/tmp/opencode/r01-kernel-smoke.py` | Gated per-kernel GPU numerics smoke for the combined stack: dense native FP4 GEMM (b12x, M=1024) + NVFP4 KV gather vs PyTorch reference | `py_compile` OK, `--check` PLAN refuses (ABBA/quality incomplete, :8001 busy, wrong interpreter) |
| `/tmp/opencode/thermal-parity.py` | Maps 1 Hz telemetry to ABBA arm intervals (local CET logs → UTC) and reports per-arm temp/p95/power-cap/SM plus A/B per-cycle parity | Cycle 1: A4 1356 samples, 92.89 °C max, 22 power-cap samples, SM min 2520; A1/B2/B3 predate capture → `A_THERMALLY_CONFOUNDED` |
| `/tmp/opencode/r01-arm.sh` | Gated single U01 qualification arm: U01 python + assembled combined tree, isolated caches, NO_FALLBACK, matched bench modes | `bash -n` OK, `check` prints plan, ungated run rc=2; launch plan CPU-verified via `hb-checkpoint plan` |

## 3. Post-campaign backlog (blocking promotion, ordered)

1. Finish ABBA ≥3 cycles (A4, then cycles 2–3) and the full GSM8K/MMLU quality
   suite; apply the unchanged frozen gate. HOLD/REJECT per protocol, no tuning.
2. Run G6x (native path actually exercised) and the state-rollback oracle.
   Without both, G6 is vacuous for the path under review (HOLD).
3. Per-kernel timing + numerics for MoE SwiGLU/finalize, QSA Cake, GDN state,
   KV traffic and MTP draft; a runtime scale-convention canary (the old 500×
   alpha error passed `finite:true`), independent per-backend numerics, and
   real-activation outlier probes.
4. Close release-package gaps: single-commit gate isolation, static/dynamic
   native-MMA route for the exact `cd706a1` binary, peak/unique VRAM, queued
   requests and Mamba slots, explicit `FUSED_FINALIZE=0` in both arms.
5. Assemble and qualify R01 on U01 pin `0fde0356`: isolated worktrees at the
   pin exist for G-DENSE/G-KV/G-MOE; add `sm_120a`; retargeted verification
   output saved under `/tmp/opencode/u01-verify/results-*`.
   **CPU assembly DONE**: `r01-verify.py` passes all three groups (7/4/5
   scoped commits) and the combined tree `r01-combined` at `f2acac622156`
   (py_compile 5544 files / 0 failures, all three group symbols present).
   The assembler excludes the colliding per-group `PORT_NOTES.md`; U01 venv
   imports the combined tree cleanly via `PYTHONPATH` (torch 2.14.1+cu130 /
   FI 0.7.4 / cutlass-dsl 4.8.0 / sgl-kernel 0.4.11). Gated GPU smoke is
   prepared as `/tmp/opencode/r01-kernel-smoke.py` (`--check` refuses until
   ABBA+quality complete and :8001/:8002/:30000 are free).
   **U01 launch path prepared**: `/tmp/opencode/r01-run` is a worktree at the
   combined HEAD with donor launcher shims (`server.py`, `serve-fast.sh`,
   `serve-local.sh`, `tr_compat.py`, FI tree symlinks, `.venv` → U01 venv). A
   private registry sets U01 python, `PYTHONPATH` (patched 0.7.4 FI tree +
   combined source), isolated caches and `TORCH_CUDA_ARCH_LIST=12.0;12.0a`
   (the copied `serve-local.sh` now honours an explicit override).
   `hb-checkpoint plan nvidia` was verified CPU-only: correct argv/env, no
   GPU start. `/tmp/opencode/r01-arm.sh` is the `R01_ARM_OK=1`-gated single
   U01 arm; `check` prints the plan, ungated run refuses with rc=2. **G-FI decision
   (PREPARED): stay on FI 0.7.4** and assemble only the Cake NVFP4 QSA payload
   from the matching 0.7.4 source (`/tmp/opencode/r01-fi/DECISION.md`);
   `cake_qsa_nvfp4` is byte-identical between 0.7.4 and 0.7.5.post1, so an
   upgrade buys no G-KV change but forces an AOT/ABI rebuild. Do **not**
   duplicate the 11 G-KV members already present, do not reapply
   #50156/`108c00266f`, never apply the FI payload into the live
   `SGLANG_QSA_CAKE_PATH`.
6. Only then a gated HiCache file-backend screen (`HICACHE_ARM_OK=1`), one arm
   on `:8001`, ≤2 GiB host pool, separate RSS/NVMe/hit-rate reporting.
7. BetterBench hardening is **PREPARED but NOT ACTIVE**: applied as local commit
   `eac8ca3` in the isolated worktree `/srv/community-repos/BetterBench-wt-v060`;
   the benchmark tool used by the campaign stays at `d00ad5e`. Patch source is
   `/tmp/opencode/betterbench-audit/proposed.patch`; its behavioural harness
   `/tmp/opencode/betterbench-audit/verify.py` passes **15/15** on the patched
   scratch copy (`VALIDATED-patched.log`), `compileall` and `git diff --check`
   pass. No pytest is installed in any local venv, so the repo's pytest suite
   was not run; do not claim it was. Activate only after the ABBA/quality
   campaign has produced its final comparable evidence, then re-run all
   benchmark-facing checks.

## 4. Governance boundary

No push, no queue activation, no operator gate, no edits to the active ABBA
scripts while they are running, no shared-tree clean/checkout, no
`gpu_validated: true` without a real GPU run. Monitoring hardening was applied
only as a local commit in `ora2pg-cachyos-infra-setup` (`4cc6047`) with the EDI
knowledge concept committed locally in `edi-ai-coding` (`ab0899b`); nothing was
deployed or pushed.
