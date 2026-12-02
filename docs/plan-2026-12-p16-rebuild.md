# Speedy rebuild plan after P16 reinstall (2026-12-02)

Status: PLAN. Host P16 (Ubuntu 24.04, RTX PRO 6000 96 GB + RTX 3500 Ada, 78 GB RAM,
driver 595.99.02, no nvcc, no ZFS, `/srv -> ~/srv`). Old tree: `~/orapg-lab-backup/srv`.
Default executor model: `github-copilot/mai-code-2-flash`; judge/architecture: Opus 5.5.

## Contents
- [Facts found](#facts-found)
- [Target: one repo](#target-one-repo)
- [Phases and tasks](#phases-and-tasks)
- [Agent operating rules](#agent-operating-rules)
- [Open owner decisions](#open-owner-decisions)

## Facts found

| Item | Fact |
|---|---|
| Donor (LKG) | bare repo `~/orapg-lab-backup/srv/community-repos/speedy-sm120-engine-refs/sglang-donor-engine.git`, tag `lkg-sm120-f9bf31a`; bundle `lkg-active-20261125.bundle` (33 MB). All of `dc333b6 f9bf31a 0248b5a 407a510 c316ea4` present |
| Donor lineage | `aiueo52/sglang-rtxpro6000` branch `flash-next-fast` (`8edd1fa`) + 27 own commits (NVFP4 KV, Cake, SM120 SwiGLU, LRU draft map, P0.2c native NVFP4) |
| Donor best measured | NVFP4 KV + Cake + SM120 SwiGLU: c1/c4/c8 = 347/694/825 tok/s, KV 866K tokens (`bench/DONOR-NVFP4-KV.md`) |
| Other engine line | `sglang-upstream` (fork `thomasdenk79-cyber/sglang`): `rc/qwen38-rc5-p1` `e4e0b0e3d5`, tag `speedy-rc2` `e528b903c3`, `feat/qsa-nvfp4-hicache`. HOLD: its HEAD `108c00266f` reapplies rejected #50156 |
| Open blocker (26.11.) | R01 combined arm: U01 memory accounting (draft weights + 10.4 GB Mamba reserve in static budget) vs CUDA-graph capture -> owner decision (`speedy-sm120-engine-refs/verdicts.md`) |
| HiCache | rc2 used file backend + `wait_complete`; donor refuses NVFP4 KV + HiCache (missing scale sidecars). Design M1: `hicache-nvfp4-design.md`; readiness: `speedy-sm120-engine-refs/hicache-readiness.md` |
| Toolchain (old) | Python 3.12, torch 2.13.0+cu130, nvcc 13.5.37, FlashInfer 0.6.17 prod / 0.7.4 Cake files, sglang-kernel 0.4.6.post1 custom, nixl-cu13 1.4.0 |
| **Newest line (01.12.)** | `speedy-evidence-2026-11-27/` (backup): donor A `cd706a13` -> A16d (+0001..0008 w/o 0003) -> A17 (+0003b) -> **A24** (A17 - 0007 + upstream `40723a52` + `cc3e9dc0` + 0003b quiet) = robust release candidate, same aggregate as A17; A25 (+FlashInfer pkg) C8 -1.3 %, not taken. Ledger `A24-LEDGER.md`, log `OWNER-LOG.md` |
| **KV 1.29 M** | Q22 (30.11.): **1,288,832 KV tokens** (vs 932,288), acc 240/219, 4.35 GB free; lever = `DISPLAY_RESERVE_GB 7 -> 4.2` + NVFP4 KV + FP8 draft KV + native NVFP4 dense prefill (b12x, MIN_M 1024). Flags: `q22-sidecar.json`. Not yet in a release gate (T24 open) |
| Measured A16d | C1 decode 449.9 tok/s; C1..C8 aggregate 354/518/615/689/693/736/778/805 |
| Q20 profile | 22.26 ms/step: host `run_batch` 15.69 ms, `cudaEventSynchronize` 4.69 ms fixed, top kernel `nvfp4_swiglu_moe::persistent_main` 7.90 ms. Sync fix (Q23) was -2 % -> rejected |
| Rejected/held | Q23 sync fix, A25 FlashInfer pkg (C8 -1.3 %), 0003 (workspace owner assert), Q19 HiCache: RAM stop on t15 (<6 GB free) -> **deferred to P16** |
| Lesson | FlashInfer JIT rebuild storm with model loaded -> systemd-oomd kills whole tmux scope; always prebuild per engine tree, `FLASHINFER_NINJA_JOBS=2`, immutable FI tree |
| **Gap: donor A source** | `cd706a13` lived only in t15 `/tmp/opencode/sglang-donor-lru` (not in bare mirror). Recoverable candidates: file copy `speedy-evidence-2026-11-27/aux/sglang-donor-nvfp4kv` (2 GB, worktree of that repo), patches `opus-recheck-2/patches/0007..0009`, `patch-work/patches/0001..0003`; a16 `0004..0006` and upstream patch files lost unless t15 still has them |
| Lost | model checkpoints (`llm-models` empty), podman/Grafana/LiteLLM data (empty), `/tmp/opencode` trees, 49 `sglang-wt-*` worktrees (metadata gone) |
| Monitoring | defined as Quadlets in `llm-infra-setup/quadlet` (Prometheus, Loki, Grafana, Alloy, Dozzle, Homepage, cAdvisor, node/GPU exporter, Alertmanager, LiteLLM+Postgres, Open WebUI); `scripts/30-nvidia-podman.sh` is WSL-only (`--mode=wsl`) |

Upstream since 2026-11-20 (web research 2026-12-02, verify before use):
merged #45520 (SM12x NVFP4 MoE auto -> flashinfer_cutlass), #48249 (exact-size PLE),
#53368-70 (SM120 low-M NVFP4 MoE); open #46153 (CSF scales), #41624 (NVFP4 PLE),
#48262 (SM120 SwiGLU), #43471 (native NVFP4 KV prefill), #54021 (QSA verify scorer SM120),
#53235 (HiCache `earliest_completion`), #54325/#54326 (hybrid L3 skip, MTP draft placement),
#54731 (compressed QSA + MTP unified memory), #54399 (NIXL file probe).
FlashInfer v0.7.6 (2026-11-25, `sm120f` JIT cache, cu130/cu134). Triton 3.9.0.
nvidia-container-toolkit 1.20.2.

## Target: one repo

| Role | Path | Remotes |
|---|---|---|
| **Engine (only one)** | `/srv/community-repos/speedy-sglang` | `origin` = `thomasdenk79-cyber/sglang` (push), `upstream` = `sgl-project/sglang`, `donor` = `aiueo52/sglang-rtxpro6000`, `pennyroyal` = `jpezzulli/sglang-rtxpro6000`, `lesilva` = `Lesilva/qwen38-flashnext-nvfp4-kv` |
| Notes/bench/patch register | `/srv/community-repos/speedy-luni-sglang-rtx6000` (this repo) | unchanged |
| Read-only archive | `~/orapg-lab-backup/srv/community-repos/*` | never edited |

Branch model in `speedy-sglang`:
- `speedy/main` = LKG donor `f9bf31a` (start), later only qualified merges.
- `speedy/next` = integration branch for the current phase.
- `feat/<slug>` per patch family; worktrees only under `/srv/community-repos/speedy-wt/<slug>`, deleted after merge.
- Imported refs from `sglang-upstream`: `rc/qwen38-rc5-p1`, `speedy-rc2`, `feat/qsa-nvfp4-*`, `experiment/hyperboost-full-rc5` (archive namespace `archive/*`).

## Phases and tasks

Each task: one scoped commit + evidence file; `[GPU]` = needs GPU window; `[OWNER]` = owner gate.

### Phase 0 - Host base (workstation-setup / llm-infra-setup)
- **T0.1** `/srv` layout - DONE 2026-12-02 (`luni-layout.py apply-dirs` with `WORKSTATION_ALLOW_UNMOUNTED_SRV=1`); repos moved to `/srv/luni-repos`, `~/work/*` symlinks.
- **T0.2** Clone missing repos via `workstation-setup` repo catalog (`clone-repos.sh check|plan|apply`, roots `/srv/luni-repos`, `/srv/edi-repos`); re-arm pushguard hooks (`luni-ai-operator/scripts/pushguard-hook install`).
- **T0.3** [OWNER] CUDA toolkit 13.x (match old 13.5 if available, else 13.0 U2) under `/usr/local/cuda`; record `nvcc --version`. Python 3.12 + uv present.
- **T0.4** nvidia-container-toolkit 1.20.x, native CDI (`nvidia-ctk cdi generate --output=/etc/cdi/nvidia.yaml`, no `--mode=wsl`); fix `llm-infra-setup/scripts/30-nvidia-podman.sh` to detect WSL vs native. Smoke: `podman run --rm --device nvidia.com/gpu=all nvidia/cuda:13.0.2-base-ubuntu24.04 nvidia-smi`.
- **T0.5** Pin RTX PRO 6000 by UUID (not index) in `config/host.env` / Quadlets; RTX 3500 excluded from engine.
- **T0.6** Persistent journald (`/var/log/journal`) for Alloy.

### Phase 1 - Observability + gateway (llm-infra-setup, no GPU)
- **T1.1** `make validate`, `./scripts/ensure-credentials.sh` (new secrets; no DB restore exists -> fresh LiteLLM keys).
- **T1.2** Replace `.cachyos-x8664` host names and `/srv/llm/models` -> `/srv/llm-models`; data dirs: decide `~/.local/share/llm-infra` vs `/srv/podman/volumes` (layout.yaml says `/srv/podman/volumes/<svc>`).
- **T1.3** `./scripts/deploy-non-gpu.sh` (Postgres, LiteLLM, Open WebUI) then `./scripts/60-install-monitoring.sh`, `66-install-cadvisor.sh`, `65-install-gpu-exporter.sh`.
- **T1.4** Verify: Prometheus `:9090/-/ready`, Loki `:3100/ready`, Grafana `:3000/api/health`, Dozzle, Homepage, all exporter targets `up`; `./scripts/doctor.sh`.
- **T1.5** LiteLLM route `Luni/*` -> engine `:30000`, cloud fallback kept.

### Phase 2 - Engine source consolidation (CPU only)
- **T2.1** DONE 2026-12-02: `/srv/community-repos/speedy-sglang` created from donor mirror, unshallowed via `donor`, donor refs + tags pushed to `origin` (`archive/donor/*`), `speedy/main` = `lkg-sm120-f9bf31a`; donor A file tree committed as `archive/donor/donor-a-filetree-20261127`. Map: `docs/repo-map.md`.
- **T2.2** Fetch refs from backup `sglang-upstream` into `archive/*`; fetch `qwen38-flashnext-nvfp4-kv` (84 GB tree: fetch Git objects only, not the working tree) into `archive/lesilva/*`.
- **T2.3** Write `docs/repo-map.md` here: every old directory -> new ref or "obsolete". Old worktrees stay in backup only.
- **T2.0** [OWNER] Check t15: if `/tmp/opencode/{sglang-donor-lru,a17,a24,a16-patches,q15-donor-a/cake-qsa-fixed}` still exist, bundle them (`git bundle create --all`) + tar patch dirs, copy to `/srv/community-repos/speedy-sm120-engine-refs/`. This is the only exact source of A24.
- **T2.0b** If t15 is gone: reconstruct donor A from `aux/sglang-donor-nvfp4kv` (file tree) as commit on top of nearest bare-mirror ancestor (`git diff --no-index` vs `donor-nvfp4-kv`/`flash-next-fast`), verify against `A24-LEDGER.md` file hashes and Cake identity `bdfc1299...`; then replay surviving patches -> `speedy/a24-rebuilt`. Mark as "reconstructed, not byte-identical".
- **T2.4** Re-check fork status with correct names (`aiueo52/sglang-rtxpro6000`, `aiueo52/hyperburst-rtxpro6000`, `jpezzulli/sglang-rtxpro6000`, `Lesilva/qwen38-flashnext-nvfp4-kv`, `hyudryu/Qwen3.8-Flash-Next-FP4-1xRTXPro6000`): new commits since 2026-11-25 -> candidate list.

### Phase 3 - Reproduce LKG on new host [GPU]
- **T3.1** Model download `nvidia/Qwen3.8-Flash-Next-FP4-Local` (+ donor NVFP4 variant if needed) to `/srv/llm-models/`; record sha256; HF cache `/srv/llm-cache/hf-download`.
- **T3.2** venv `/srv/llm-cache/venv/speedy-lkg` from `source-lock.json` wheel digests (torch 2.13.0+cu130, FlashInfer pins, sglang-kernel, nixl-cu13); `uv pip freeze` -> `bench/env/lkg-p16.txt`.
- **T3.3** Persistent caches: `SGLANG_CACHE_DIR`, Triton, torch ext, CuTe, FlashInfer workspace under `/srv/llm-cache/*`.
- **T3.4** Launch via adapted `launch-replay.sh` as Quadlet `speedy.container` or user unit on `:30000`; RAM check (78 GB host).
- **T3.5** Baseline with canonical `luni-base/scripts/bench/bench.sh` + BetterBench `d00ad5e`, c1-c8 x3, `benchmark-identity.json`. Gate: A24 (or LKG f9bf31a if A24 not recoverable) within noise of A16d numbers above.
- **T3.6** Re-run Q22 capacity arm on P16 (P16 GPU has no display -> reserve may go below 4.2 GB): target >= 1.29 M KV tokens with acc in band; then promote to default launch.

### Phase 4 - Stabilise and optimise base (one feature branch each, A/B vs Phase 3)
Priority (value/effort):
1. **T4.1** Upstream refresh: rebase donor delta onto current upstream (with #45520, #48249, #53368-70) -> drop own ports now merged; keep open PRs as patches. Tooling: line-level coverage, not `git apply --check`.
2. **T4.2** Memory accounting blocker (R01): port donor accounting or separate draft/Mamba budget -> enables full graphs + more KV.
3. **T4.3** FlashInfer 0.7.6 (`sm120f` JIT cache) private rebase; drop sha-copied Cake files if upstream contains them.
4. **T4.4** SM120 SwiGLU >512 rows (preallocated workspace, P1 in review handover) + #48262 sync.
5. **T4.5** Native NVFP4 KV prefill (#43471) vs donor P0.2c; Phase A/B/C gates (`native-nvfp4-phase-a-plan.md`).
6. **T4.6** QSA verify scorer #54021, adaptive GDN verify width #54520, MTP draft placement #54326.
7. **T4.7** Pennyroyal review: pick adaptive MTP / QSA serving patches not in donor (diff `pennyroyal/*` vs `speedy/main`), one family per branch.
8. **T4.8** Own kernels: W8A16 skinny GEMV fusion, HC side-stream fusion (P2, unmeasured targets).
9. **T4.9** Comfort/deps: single pinned lockfile, Triton 3.9 check, startup caches (QFN-0145/0146), smaller RAM (packed PLE #41624).
Each: CPU tests -> GPU smoke -> bench x3 -> verdict line in `patches/register.yaml` (`gpu_validated`).

### Phase 4L - Live patch watch (recurring, CPU only, runs from Phase 2 on)
- **T4L.1** Daily/second-day sweep (automation, `mai-code-2-flash`): new commits + open/merged PRs in `sgl-project/sglang` (filters: sm120, nvfp4, qwen3.8, flash-next, qsa, mtp, eagle, hicache, nixl, mamba, cake), `flashinfer-ai/flashinfer` releases/PRs, `triton-lang/triton` releases, and all forks in T2.4.
- **T4L.2** For each hit: line-level coverage against `speedy/next` (present / applies / conflicts), WHY category (speed, KV, RAM, quality, deps, comfort), risk (spec/MTP path = high). Output `docs/patch-watch/YYYY-MM-DD.md`, never apply automatically.
- **T4L.3** Weekly judge pick: top 3 candidates -> `feat/*` branch -> Phase 4 pipeline. Lesson from 30.11.: blind `git apply` of 327 commits gave 22 applies / 305 conflicts -> port by family, not by commit.

### Phase 4N - New own patches (build, then A/B)
Targets from Q20 profile and gap analysis; each = hypothesis + expected gain + kill criterion:
- **N1** Host overhead: `scheduler.run_batch` 15.7 ms/step host vs 19.2 ms GPU -> overlap scheduler / CUDA-graph the MTP draft+verify loop, move metadata building off the critical path (biggest C1 lever toward 500 tok/s).
- **N2** `nvfp4_swiglu_moe::persistent_main` 7.9 ms: tile/occupancy tuning for M=8..64 (MTP verify widths), SM120 autotune table; >512 rows with preallocated workspace.
- **N3** KV footprint: Cake workspace single allocation (A17 logs 3 allocations 104/26/52 MB), per-lane buffer sharing, draft KV FP8->NVFP4 test -> push past 1.29 M.
- **N4** Startup: immutable FlashInfer tree + offline prebuild per engine (no JIT with model loaded), autotune replay (QFN-0146), target ready < 4 min.
- **N5** RAM: packed NVFP4 PLE (#41624) + exact pin (#48249) -> free host RAM for HiCache on 78 GB P16.
- **N6** Fused HC side-stream + W8A16 skinny GEMV (P2 targets, 1-3 % each).
- **N7** Quality: GQA KV-head fix `40723a52` relevance proof on QSA path; G7 rollback oracle with real eviction pressure.

### Phase 5 - HiCache on stable base [GPU] [OWNER]
Note: Q19 on t15 stopped for RAM (<6 GB free); P16 has 78 GB -> first real HiCache arm runs here. Q19 control: prefix hit on GPU TTFT 1.67 -> 0.27 s.
- **T5.1** M1: file backend + NVFP4 scale sidecars + write-complete fsync ack (`hicache-nvfp4-design.md`).
- **T5.2** `wait_complete` vs upstream `earliest_completion` (#53235) A/B; #54325 short-prefix L3 skip.
- **T5.3** Restart-reuse measurement of NVMe tier (`/srv/llm-cache/kv-ssd`), cold vs warm separated.
- **T5.4** NIXL (POSIX plugin, nixl-cu13 + meta wheel) only if file backend TTFT is the bottleneck; GDS unverified on this GPU.

## Agent operating rules
- Executor `mai-code-2-flash`; parallel subagents only on disjoint repos/branches; one GPU job at a time.
- Every task ends with: commit SHA + path list + evidence path; failures escalate after one retry (no review loops).
- Judge (Opus) only at phase gates: end of Phase 2, 3, 4 and before HiCache.
- Never edit `~/orapg-lab-backup`; never push `main`/`dev` without `LUNI_PUSH_GATE=1`; no `git add -A`.
- Durable lessons -> `luni-knowledge-as-code` (`kb validate` before commit).

## Open owner decisions
0. Does t15 still exist with `/tmp/opencode` intact (only exact source of donor A `cd706a13` / A24)?
1. CUDA toolkit version (13.5 to match old cubins vs 13.0 U2 official).
2. Container data root: `/srv/podman/volumes` (layout.yaml) vs `~/.local/share/llm-infra` (current scripts).
3. Engine base for Phase 4: keep donor (aiueo52 line) and rebase onto upstream (recommended), or start from `rc/qwen38-rc5-p1`.
4. R01 memory accounting: port vs reduced-graph config.
5. Which old worktrees/backup trees may be deleted after Phase 2 (184 GB backup, 84 GB Lesilva tree).
