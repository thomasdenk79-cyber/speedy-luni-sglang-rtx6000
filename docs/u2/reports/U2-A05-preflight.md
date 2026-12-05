# U2-A05 preflight (MODEL: PLE + HC + GDN) — read-only, 2026-12-05

Identities: BASE `2b71d22d6a0`, REF `0bacb363cf5` (U1 reference merge), U2 start `09ce273be2d` (A00),
current `u2/wip` head `f018975ef34` (A03: CSF kernels, H2D stager, PLE early modules).
A02 sign-off: **ACCEPT** (Opus 5.5) with binding conditions; `unit/models/test_qwen4_exp*.py`
is the A05 test gate; HC and GDN land as separate flag-gated commits (tasks.md A05 row).
Engine repo `/srv/community-repos/speedy-sglang`; all facts below from `git` evidence, no edits, no GPU.

## 1. Row set (families-u2.tsv, unit contains A05)

40 A05-owned rows + 3 shared-unit rows where A05 owns only its `[MODEL]` hunks:
`qwen4_exp.py` (A05+A06+A04), `environ.py` (A03+A04+A05+A06+C06), `modelopt_quant.py` (A03+A05).
Dispositions: **COPY 20, PORT 17, DEFER 3** (`hc_combine_fused_triton.py`, `hc_fused_triton.py`,
`hc_mix2_triton.py` — signed DEFER to post-G2 B/C ports; do not land in A05, but their COPY tests
`test/srt/layers/test_hc_{combine_fused,fused,mix2}.py` are currently A05-unit rows → re-tag with the
DEFER, otherwise they import missing modules and break the A05 pytest gate).

## 2. COPY rows — verified clean (REF only, absent in BASE and u2/wip)

`git cat-file -e` confirms all 10 code files + 9 REF tests exist at REF, are absent at BASE and at
`f018975ef34` → exact source = `git show 0bacb363cf5:<path>` byte-identical, prerequisite column
(`qwen4_exp.py; quantization helpers; attention/Mamba kernels; model config`) is satisfied by
BASE+U2+A03 already in tree. Code: `kernels/ops/elementwise/hc_mix.py` (118 L),
`kernels/ops/qwen4_ple.py` (314 L, see §4 flag), `srt/layers/hc_mix_triton.py` (290 L, **but A05
only if its DEFER siblings stay out — it is referenced by DEFER rows; check import chain before
COPY, else re-tag DEFER**), `srt/layers/quantization/gdn_qkvz_nvfp4.py` (235 L),
`srt/qwen4_exp_dense_fp8.py` (116 L). Tests: ple_table, nvfp4_ple, gdn_qkvz_nvfp4,
dense_fp8, gdn_direct_layout_observability, gdn_mtp_cache_mode, hc_combine_dispatch,
recover_ssm_sm120, causal_conv1d_chain_parallel, gdn_wy_t16_strided, gdn_dsl_object_cache,
gdn_prefill_warm, hc_mix_triton (cuda_ci), bench_hc_combine (bench, not a gate).

## 3. PORT rows — exact source hunks

For every NOT-TOUCHED PORT path, `git diff 2b71d22 f018975e -- <path>` is empty (verified per path),
so the exact source hunk set is simply `git diff 2b71d22d6a0 0bacb363cf5 -- <path>` ==
`git diff f018975ef34 0bacb363cf5 -- <path>`. Hunk counts at u2 head vs REF:

| Path | Hunks | Path | Hunks |
|---|--:|---|--:|
| kernels/jit/.../hc_combine.cuh | 3 | models/qwen3_5.py | 18 |
| kernels/ops/attention/triton_gdn_fused_proj.py | 8 | models/qwen3_5_mtp.py | 5 |
| kernels/ops/elementwise/hc_combine.py | 3 | models/qwen3_next.py | 2 |
| kernels/ops/mamba/causal_conv1d_triton.py | 8 | models/qwen4_exp_mtp.py | 6 |
| kernels/ops/mamba/mamba_state_scatter_triton.py | 2 | models/qwen4_exp_ple_table.py | 4 |
| layers/attention/linear/gdn_backend.py | 14 | layers/hyperconnection.py | 19 |
| layers/attention/linear/kernels/gdn_flashinfer.py | 9 | models/qwen2_moe.py | 25 |

Shared (hunk-split, do not bulk-port):
- `qwen4_exp.py`: 74 hunks u2-head..REF; tsv lists ~113 BASE..REF hunks + symbol groups
  (`_ple_table_is_nvfp4`, `check_nvfp4_ple_complete`, `_gather_ple_nvfp4_embedding_kernel`,
  `_copy_ple_rows_threaded`, `ple_early_requests`, `make_deferred_ple_copier`, HC defer, MTP prefetch
  filter). A05 takes the MODEL symbol groups; A06[scope] and A04[QSA] hunks stay out.
- `environ.py`: A05-model keys still missing at head: `SGLANG_GDN_QKVZ_NVFP4(_CHECK)`,
  `SGLANG_HC_APPLY_MIX_FUSED`, `SGLANG_HC_COMBINE_SPLIT`, `SGLANG_HC_GATE_EARLY`,
  `SGLANG_HC_LAYER_APPLY_FUSED`, `SGLANG_HC_MIX_CUDA`, `SGLANG_OPT_PLE_PINNED_HUGEPAGE`,
  `SGLANG_PLE_COPY_THREADS`. `SGLANG_OPT_GDN_FRONT_OVERLAP` and all `SGLANG_MTP_*` are first-consumer
  A06 — do not add them under A05.
