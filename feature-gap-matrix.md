# Feature gap matrix — donor LKG vs official upstream (U00, 2026-11-25)

Scope: U00 deliverable of the binding work order
(`/tmp/opencode/handover/00-ARBEITSAUFTRAG.md` §3). This file **indexes**
existing local evidence; it does not repeat the analysis or start new research.
Source refs: `source-lock.json` in this directory.

## Contents
- [LKG vs pinned official base](#lkg-vs-pinned-official-base)
- [Patch presence (U01 verification)](#patch-presence-u01-verification)
- [Donor-only deltas to port selectively](#donor-only-deltas-to-port-selectively)
- [Holds and duplicate traps](#holds-and-duplicate-traps)

## LKG vs pinned official base

| Axis | LKG donor `f9bf31a` | Official pin `0fde0356` | Decision |
|---|---|---|---|
| Engine base | `aiueo52/sglang-rtxpro6000@8edd1fa` (donor fork) | `sgl-project/sglang@0fde0356` | disconnected history: clean upstream start + semantic ports, no fork merge |
| Toolchain | torch 2.13.0+cu130, FI 0.6.17, sglang-kernel 0.4.6.post1+cu130, cutlass-dsl 4.6.2 | torch 2.14.1, FI[cu13] 0.7.4, cutlass-dsl[cu13] 4.8.0, kernel 0.4.11, tvm-ffi 0.1.11, cuda-python>=13.0 | isolated venv/cache only; never in-place ABI mix |
| Dense NVFP4 | P0.2c prepared, off by default; canonical `..._NATIVE` + handover `..._NATIVE_FP4` alias at `c3a7545` | native SM120 dense present via FI #4253 / b12x | qualify P0.2c first (N01); port semantics, not whole files |
| KV / attention | NVFP4 KV + Cake QSA + SM120 SwiGLU | Cake QSA #6804, QSA prefill #45791 upstream | verify parity, do not duplicate |
| Tokenmap / MTP | donor FIFO 49152+256, MTP NEXTN, adaptive `w16_c4` | Penny #118 width policy, #48295 draft loader | T00–T05 and M04 reuse C1–C10 data |

## Patch presence (U01 verification)

Verified by `ls-remote` (13/14 exact ref tips), shallow fetches of the six
critical pins, `git cat-file`/ancestry plus symbol/content search. Absence was
**not** inferred from `git apply --check` alone. Full logs:
`/tmp/opencode/u01-verify/`.

| Pin | Status | Action |
|---|---|---|
| `9b2aee22` #38121 mixed loader | SYMBOL-PRESENT, exact SHA diverged | semantic check only |
| `46aa131b` #48295 draft loader | PRESENT-IN-HISTORY | no duplicate |
| `642e9c14` #45791 QSA prefill | PRESENT-IN-HISTORY | no duplicate |
| `e5bca6d6` #48262 open SwiGLU | ABSENT as exact kernel symbol | compare local `d5a4bc5a35`, no wholesale replacement |
| `fc8fdc17` #5767 b12x migration | PRESENT-IN-HISTORY + 527 b12x files in both FI pins | use `flashinfer-python[b12x]`, no standalone distribution |
| `71e1745c` #4253 dense, `28ca04eb` #4255 MoE, `3dfe81de` #6510 MoE, `53f175d7` #6804 Cake | PRESENT-IN-HISTORY + symbols | verify route, do not duplicate |
| `dfd469c3` Penny #162 | PRESENT-IN-HISTORY | same mechanism as #45791, no duplicate |
| `16bf1287` Penny #118 | PRESENT-IN-HISTORY | M04 policy reference |
| `042ab030` vLLM #59533 | PRESENT-IN-HISTORY | semantic port only if needed |
| `0f150982`, `5aee953e`, `e7c382c1`, `0f3159a6` | PRESENT-IN-HISTORY | apply only if the relevant path is used |
| `03d4f49f`, `ff68baae`, `077acd49`, `304a6016` | PRESENT-IN-HISTORY and ancestors of local mirror HEAD | no duplicate |
| `775db052` #50156 / `3981de08` #50703 | REVERTED upstream | DO NOT PORT |

## Donor-only deltas to port selectively

Existing reviews in
`/srv/community-repos/speedy-luni-sglang-rtx6000/docs/reviews-2026-11-25/`:

| Evidence file | Donor delta / gap |
|---|---|
| `upstream-cherry-picks.md` | top-10 upstream commits; empty merge-base with donor → cherry-pick/semantic port only |
| `sm120-moe-tuning.md` | local SwiGLU `d5a4bc5a35` byte-identical to newest upstream; no newer kernel to pick (M01) |
| `qfn-lowrow-portability.md` | donor has QFN-0193..0196 equivalents; 0197–0202 guards absent; `G_UP_OFF` is the only real numerical delta |
| `flashinfer-upgrade-audit.md` | FI 0.7.5 wheel has no Cake csrc/AOT overlay kernels → assemble from matching verified source |
| `nvfp4-prefill-paths.md` | dense `in_proj_qkvz` prefill path analysis (N01/N02) |
| `nvfp4-dense-gates.md`, `dense-integration-review.md`, `dense-ab-methodology-review.md` | dense switch correctness and A/B methodology (N01/N02) |
| `w8a16-shapes.md` | W8A16 GEMV shape verification (N04) |
| `native-nvfp4-phase-a-plan.md` | binding architecture and Phase A/B/C (N01) |
| `qsa-prefill-kernels.md`, `moe-exposure-review.md`, `hicache-nvfp4-design.md` | QSA/dense attribution and parked HiCache design |
| performance profiles (`DONOR-NVFP4-PROFILE.md`, `23-DENSE-FIXED-VERDICT...md`) | dense GEMV 36.6/27.2 %, MoE 21.8/37 %, HC 12.7/9.6 %, GDN 4.2/6.7 %, indexer 3.7/2.4 % |

## Holds and duplicate traps

- `/srv/community-repos/sglang-upstream` HEAD `108c00266f8e7bda1079a06a7e7ceac400435890`
  is a **reapply of rejected #50156** (`#50703`) — HOLD as U01 base; use
  pinned `0fde0356` instead.
- FI #9555/#9556 invalid N64/M<128 FP8 route (silent garbage): reject before launch.
- Many 2026-11-21 operator cards exist in `parked/todo` + `error` + stale
  worktrees; canonical copy is shared `dev` @ `9a6d5399`. Mapping:
  `/tmp/opencode/handover/task-mapping-20261125.md`. Card 247 is the live run.
- No `gpu_validated: true` without GPU; no operator gate or parked-task claim.
