> **DEPRECATED as production route on 2026-12-04, superseded by `docs/plan-v3-2026-12.md`; kept as the long-term upstream track.**

# Speedy architecture 2026-12 (binding for all agents)

Owner of this file: flagship judge (Opus). Executors (`github-copilot/mai-code-2-flash`) follow it
literally; they never change it. Task list: [agent-taskpack-2026-12.md](agent-taskpack-2026-12.md).
Repo map: [repo-map.md](repo-map.md). History/plan: [plan-2026-12-p16-rebuild.md](plan-2026-12-p16-rebuild.md).

## Contents
1. Goal and targets
2. Host facts (P16)
3. Source architecture
4. Runtime architecture
5. Patch intake pipeline
6. Patch catalogue (what goes in, in which order)
7. Measurement contract
8. Durability contract

## 1. Goal and targets

**North star (owner, 2026-12-03): one product, `speedy-nightly`** - a modern, conceptually clean
SM120 stack: current **upstream SGLang nightly** + **HyperBoost speed** + **Lesilva NVFP4 KV** +
selected **Pennyroyal** patches + newest **FlashInfer/Triton SM120** work + **own kernels** where
something is missing. A showcase project: future-proof, upstream-mergeable.

Design rules (binding for every patch):
1. **Native NVFP4 end to end.** Weights (FP4-Local QAD), KV cache and PLE stay NVFP4; attention/MoE
   consume NVFP4 directly. Convert to FP8/BF16 only where the hardware path requires it; no duplicate
   weight copies (P0.2b rejected for that reason). Every remaining conversion is listed with its cost.
2. **Save RAM and VRAM** wherever it does not cost speed (packed PLE, exact pins, no scratch copies).
3. **Upstream form.** Each patch = one clean commit in a family branch, written so it could be a PR to
   upstream; rebasing onto a new nightly stays routine.
4. **Measured.** Every family proves its value by ABBA; the donor (T1) is only the speed yardstick and
   gets no development beyond running FP4-Local for a fair comparison.

One engine, one checkpoint, one launch: **Qwen3.8 Flash-Next NVFP4 on RTX PRO 6000 (SM120)**,
NVFP4 KV cache, MTP, maximum C1-C4 speed for coding agents, later HiCache.

Values below are **wishes, not gates** (owner, 2026-12-03). Work by Pareto: a speed loss is fine if
the quality gain is worth it, and vice versa. KV: >= 1.2 M tokens is the floor (C6 works well,
C8 still fine); grow KV only as far as it helps the concurrency we actually run. Production will
likely be fixed at C4-C8; **measure C1-C12** to see scaling (C12 is the useful maximum because of
KV pressure). A surprisingly high C12 result would raise the priority of more KV capacity.

| Metric | Last measured (t15, 30.11.) | Wish |
|---|---|---|
| C1 decode | 449.9 tok/s (A16d) | 500 |
| C4 / C8 aggregate | 689 / 805 tok/s | 800 / 1000 |
| KV pool | 932,288; Q22 arm 1,288,832 | >= 1.2 M (floor), more only if C8-C12 needs it |
| Host RAM | ~55 GB (PLE pinned) | <= 40 GB, leaves room for HiCache |
| Startup to ready | 281 s (rc2) / 46 min with JIT storm | < 240 s warm, no JIT with model loaded |

## 2. Host facts (P16, verified 2026-12-02)

