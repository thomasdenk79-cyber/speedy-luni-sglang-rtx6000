# Agent taskpack 2026-12 (for executor agents)

Read first, every time: `/srv/luni-repos/luni-base/AGENTS.md`, then
[architecture-2026-12.md](architecture-2026-12.md). This file says WHAT to do; the architecture says
HOW things must look. If they disagree, stop and report.

## Contents
- [Rules for executors](#rules-for-executors)
- [Report format](#report-format)
- [Lane H - host and containers](#lane-h---host-and-containers)
- [Lane M - monitoring stack](#lane-m---monitoring-stack)
- [Lane E - engine build](#lane-e---engine-build)
- [Lane P - patches](#lane-p---patches)
- [Lane W - patch watch](#lane-w---patch-watch)

## Rules for executors
1. Do exactly the task. No extra refactors, no "while I am here".
2. Never edit: `~/orapg-lab-backup/**`, `docs/architecture-2026-12.md`, this file, `speedy/main`.
3. Never: `git add -A`, `git push --force`, delete remote refs, `git clean`, `git checkout -- .`
   in a tree you did not create, change the NVIDIA driver, touch ZFS/EFI/LUKS.
4. sudo is allowed (NOPASSWD) only for: apt install of named packages, files under `/etc/cdi`,
   `/etc/systemd/system/*.d`, `systemctl daemon-reload|restart` of named units. Files written as
   root must be `chmod a+r`.
5. GPU work only through `flock /srv/llm-cache/speedy/gpu.lock`. Never start a second engine.
6. Builds: `MAX_JOBS=8 FLASHINFER_NINJA_JOBS=8 CMAKE_BUILD_PARALLEL_LEVEL=8`; never compile JIT
   while a model is loaded (oomd kills the whole scope).
7. Every result is a commit + push the same task. Branch per task: `wip/p16/<task-id>` unless the
   task names another branch. Identity: `-c user.name="Thomas Denk" -c user.email="thomas.denk@siemens.com"`,
   trailer `Co-authored-by: mai-code-2-flash <noreply@github.com>`.
8. Secrets: source `~/.config/workstation-setup/credentials.env`; never print values.
9. Fail twice on the same step -> stop, write the report with the exact error, do not improvise.
10. End of task: run `/srv/luni-repos/luni-base/scripts/repo-durability-check.sh` and paste findings
    that belong to your task.

## Report format
```
TASK: <id>  STATUS: DONE | BLOCKED | PARTIAL
COMMITS: <repo> <branch> <sha> <paths>
EVIDENCE: <paths>
CHECKS: <command> -> <result>   (one line each)
OPEN: <what is left, exact error if blocked>
```

## Lane H - host and containers
| Id | Task | Done when |
|---|---|---|
| H1 | DONE 2026-12-02: CUDA 13.5.37, nvidia-container-toolkit 1.20.2, CDI drop-in, GPU smoke | - |
| H2 | Make H1 reproducible in `workstation-setup`: script `scripts/ubuntu-nvidia-cuda.sh check/plan/apply` (cuda-keyring, `cuda-toolkit-13-5`, container toolkit repo with `chmod 644` on keyring+list, CDI drop-in from architecture section 2). Fix `llm-infra-setup/scripts/30-nvidia-podman.sh`: native mode unless `/proc/sys/fs/binfmt_misc/WSLInterop` exists. | `check` exits 0 on this host; branch `wip/p16/H2` pushed in both repos |
| H3 | Persistent journald: `/var/log/journal` exists, `Storage=persistent` drop-in. Git identity global: `git config --global user.name/email` (values in rule 7). | `journalctl --disk-usage` shows persistent |

## Lane M - monitoring stack
Repo `/srv/luni-repos/llm-infra-setup`. No GPU needed. No backup data exists -> fresh state.
| Id | Task | Done when |
|---|---|---|
| M1 | Read `README.md`, `Makefile`, `scripts/deploy-non-gpu.sh`, `scripts/60-install-monitoring.sh`. List every CachyOS assumption (`.cachyos-x8664` host names, `/srv/llm/models`, pacman, `/opt/cuda`, WSL CDI) with file:line in `docs/p16-ubuntu-port.md`. | file committed |
| M2 | Fix those assumptions with host detection (no hard-coded P16 values; use `config/host.env`). GPU = UUID from architecture. Data root: keep `~/.local/share/llm-infra` (scripts default). | `make validate` passes |
| M3 | `./scripts/ensure-credentials.sh`, then `./scripts/deploy-non-gpu.sh` (Postgres, LiteLLM, Open WebUI). | `podman ps` shows them healthy |
| M4 | `./scripts/60-install-monitoring.sh`, `66-install-cadvisor.sh`, `65-install-gpu-exporter.sh`. Services: Prometheus, Loki, Grafana, Alloy, Dozzle, Homepage, node-exporter, GPU exporter, cAdvisor, Alertmanager, proxy. | `curl -fsS 127.0.0.1:9090/-/ready`, `:3100/ready`, `:3000/api/health` OK; all Prometheus targets except engine `up`; `./scripts/doctor.sh` green |
| M5 | Homepage + Grafana: add engine panel for `127.0.0.1:30000/metrics` (target may be down until Lane E). | dashboard JSON committed |
| M6 | Push branch `wip/p16/M`, then report. Merge to `main` only after judge OK. | pushed |

## Lane E - engine build
Repos: engine `/srv/community-repos/speedy-sglang`, recipe in `/srv/community-repos/speedy-luni-sglang-rtx6000/container/`.
| Id | Task | Done when |
|---|---|---|
| E1 | Create `speedy/next` from `speedy/main`; worktree `/srv/community-repos/speedy-wt/next`. Push. | `git ls-remote origin speedy/next` |
| E2 | Write `container/Containerfile`, `container/lock.txt` (pins from architecture section 4; resolve exact wheel URLs: torch cu130 index, `https://docs.sglang.ai/whl/cu130/` for sglang-kernel), `container/build.sh` (tag `localhost/speedy-sglang:<engine-sha12>-<lock-sha8>`), `container/README.md`. Engine source is mounted at `/opt/sglang`; image does `pip install -e /opt/sglang/python --no-deps` in an entrypoint guard (or at build with a bind mount). | `podman build` succeeds; `python -c "import torch,flashinfer,sgl_kernel;print(torch.cuda.get_device_name())"` prints RTX PRO 6000 in the container |
| E3 | `flashinfer-vt` overlay: build from `flashinfer-overlays/vt/MANIFEST.json` per `BUILD.md`/`FLASH_NEXT_FAST.md` into `/srv/llm-cache/speedy/<tag>/flashinfer-vt`; compare file list + sha with reference copy (architecture section 3). | diff report committed |
| E4 | `scripts/prebuild-jit.sh` in recipe repo: runs FlashInfer/SGLang JIT warmup ops and Cake build **without model**, writes caches under `/srv/llm-cache/speedy/<tag>/`. | second run compiles 0 objects |
| E5 | Launch script `container/run.sh` reproducing `speedy-sm120-engine-refs/launch-replay.sh` (donor flags) but: model `/srv/llm-models/Qwen3.8-Flash-Next-NVFP4`, port 8001, caches from E4, no `/tmp` paths, admin key from credentials. First boot under GPU lock. | server ready, 20 chat requests OK, log shows `#tokens` KV and Cake identity |
| E6 | Checkpoint compatibility: donor was qualified on RadixArk; now nvidia NVFP4. Compare `config.json`, `hf_quant_config.json`, shard layout, MTP weights vs donor expectations; record differences in `bench/CHECKPOINT-NVIDIA-NVFP4.md`. Run gsm8k 250 + mmlu 250. | file + acc numbers committed |
| E7 | Baseline: C1-C8 x3 with `bench.sh` -> `bench/runs/<date>-lkg-p16/`. | identity + summary committed |
| E8 | Quadlet `speedy.container` in llm-infra-setup (port 30000, UUID, mounts, healthcheck). Not enabled until judge OK. | file committed |

## Lane P - patches
Process: architecture section 5 (P0-P8). Order: architecture section 6, waves A -> F.
One family per task id = catalogue id (A1 ... F5). Start Wave A only after E7.

## Lane W - patch watch
| Id | Task | Done when |
|---|---|---|
| W1 | Sweep since 2026-11-20: `sgl-project/sglang` PRs+commits (keywords: sm120, blackwell, nvfp4, fp4, qwen3.8, flash-next, qsa, mtp, nextn, eagle, hicache, nixl, mamba, gdn, cake, ple), `flashinfer-ai/flashinfer` releases+PRs, `triton-lang/triton` releases, forks `aiueo52/sglang-rtxpro6000`, `aiueo52/hyperburst-rtxpro6000`, `jpezzulli/sglang-rtxpro6000`, `Lesilva/qwen38-flashnext-nvfp4-kv`, `hyudryu/Qwen3.8-Flash-Next-FP4-1xRTXPro6000`. Use `git fetch` of the remotes in `speedy-sglang` + GitHub web. | `docs/patch-watch/2026-12-02.md` table: id, link, date, status, WHY, touched files, present-in-speedy/next (line coverage), proposed wave, risk |
| W2 | Repeat W1 every 2 days for new items only (automation). | new dated file per run |
