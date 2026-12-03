# speedy-nightly concept (requirements, goals, design, implementation, test frame)

Owner: flagship judge. Binding for every agent and ticket. Tickets: [`tasks/`](../../tasks/README.md),
generated from [`tasks/plan.yaml`](../../tasks/plan.yaml). Hardware/data-flow design: [sm120-architecture.md](sm120-architecture.md). Detail evidence:
[architecture-2026-12.md](../architecture-2026-12.md), [hb-family-map.md](../hb-family-map.md),
[patch-watch/2026-12-03.md](../patch-watch/2026-12-03.md),
[patch-watch/2026-12-03-internet.md](../patch-watch/2026-12-03-internet.md).

## Contents
1. Requirements (R)
2. Goals and wishes (G)
3. Working rules (W)
4. Coarse concept
5. Detailed concept per component
6. Implementation concept
7. Test frame
8. Roles, models, escalation
9. Open decisions

## 1. Requirements (R) - owner, 2026-12-02/03

| Id | Requirement |
|---|---|
| R1 | Base = **current upstream SGLang nightly**; upstream patches must stay cherry-pickable at any time. No old SGLang base for the product. |
| R2 | **FlashInfer and Triton current** (release or nightly), so newest SM120 kernels and patches are usable. |
| R3 | **HyperBoost speed** (aiueo52 donor) is the speed reference; the product must reach it. |
| R4 | **NVFP4 KV cache** (Lesilva line, our QSA NVFP4 + Cake decode). |
| R5 | **Official checkpoint `nvidia/Qwen3.8-Flash-Next-FP4-Local`** (QAD, validated by NVIDIA on RTX PRO 6000). No RadixArk. |
| R6 | **Native NVFP4 end to end**: weights, KV, PLE, scales stay in their packed format; no FP16/BF16/FP8 conversion unless the hardware path needs it. Direct beats convert (time + RAM). |
| R7 | **Save RAM and VRAM** where sensible (packed PLE, exact pins, no duplicate copies, skip unused vision tower). |
| R8 | **MTP / speculative decoding is the main speed gain**; includes our **self-learning draft token map** (refined from hyudryu's dynamic ring). |
| R9 | **Best of all worlds**: Pennyroyal, vLLM, TensorRT-LLM, TokenSpeed, other forks (SGLang/vLLM/FlashInfer/Triton), papers; foreign ideas are explicitly wanted. |
| R10 | **Clean showcase**: each patch is a clean commit in a family branch, upstream-PR quality, documented WHY. |
| R11 | **Durability**: no code only local or in `/tmp`; push same day (`luni-base` remote durability rule). |
| R12 | **Low AI cost**: cheap executor model does the work; flagships only where needed (section 8). |
| R13 | **Orchestration by tickets** (task_NNN.md with dependencies, prerequisites, model, acceptance) - runnable by `luni-ai-operator` later. |
| R14 | Text-only serving (coding agents): vision tower not loaded (`--language-model-only`). |

## 2. Goals and wishes (G) - wishes, not gates

Pareto: a speed loss is fine if a worthwhile quality gain comes with it, and vice versa.

**Optimisation order (owner 2026-12-03):** (1) speed and quality first; (2) then balance resources -
KV cache, HiCache, RAM, VRAM - so speed and quality stay in balance with what the host has. Memory
hierarchy for that step: **VRAM >> RAM >> SSD**. The KV-to-concurrency ratio is not a fixed rule; it depends on
agent role (explorer, architect, implementer), checkpoint and workload.
**Scaling measurement:** always measure up to the upper limit to learn whether and how we scale - run with
`--max-running-requests 12` and CUDA graphs for decode batch sizes 1..12 (`--cuda-graph-bs-decode 1 ... 12`).
The production sweet spot (likely C4-C8) is chosen afterwards from the curve.
**No artificial bottlenecks while developing (owner 2026-12-03):** every benchmark/comparison during patch
and kernel work runs with the `dev-bench` profile - max-running 12, decode graphs 1..12, generous Mamba
slots (no slot admission limit at C12), KV sized for the benchmark prompts (no eviction/retraction, no
queueing from KV pressure). A run that shows slot waits, retractions or KV evictions is invalid for
comparison. The resource-balanced `prod` profile (KV >= 1.2 M, HiCache) is tuned later.

| Id | Metric | Last known | Wish |
|---|---|---|---|
| G1 | C1 decode tok/s | 449.9 (A16d, RadixArk, t15) | 500 |
| G2 | C4 / C8 aggregate tok/s | 689 / 805 | 800 / 1000 |
| G3 | Scaling C1-C12 | not measured beyond C8 | measured every RC with max-running 12 + graphs 1..12; sweet spot chosen from the curve |
| G4 | KV pool (NVFP4 tokens) | 971,904 with 24 Mamba slots (FP4-Local, P16, 2026-12-03) | **>= 1.2 M floor** (C6 good, C8 ok); more only if C8-C12 results justify it |
| G5 | Host RAM peak | 39 GB (FP4-Local, packed PLE) | <= 40 GB, leaves room for HiCache |
| G6 | VRAM for weights | 77.1 GB loaded vs 68 GiB on disk | close the gap (CSF scales, MTP embed copy) |
| G7 | Start to ready (warm caches) | 30-40 min first start | < 4 min warm; donor claims 31.5 s cold start |
| G8 | Accuracy | gsm8k 240/250, mmlu ~219/250 | within band of reference |
| G9 | HiCache | prepared, not active | file backend + `wait_complete` after the base is stable |

## 3. Working rules (W)

| Id | Rule |
|---|---|
| W1 | **Concept first.** Get the native-NVFP4 data path conceptually clean; patches are implementations of the concept. |
| W2 | **Never drop a good idea on one measurement.** Neutral/negative = `HOLD-REWORK` with a hypothesis of what is missing (usually our own bug or a missing follow-up). Preparatory patches are judged with what they enable. Drop only on concept conflict or unfixable correctness. |
| W3 | **Do not give up early.** Executors keep fixing; stop only after 3 genuinely different attempts on the same error, then escalate (section 8). |
| W4 | **Clean statements.** Every claim has a benchmark identity (engine SHA, image, checkpoint, flags, cache state), ABBA or matched control, cold vs warm never mixed. |
| W5 | **Bundle tests sensibly.** Reuse earlier evidence (t15 campaigns, Q-series) where the code path is identical; test families together when they touch the same path; full ABBA only at family gates and RCs. |
| W6 | **One GPU job at a time** (`/srv/llm-cache/speedy/gpu.lock`); no JIT compile with a loaded model; JIT jobs capped. |
| W7 | Upstream first: if upstream has an equivalent, take upstream and drop own code. |

## 4. Coarse concept

**Where the lines stand (git merge-base vs upstream/main, 2026-12-03):**
| Line | Upstream base | On top | Note |
|---|---|---|---|
| rc2 `speedy-rc2` | 2026-11-18 (modern) | 62 own commits (FP4-Local loader, NVFP4 KV, HiCache file, Pennyroyal ideas as patches) | not Pennyroyal-based; ~210 tok/s C1 (no HyperBoost) |
| rc5 / rc5-p1 | 2026-11-23 (modern) | rc2 approach + 18 re-built HyperBoost patches | failed experiment (speed lost), reference only |
| donor (T1) | **2026-08-27 (old)** | 174 HyperBoost commits (aiueo52) + 32 own | HyperBoost fork never merged newer upstream |
| speedy-nightly (T2) | current nightly | HyperBoost families + own families, gated vs T1 | the product |


**Product:** `speedy-nightly` = upstream nightly + HyperBoost families + our families (FP4-Local, NVFP4 KV,
Cake, SM120 MoE fixes, self-learning token map) + selected Pennyroyal/vLLM/TRT-LLM/fork ideas + own kernels.

**Anti-rc5 rules for T2 (review 2026-12-03):** (1) rc5 post-mortem first (T029); (2) T1 profile ledger =
per-component ms/token reference; each T2 family must reach parity on ITS components (kernel replay bench),
not only end-to-end; (3) the T2 baseline is upstream + our loader family (stock upstream cannot load
FP4-Local: no CSF, no NVFP4 PLE, no NVFP4 QSA).

**Two tracks:**
- **T1 donor** (aiueo52 HyperBoost tree @ `7fc255d` + our commits + A0.5 FP4-Local port): speed yardstick and
  interim production. Minimal investment.
- **T2 speedy-nightly**: the product. Built family by family on current upstream, each family gated against T1.

**Data path target (R6):**
```
checkpoint (NVFP4 packed + CSF scales)
  -> GPU weights: NVFP4 packed, scales in the format the kernel reads (goal: no CSF expansion copy)
  -> MoE / dense GEMM: native SM120 FP4 MMA (no BF16/FP8 fallback)
  -> attention: QSA + GDN read NVFP4 KV directly (Cake decode, native NVFP4 prefill)
  -> KV cache: NVFP4 + block scales (HiCache moves pages + scale sidecars, no re-quantization)
  -> PLE: packed NVFP4 table in pinned host RAM, gathered and decoded on the fly
  -> MTP head: one representation, no duplicate BF16 embed/lm_head copies
```
Every remaining conversion is listed in the VRAM/RAM budget (task T022/T023) with cost and owner.

**Phases:** P0 infra -> P1 T1 reference on P16 -> P2 data-path audit -> P3 T2 skeleton on nightly ->
P4 T2 families -> P5 RC1 -> P6 native-NVFP4 removals and own kernels -> P7 HiCache -> P8 RC2 major ->
P9 continuous patch watch.

## 5. Detailed concept per component

| Component | T1 state (donor) | T2 decision | Sources | Conversions to remove |
|---|---|---|---|---|
| Model `qwen4_exp` | donor file +3,152 lines | start from **upstream** `qwen4_exp.py` (16/22 HB model commits have upstream equivalents), port the 6 HB-only pieces | upstream, hb-family-map | duplicate BF16 MTP embed table (1.18 GB) |
| Loader / checkpoint | A0.5 port of rc2 CSF + NVFP4 PLE | upstream loader + #46153 (CSF) + #41624 (PLE NVFP4) + exact pin #48249 | rc2, upstream PRs | CSF scale expansion (~7.5 GiB VRAM) -> kernels read compressed or packed scales |
| QSA attention | HB QSA + Lesilva NVFP4 KV + Cake | upstream QSA + #54021 grouped scorer + 49b9657 shared key reads + Cake decode + Lesilva c0036019 | upstream, Lesilva, FlashInfer | NVFP4 KV -> FP8 per tile (only temporary, proven) |
| GDN linear attention | HB GDN + overlays | upstream GDN + 75d24d4 (no clone) + HB on-disk DSL cache | upstream, HB 7fc255d | state clones |
| MoE | SM120 SwiGLU fused (donor fixes f9bf31a/407a510/c316ea4) | upstream runner (#45520, 2814704) + fused SwiGLU (#48262) + donor fixes + >512-row workspace | upstream, NVIDIA PRs, Lesilva | generic BF16/FP8 fallback |
| Dense / GEMV | W8A16 GEMV (HB) | native NVFP4 dense (b12x/CUTLASS SM120) where faster, else HB GEMV | FlashInfer b12x, CUTLASS 79d | W8A16 BF16 copies |
| Hyper-connections | HB fused kernels | port HB hc kernels; compare upstream `_HCNorms/_MixStreams` | HB, upstream | - |
| MTP / spec decode | NEXTN 15 steps, adaptive w16, token map 49152 | upstream spec + HB adaptive + H4 trims + vLLM MRV2 async ideas + 616acaa host-work cut | HB, upstream, vLLM | draft head copies |
| Draft token map | LRU/learning variants in archive refs | **self-learning token map** (best variant per W2 report) as family | own, hyudryu, vLLM #59740 | - |
| KV budget | 971,904 @ 24 Mamba slots | >= 1.2 M with 48 slots: close VRAM gap, Mamba sizing, unified QSA/MTP arena (#54731) | upstream PR | fixed partitions |
| PLE | packed NVFP4 25.6 GB pinned | keep; THP backing; upstream 0977d22 file/pinned offload | rc2, upstream | none |
| HiCache | off | file backend + scale sidecars + `wait_complete`/`earliest_completion` + 4791be01 stream-fenced write-back; NIXL only if needed | own design, upstream | re-quantization on reload |
| Startup | 30-40 min first, autotune cached | prebuild per image, autotune replay, GDN kernel disk cache, bytecode cache | HB, own QFN-0145/0146 | JIT at load |
| Deps | torch 2.13 cu130, FI 0.6.17, Triton 3.7.1 | newest torch cu13x, FlashInfer >= 0.7.6 (sm120f JIT cache), Triton >= 3.9 | upstream | - |

## 6. Implementation concept

- **Repos:** engine `/srv/community-repos/speedy-sglang` (`origin` = `thomasdenk79-cyber/sglang`);
  notes/recipe/tickets `/srv/community-repos/speedy-luni-sglang-rtx6000`.
- **Branches T2:** `nightly/base-YYYYMMDD` (pure upstream pin) -> `nightly/next` (integration) ->
  `nfam/<family>` per family -> tag `rc-nightly-N`. T1: `feat/A0.5-fp4local`.
- **Nightly rebase:** weekly, or when a needed upstream PR lands; replay family branches in plan order;
  conflicts resolved per family with the same gate.
- **Container:** base image per lock (`container/lock.txt` + engine deps), engine mounted ro, Rust ext
  prebuilt in tree, caches per engine SHA; T2 gets its own lock with newest torch/FlashInfer/Triton.
- **Tickets:** `tasks/plan.yaml` is the single source; `tools/gen_tasks.py` writes `tasks/task_NNN.md`.
  Status lives in `plan.yaml` (`todo|work|done|hold-rework|blocked`). Every ticket ends with commit SHA,
  evidence path, report in `tasks/reports/task_NNN.md`.
- **Evidence:** `bench/runs/<date>-<ticket>/` with `benchmark-identity.json`, logs, summary.

## 7. Test frame

**Statistics (review 2026-12-03):** single +-4 items of 250 and +-1 % speed are inside the noise. Use: gsm8k
full (1319) or >= 3 seeds, mmlu >= 1000 items, paired comparison per item; thinking-ON reference; a
long-context accuracy test (needle/RULER-style at 64K-256K); speed = >= 3 repeats per arm with median and
spread, effect claimed only if outside the A/A spread measured on the same day. Measure C10/C12 only with
`--max-running-requests` >= 12.


| Level | When | What | Pass |
|---|---|---|---|
| L0 static | every commit | py_compile, pyflakes (no undefined names), ruff on touched files, `git diff --check` | clean |
| L1 CPU | every ticket | unit tests of touched modules in the container | pass or documented skip |
| L2 GPU smoke | every engine change that runs | boot, 20 chat requests, KV tokens, accept len, no Traceback (torchcodec block ignored) | boots, answers correct |
| L3 accuracy | family gate, RC | gsm8k 250 + mmlu 250 (thinking on, same template) | within band (+-4 items) |
| L4 speed ABBA | family gate, RC | BetterBench `d00ad5e` via `luni-base/scripts/bench/bench.sh`, C1,C2,C4,C6,C8,C10,C12, 48 req/level, control-candidate-candidate-control | Pareto judgement (G are wishes) |
| L5 soak | RC | 2 h agent replay (coding map replay), memory drift, no errors | stable |
| L6 long context | RC | 128K/256K/500K prompts cold vs cached (separately reported) | no failure |

## 8. Roles, models, escalation

| Role | Model | Use |
|---|---|---|
| Executor (default) | `github-copilot/mai-code-2-flash`, max reasoning | ports, debugging, builds, tests, research, ticket expansion |
| Second opinion / reviewer | `mai-code-2` (qualified 2026-12-03, ~50 % cheaper); fallback Terra, Sol | independent review of non-trivial tickets; one per ticket where marked |
| Judge, concept, RC review | Opus 5.5 | concept, plan, family gates with disputes, every RC, escalation level 1 |
| Cross-judge / architect | Astra 6.2 and Fable 5.2, alternating | major release (RC2), architecture disputes, escalation level 2 when Opus is stuck |

Exact model IDs (OpenCode, `provider/model#variant`): executor `github-copilot/mai-code-2-flash`
(variant max reasoning); cheap reviewer `github-copilot/mai-code-2` (fallback `github-copilot/gpt-6.1-terra`,
`github-copilot/gpt-6.2-sol`); judge `github-copilot/claude-opus-5.5`; cross-judges
`github-copilot/gpt-6.2-astra`, `github-copilot/claude-fable-5.2`. Catalog: `tasks/models.yaml`.

Escalation: executor stuck after 3 genuinely different attempts -> reviewer model tries once with the
executor's notes -> Opus -> Astra/Fable (alternating). Flagships only as much as needed (R12).

## 9. Decisions and open points
- **Checkpoint history (owner statement 2026-12-03, binding):** the donor runs on t15 used the NVIDIA
  FP4-Local checkpoint (small NVFP4 PLE - RadixArk's large PLE cannot run on the 64 GB t15). References to
  RadixArk / `Qwen3.8-Flash-Next-NVFP4` / 206 shards / 47.7 GiB PLE in archived evidence
  (`speedy-sm120-engine-refs/source-lock.json`, `launch-replay.sh`, arm `bundle.json`) are treated as
  agent documentation errors. Never use RadixArk; never cite those labels as fact.
- **Orchestrator (decided 2026-12-03, T005):** option (b) - reuse selected `luni-ai-operator` pieces
  (ticket lifecycle ideas, `blocked-by`, review/judge chain, private repo index, pushguard) with a thin P16
  dispatcher `tools/dispatch.py` calling `opencode run --model <id>`; the old t15 daemon stays parked.
- Delete `nvidia/Qwen3.8-Flash-Next-NVFP4` (124 GB) after T1 runs on FP4-Local.
- Torch version for T2 (2.13 cu130 vs newest cu13x) decided in T030 by what FlashInfer/sgl-kernel nightly need.