| Item | Value |
|---|---|
| OS | Ubuntu 24.04.4 (Siemens managed), sudo NOPASSWD, root umask restrictive -> `chmod a+r` files written as root |
| GPU engine | RTX PRO 6000 Blackwell, UUID `GPU-780d3589-9811-40ec-db66-93a9146697f3` (index 1). Never use index. |
| GPU other | RTX 3500 Ada (index 0) - excluded from engine |
| Driver / CUDA | 595.99.02 / toolkit 13.5.37 at `/usr/local/cuda-13.5` |
| RAM / disk | 78 GB / LVM 1.8 TB, no ZFS, `/srv -> /home/z000g9hu/srv` |
| Podman | 4.9.3 rootless; CDI via `nvidia-cdi-refresh` + drop-in `/etc/systemd/system/nvidia-cdi-refresh.service.d/podman49-compat.conf` (strips `additionalGids`) |
| GPU in container | `podman run --device nvidia.com/gpu=GPU-780d3589-9811-40ec-db66-93a9146697f3 ...` (verified) |
| Checkpoint | `/srv/llm-models/Qwen3.8-Flash-Next-NVFP4` = `nvidia/Qwen3.8-Flash-Next-NVFP4@fc694b54` (124 GB, MTP head FP8 in `model-fp8-mtp-ple.safetensors`). Owner decision: **no RadixArk**. `FP4-Local` partial download kept, unused. H4 head: `/srv/llm-models/Qwen3.8-Flash-Next-MTP-H4@cbae682` (BF16) |
| HF quirk | `hf download` gets 403 on `.py` files (proxy); fetch those via `GIT_LFS_SKIP_SMUDGE=1 git clone https://huggingface.co/<repo>` and verify `SHA256SUMS` |

## 3. Source architecture

**Base line (owner decision 2026-12-03):** the *donor* = HyperBoost tree `aiueo52/sglang-rtxpro6000
flash-next-fast` (its own upstream base, 2026-08) + our commits, refreshed to `7fc255d`
(`feat/A0-donor-refresh`). It is the max-speed line. Official checkpoint support
(`nvidia/Qwen3.8-Flash-Next-FP4-Local`) is ported INTO it from the rc2 line (A0.5: CSF scales,
NVFP4 PLE + modelopt_mixed, exact PLE pin). **Not a base:** `rc/qwen38-rc5*` (upstream 2026-11-23 +
HyperBoost ports) - failed experiment as a base, kept as **reference** (ideas may be ported later
as single `feat/*` families); `speedy-rc2` - source of loader patches only.
Build order (as originally intended): (1) upstream SGLang + HyperBoost = speed baseline,
(2) adapt the official NVIDIA checkpoint, (3) NVFP4 KV cache. Upstream PRs must stay cherry-pickable
into this line (Waves B/C), so keep our delta small and in separate commits.

**Two tracks (owner requirement 2026-12-03: current upstream nightly + current FlashInfer/Triton):**
| Track | Content | Role |
|---|---|---|
| T1 `donor` | HyperBoost tree (upstream base 2026-08-27, 173 HyperBoost commits) + FP4-Local + NVFP4 KV | production now, **speed reference** |
| T2 `speedy-nightly` | current `upstream/main` + HyperBoost ported as families + our families; FlashInfer/Triton latest | target line; becomes production when it matches T1 |
- T2 gate after every family: ABBA vs T1 at C1/C4/C8; < 98 % of T1 -> stop and find the gap before the next family (rc5 lacked this).
- Where upstream already has an equivalent, take upstream and drop the HyperBoost code.
- Family map: `docs/hb-family-map.md` (173 commits -> family, upstream-equivalent yes/partial/no).
Checkpoints: FP4-Local = target (QAD, RTX PRO 6000 validated by NVIDIA, PLE NVFP4 ~26.8 GiB);
`nvidia/...-NVFP4` = datacenter PTQ (B200/B300), 6 GiB more GPU weights, not used.

```
thomasdenk79-cyber/sglang (origin)            /srv/community-repos/speedy-sglang
  speedy/main      <- only qualified merges (start = lkg-sm120-f9bf31a)
  speedy/next      <- integration of the current phase
  feat/<id>-<slug> <- one patch family each, branched from speedy/next
  archive/*        <- frozen history (donor, rc-line), never rewritten
  wip/p16/*        <- unreviewed work, pushed same day
```

- **Engine code lives only in `speedy-sglang`.** Notes, bench, register, container recipe in
  `speedy-luni-sglang-rtx6000`.
- Remotes: `upstream` sgl-project, `donor` aiueo52/sglang-rtxpro6000, `pennyroyal`
  jpezzulli/sglang-rtxpro6000. Extra worktrees: `/srv/community-repos/speedy-wt/<id>` only.
- Integration order is fixed: `feat/*` -> PR-style merge into `speedy/next` (no squash, keep
  authorship, `Co-authored-by` agent) -> after phase gate fast-forward `speedy/main` + tag
  `lkg-p16-YYYYMMDD-N`.