- `modelopt_quant.py`: A03 already landed the CSF subset (`3f3def8be31`); remaining 21 hunks are the
  A05 modelopt_mixed dense-FP8/QAD group (`Qwen4ExpDenseFp8LinearMethod`,
  `_qwen4_exp_dense_fp8_*`, `_get_excluded_linear_method`) — verified absent at head; port only those.

## 4. Conflicts with A00 PLE (`09ce273be2d`) — must reconcile, per card

- **qwen4_exp.py is the real conflict.** A00 rewrote/extended `_ple_table_is_fp8` (region ~138–165),
  `Qwen4ExpNGramEmbedding`, the pinned-host gather region (`_gather_ple_embedding_from_pinned_kernel`
  +89 L, ~1023) and `Qwen4ExpPinnedHostEmbedding` (~1142–1334); REF rewrites the *same* regions
  (tsv hunks `@@ -128,2 +188,2`…`@@ -141 +200`, `@@ -1009..1143`, `@@ -975,0 +1394,83`).
  Head already carries 4 `check_nvfp4_ple_complete|_ple_table_is_nvfp4` symbols — A00's content is a
  U1-subset, so the REF superset wins structurally, but A00 report finding stands: **bulk Method R
  would silently drop U2-only fixes** (e.g. `pool_configurator.py` deliberate divergence,
  `kv_cache_hook` QSA exemption live in other files). Land qwen4_exp.py as a hunk-level rebase of the
  17 A00 hunks onto the REF layout, then run `git diff 09ce273be2d -- <file>` review (A12 method).
- **A03 synergy, not conflict:** `model_loader/{ple_early,ple_early_reader,ple_defer,h2d_stager}.py`
  at head are **byte-identical to REF** (diff = 0 lines). The qwen4_exp.py PORT's `ple_early_requests`
  / `make_deferred_ple_copier` / `_wait_for_host_weight` symbols wire into exactly these — port them
  in the PLE commit and do not re-copy the loader modules.
- `kernels/ops/qwen4_ple.py` COPY is **legacy dead code**: no REF python module imports it
  (`git grep` clean); its functions duplicate BASE's split modules `elementwise/qwen4_gate.py`,
  `embeddings/qwen4_ngram.py`, `mamba/qwen4_short_conv.py` (all exist at BASE). Its only test
  `test_qwen4_ple_fusion.py` is `register_cuda_ci 1-gpu-b200`. The card's "masked wide gather" lives
  in qwen4_exp.py (U1 `54268da20e0` "avoid PLE mask allocations on wide prefill"), not this file.
  Recommend: COPY with the REF test as GPU-pending (G1 list), never as a CPU gate; alternatively
  re-tag COPY→KEEP-BASE-DEFER after judge nod.

## 5. Test plan (CPU)

Already on head (BASE/U2): `test_qwen4_ple_verify.py` (register_cpu_ci, PLE verify padding),
`test_u2_h2d_stager.py` (A03). COPY-able CPU gates: `test_qwen4_exp_ple_table.py` (34 CPU tests,
GPU part auto-skips), `test_qwen4_exp_nvfp4_ple.py` (cpu_ci), `test_qwen4_exp_mtp.py` (7 tests,
cpu_ci), `test_qwen4_exp_dense_fp8.py` (cpu_ci), `test_gdn_mtp_cache_mode.py` (cpu_ci),
`test_hc_combine_dispatch.py` (cpu_ci), `test_gdn_qkvz_nvfp4.py` (pure-Mock/CPU but **no CI
registration** → run manually; NEW-TEST: add `register_cpu_ci` in a follow-up commit).
GPU-pending (G1 only, do not count as A05 gates): all `kernels/.../test_hc_*.py`,
`test_qwen4_ple_fusion.py`, `test_hc_mix_triton.py`, recover_ssm/wy/prefill_warm/dsl-cache tests.
NEW-TEST: A05 model env keys need consumer assertions (per A02 gate on environ.py) — cheapest proof:
extend `test_gdn_qkvz_nvfp4.py` with the flag-off default + one env round-trip per new key group.
Inherited blocker: A03 is REWORK because pytest is unavailable in the pinned image; the A05 pytest
gate has the same prerequisite — resolve once, reuse for both.

## 6. Landing order (card compliance)

1. PLE commit: qwen4_exp.py MODEL hunks + qwen4_exp_ple_table.py (4) + qwen4_ple.py COPY decision +
   dense_fp8/gdn-free; A00 reconcile diff-review inline; CPU tests ple_table+nvfp4_ple+verify.
2. HC commit(s): hc_mix.py, hc_combine.py/.cuh, hyperconnection.py (19), gated by `SGLANG_HC_*` envs;
   CPU gate hc_combine_dispatch.
3. GDN commit(s): gdn_backend, gdn_flashinfer, triton_gdn_fused_proj, causal_conv1d_triton,
   mamba_state_scatter, gdn_qkvz_nvfp4 COPY + qwen3_5*.py/qwen2_moe/qwen3_next/qwen4_exp_mtp hunks;
   `SGLANG_GDN_QKVZ_NVFP4` default off; CPU gate gdn_qkvz_nvfp4 + mtp_cache_mode + direct_layout.
Each commit: `Family: QFN-U2-MODEL` trailer (A04 gate on `u2/next`; `u2/wip` ungated backup),
py_compile + ruff F-checks + `git diff --check` host-side; pytest in the CPU container as far as the
A03 image blocker allows. Row re-tags needed first: the three DEFER-sibling tests (§1) and
`hc_mix_triton.py` COPY decision.