- FlashInfer: donor needs the `flashinfer-vt` overlay built from `flashinfer-overlays/vt` +
  `MANIFEST.json` on top of `flashinfer-python==0.6.17`. Reference copy of the last built overlay:
  `~/orapg-lab-backup/srv/community-repos/sglang-rtxpro6000/flashinfer-vt` (99 MB, read-only).

## 4. Runtime architecture

| Layer | Decision |
|---|---|
| Image | base image `localhost/speedy-sglang-base:<sha8>` (lock + engine dependency list); recipe `container/` in this repo; base `docker.io/nvidia/cuda:13.0.2-devel-ubuntu24.04`, Python 3.12.3 (uv), Rust 1.92.0; pins in `container/lock.txt` = donor stack (torch 2.13.0+cu130, flashinfer-python 0.6.17, sglang-kernel 0.4.6.post1+cu130, triton 3.7.1, nvidia-cutlass-dsl 4.6.2, apache-tvm-ffi 0.1.11, nixl-cu13 1.4.0) |
| Engine source | worktree **mounted read-only** at `/opt/sglang`, imported via `PYTHONPATH=/opt/sglang/python` (no install); Rust extensions built in place once per worktree by `container/prebuild.sh` -> code change needs no rebuild |
| Caches | host `/srv/llm-cache/speedy/<image-tag>/{jit,flashinfer,triton,torch-ext,cuda,cute,nvfp4,tmp}` mounted rw; prebuilt by `scripts/prebuild-jit.sh` **without model loaded**; `FLASHINFER_NINJA_JOBS=8`, `MAX_JOBS=8` |
| Cake package | built once per engine sha by `scripts/cake_qsa/build_cake_qsa_sm120.py` into `/srv/llm-cache/speedy/<tag>/cake`; identity sha recorded |
| Model | `/srv/llm-models/Qwen3.8-Flash-Next-NVFP4` mounted ro |
| Service | Quadlet `speedy.container` (in `llm-infra-setup/quadlet`), port `127.0.0.1:30000`, `--network llm-inference`, `Notify=healthy`, restart on-failure, GPU by UUID |
| Lanes | `:30000` = production (speedy/main), `:8001` = A/B candidate lane; never both at once (one GPU) |
| Observability | `--enable-metrics` scraped by Prometheus; logs via Alloy -> Loki; Grafana dashboard `speedy` |
| Router | LiteLLM `Luni/*` -> `:30000`, cloud fallback stays |

## 5. Patch intake pipeline (every patch, no exceptions)

| Step | Who | Gate (all must pass) |
|---|---|---|
| P0 Card | executor | `patches/register.yaml` entry: id `QFN-NNNN`, source (PR/commit/file), WHY (speed, kv, ram, quality, deps, comfort, correctness), touched files, risk (`spec/MTP path` = high) |
| P1 Port | executor | branch `feat/<QFN>-<slug>` from `speedy/next`; `git am`/cherry-pick, else manual port; presence proof = line-level coverage, not `git apply --check` |
| P2 Static | executor | `python -m py_compile` on touched files; `ruff check` touched files; `git diff --check` |
| P3 CPU tests | executor | the patch's own tests + `test/registered` files matching touched modules; all pass |
| P4 GPU smoke | executor, GPU lock | boot on `:8001` with `bench/profiles/default.env`; no Traceback except known torchcodec block; 20 chat requests OK; KV tokens logged |
| P5 Accuracy | executor | gsm8k 250 + mmlu 250 within +-4 items of control |
| P6 Speed | executor | ABBA (control, cand, cand, control) at C1-C12 (at least C1, C2, C4, C6, C8, C10, C12), BetterBench `d00ad5e`, same profile; `benchmark-identity.json` |
| P7 Verdict | judge | ACCEPT if no metric < -1.0 % and (gain >= +1.0 % in any of C1/C4/C8/KV/RAM/startup, or a WHY that is not speed). Otherwise **HOLD-REWORK, never silent drop** (see rule below). REJECT only if the patch is conceptually wrong for the target architecture (section 1), or breaks correctness that cannot be fixed |
| P8 Land | executor | merge into `speedy/next`, push, register `gpu_validated: true` + evidence path |

Patch families that touch the same files are tested **together** as one unit (see `patch-groups.md`
in `speedy-sm120-engine-refs`).

**Concept first, never drop good ideas (owner rule 2026-12-03):**
- A neutral or negative measurement does NOT reject a patch. Past "losers" were mostly incomplete
  implementations (a missing piece, wrong flag, untouched follow-up path) or preparation for later
  patches. Verdict = `HOLD-REWORK` with a written hypothesis of what was missing; the branch stays.
- Decide by concept: if a patch fits the native-NVFP4 data path and removes a conversion, copy or
  sync, it is kept and its implementation is fixed until it measures as expected.
- Preparatory patches (APIs, layouts, buffers for a later kernel) are judged together with the
  patch they enable.
- Only correctness failures and concept conflicts end a patch; record the reason in
  `patches/register.yaml`.

## 6. Patch catalogue

Order = execution order. `src` paths are relative to `~/orapg-lab-backup/srv/community-repos/`.

### Wave A0 - donor refresh (found 2026-12-02, do FIRST)
`donor/flash-next-fast` moved `8edd1fa` -> `7fc255d` (14 commits, 2026-11-27..12-01): NVFP4 GDN
projection + H4 draft trims + width table v2 (`79bd3ed`), key-split QSA indexer prefill (`0a75869`),
HiCache mamba H2D ordering (`800db27`), start-up path switches (`b3048f4`, `70818676`), GDN prefill
warm-up + on-disk DSL cache (`9408911`, `7fc255d`), admin key out of argv (`b4dab6f`), `h4-trims/`
patch set 01-05 (`27c312c`). Upstream claims: cold start 170 s -> 31.5 s, C1 392-395 tok/s stock head.
| Id | Task |
|---|---|
| A0.1 | Rebase our 27 donor commits (`archive/donor/flash-next-fast..lkg-sm120-f9bf31a`) onto `donor/flash-next-fast@7fc255d` -> `feat/A0-donor-refresh`; conflicts resolved file by file, list in commit message |
| A0.2 | Apply `h4-trims/patches/01-05` (their `apply.sh`), tested as one family |
| A0.3 | **H4 MTP head** `/srv/llm-models/Qwen3.8-Flash-Next-MTP-H4` (`aiueo52/...@cbae682`, BF16, 31 tensors). Our checkpoint ships the MTP head as FP8 (`model-fp8-mtp-ple.safetensors`, 3101 `mtp.*` tensors) -> check `apply_head.py`/`USAGE.md` whether H4 can replace it (BF16 draft, `--speculative-draft-model-quantization unquant`). Claimed +13.7 % C1. |
| A0.4 | Control = rebased tree without A0.2/A0.3; ABBA per section 5 |

### Wave A - restore A24 quality on P16 (base for everything)
| Id | Patch | Source | Note |
|---|---|---|---|
| A1 | donor A delta (21 lines `nvfp4_dense.py`) | `archive/donor/donor-a-filetree-20261127` | cherry-pick |
| A2 | MTP dense, MTP index share | `speedy-evidence-2026-11-27/patch-work/patches/0001,0002` | a16 0001/0002 |
| A3 | SM120 NVFP4 MoE routed scaling factor | `speedy-evidence-2026-11-27/opus-recheck-2/patches/0008` | correctness |
| A4 | QSA keep scratch alive for CUDA graph | `.../opus-recheck-2/patches/0009` | correctness |
| A5 | QSA indexer test fake `index_n_heads` | `.../opus-recheck-2/patches/0007` | test only |
| A6 | Triton GQA KV-head fix | upstream `40723a52` | quality |
| A7 | HiCache buffer_only write_back refusal | upstream `cc3e9dc0` | correctness |
| A8 | Cake stream warning -> debug (0003b) | rewrite from `A24-LEDGER.md` description | comfort |
| A9 | Cake counter fix, QSA ring fallback | check if already in `c3a7545`; else rebuild from `A24-LEDGER.md` + `speedy-evidence-2026-11-27/sm120-port` | correctness |
| A10 | Q22 capacity profile | flags from `speedy-evidence-2026-11-27/q22-sidecar.json`; `DISPLAY_RESERVE_GB` sweep 4.2 -> 3.0 -> 2.0 | KV >= 1.29 M |
HOLD-REWORK (not dropped): `0003-cake-workspace-owner` (assert breaks), Q23 sync fix (-2 %), A25 FlashInfer package (C8 -1.3 %), P0.2b cached FP8 copy (concept conflict: duplicate weights - superseded by native NVFP4).

### Wave B - merged upstream ports (low risk)
B1 #45520 SM12x NVFP4 MoE auto runner; B2 #48249 exact-size PLE pin; B3 #53368/#53369/#53370 SM120
low-M NVFP4/MXFP8 MoE; B4 startup caches QFN-0145/0146 + CSF fast decode QFN-0147 from
`archive/rc-line/*`; B5 `fix/mamba-slot-admission`, `fix/ple-async-crash` from rc-line.

### Wave C - open upstream PRs (medium risk, one each)
C1 #48262 SM120 SwiGLU (sync with donor kernel, lift 512 cap with preallocated workspace);
C2 #43471 native NVFP4 KV prefill vs donor P0.2c; C3 #54021 QSA verify-row scorer SM120;
C4 #54520 adaptive GDN verify width; C5 #54326 MTP draft cache placement; C6 #54731 compressed QSA +
MTP unified memory; C7 #41624 packed NVFP4 PLE (RAM -> HiCache headroom).

### Wave D - pennyroyal and rc-line features
D1 pennyroyal 3.1.6 `0002-optional-mamba-pingpong-fix` (`qwen38-wt-gpuq-handback-base/patches/pennyroyal-3.1.6`);
D2 adaptive MTP policy configs (`configs/adaptive-next-tiered.json`) vs donor `w16_c4.json`;
D3 learning draft vocab (`archive/rc-line/feat/adaptive-draft-vocab`, LRU `archive/donor/luni-donor-lru`);
D4 KV/scheduler admission (`feat/kv-admission`, `feat/sched-tier-admission`).

### Wave E - own kernels/new patches (hypothesis first, Q20 profile: 22.26 ms/step)
E1 host overhead: overlap scheduler, CUDA-graph the draft+verify loop (15.7 ms host `run_batch`);
E2 `nvfp4_swiglu_moe::persistent_main` 7.9 ms: tile/occupancy for M 8-64, SM120 autotune table;
E3 Cake workspace single allocation + lane buffer sharing (KV beyond 1.3 M);
E4 W8A16 skinny GEMV fusion, HC side-stream fusion;
E5 FlashInfer 0.7.6 (`sm120f` JIT cache) private rebase - only after Wave A-C are stable.

### Wave F - HiCache (after `lkg-p16` with Wave A-C)
F1 file backend + NVFP4 scale sidecars + write-complete fsync ack (`feat/qsa-nvfp4-hicache`,
`hicache-nvfp4-design.md`); F2 `wait_complete` vs upstream `earliest_completion` #53235;
F3 #54325 short-prefix L3 skip; F4 NVMe tier `/srv/llm-cache/kv-ssd` restart reuse; F5 NIXL POSIX
only if F1 TTFT is the bottleneck.

## 7. Measurement contract
- Driver: `/srv/luni-repos/luni-base/scripts/bench/bench.sh`; BetterBench pinned `d00ad5e`
  (clone to `/srv/community-repos/BetterBench`).
- Profiles: `bench/profiles/default.env` (A24 + Q22 flags) is the control for every A/B.
- Evidence: `bench/runs/<date>-<id>/` with `benchmark-identity.json`, server log, summary.md.
- Never compare warm-prefix and cold numbers; never compare across checkpoints or images.
- GPU lock: `flock /srv/llm-cache/speedy/gpu.lock <cmd>`; one GPU job at a time.

## 8. Durability contract
- No code in `/tmp`. Push every branch the same day. Run
  `/srv/luni-repos/luni-base/scripts/repo-durability-check.sh` at the end of each task.
- Commit identity: `Thomas Denk <thomas.denk@siemens.com>` + `Co-authored-by: <model>`.
