# U2-A07 preflight (MOE: SM120 dispatch + kernels, route OFF) — read-only, 2026-12-05

Scope: dependency-aware COPY/PORT commit sequence + CPU validation plan for U2-A07, produced as
parallel read-only preflight while A05 runs. **No engine edits, no GPU, no commit.** All facts below
are `git`/container-probe evidence, not inference. Probe trees are disposable
(`/tmp/opencode/u2-a07-probe/{head,s1,s2,s3,s4}`), fully reproducible from the commands in §4–§5.

## Identities
| Name | SHA | Verified |
|---|---|---|
| BASE `upstream/main` | `2b71d22d6a0` | yes |
| REF `u1/merge-20261205` | `0bacb363cf5` | yes |
| U2 start (A00) | `09ce273be2d` | yes |
| `u2/wip` head (this preflight) | `a8745e71230` | A05 running: 2 commits on `0e21d33605c` (A04) |
| Image | `13a05020f335` = `speedy-nightly-base:47c790c8` | present; flashinfer **0.7.5.post1**, torch 2.14.1 (`container/lock-nightly.txt`) |

Card gate: `dag.tsv` → A07 needs **A06 ACCEPT**; A06 must therefore also own the swiglu entry points
in `kernels/ops/gemm/sm120_nvfp4_moe.py` (§3 B3 — A06 row currently lists `hunks=N/A` and must be
fleshed out before A06 starts).

## 1. Row set (families-u2.tsv, unit contains A07)

18 `A` rows + 3 `M` rows owned by A07, plus 2 shared rows with an `A07[MOE]` tag:

- COPY candidates (15): SM120 SwiGLU `.cuh`, `kernels/ops/moe/moe_router_softmax_fast.py`,
  `srt/layers/moe/expert_tier/{__init__,integration,keeper,kernels,predict,reference,source,state,trace}.py`,
  `srt/layers/moe/{prune_singleton,router_gemv}.py`, `srt/model_loader/moe_bulk_loader.py` (§3 B2 → C02).
- Tests (4): `test/registered/kernels/ops/gemm/test_sm120_nvfp4_moe_swiglu.py`,
  `test/registered/unit/layers/moe/test_donor_sm120_swiglu_gate.py`,
  `test/test_expert_tier_interpreter.py`, `test/test_expert_tier_launcher.py` (§3 B4 → C01/A10).
- PORT (3): `srt/layers/moe/topk.py` (34/6, fast-topk hunk group),
  `srt/layers/moe/moe_runner/flashinfer_cutlass.py` (137/1, **needs stripping** §3 B1),
  `srt/layers/moe/fused_moe_triton/layer.py` (46/14, expert_tier + stager hooks).
- Shared: `environ.py` (A07[MOE] adds **zero** keys, §2.3), `fp8.py` (A07[MOE] adds **zero** hunks, §2.4).

Separation proof: for every one of the 21 owned paths, `git diff --numstat 2b71d22d6a0 a8745e71230 -- <path>` is
empty and `HEAD..REF` == `BASE..REF`, so `git checkout 0bacb363cf5 -- <path>` is byte-exact (`git diff --exit-code 0bacb363cf5 -- <path>` after).

## 2. Verified facts

### 2.1 Standalone modules import clean (probe s1)
`python -c importlib.import_module(...)` in the pinned image (ro mount, `--network none`,
`PYTHONPATH=/probe/s1/python`) — **OK** for: `sglang`, `prune_singleton`, `router_gemv`,
`moe_router_softmax_fast`, all 9 `expert_tier/*` modules. Prerequisites that already exist at HEAD:
`sglang.kernels.triton_pdl` (PDL/pdl_trigger/pdl_wait), `sglang.kernels.jit.utils.is_arch_support_pdl`
(package `kernels/jit/utils/` exists at BASE; `arch.py:207`), `sglang.kernels.ops.moe` package (`__init__` at BASE),
`model_loader/h2d_stager.get_active_stager` (A03 landed), `srt/utils/device.py` (`get_device_sm`, `is_sm120`),
`kernels/ops/gemm/router_gemv_hip.py` (BASE). `.cuh` is consumed lazily via `load_jit(...)` inside functions
(`sm120_nvfp4_moe.py:120-123`) → module import never needs the `.cuh`; COPY order vs A06 is safe.

### 2.2 Feature switches are module-local, not envs (probe + grep)
All A07 gates read `os.environ`/`get_bool_env_var` directly and **default off**:
`SGLANG_DONOR_SM120_SWIGLU` (`flashinfer_cutlass.py:48`), `SGLANG_ROUTER_FAST_TOPK` (`topk.py:177`),
`SGLANG_MOE_PRUNE_*` incl. `..._TAU` (`prune_singleton.py:103,119`), `SGLANG_EXPERT_TIER_K/KEEP`
(`expert_tier/integration.py:48-75`). None is declared in `environ.py` at REF → no environ coupling, no restart-order hazard.

### 2.3 `environ.py` A07 obligation = empty
REF adds `SGLANG_MOE_BULK_LOAD*` / `SGLANG_MOE_STAGED_H2D*` (consumer `loader.py:1357-1534` → C02[STARTUP])
and `SGLANG_ROUTER_GEMV` (consumers `qwen2_moe.py:516`, `w8a16_gemv.py` → A05/A06). A07 adds no key.
**Close the `A07[MOE]` tag on the environ row at card start** (decision item D4).

### 2.4 `fp8.py` shared row: A07 contributes zero hunks
Remaining `HEAD..REF` (238/4 after A03's 40) contains no MoE/FusedMoE/expert additions
(grep over the added lines) — pure LOADER-side residue owned by A03/C02. **Close A07 on this row with zero hunk, with this evidence** (decision D4).

## 3. Blockers (all reproduced in the pinned image)

| # | Blocker | Evidence | Consequence |
|---|---|---|---|
| B1 | REF `flashinfer_cutlass.py` has **top-level** `from sglang.srt.layers.moe import oea_prologue, prune_singleton` (l.34) and `from sglang.srt.speculative.vt_policy import vt_tau` (l.42); `oea_prologue.py` is DEFER/LATER, `vt_policy.py` is DEFER A09 — both absent at BASE/HEAD | probe s2: `ImportError: cannot import name 'oea_prologue'` | COPY of this file **breaks `import sglang`** (runner registry). Must land as hunk-PORT with the oea/vt imports+usages excluded; OEA/vt hunks stay with A09/LATER |
| B2 | `moe_bulk_loader.py` imports `_DIRECT_READ_ALIGNMENT`, `_safetensors_header_size`, `_safetensors_tensor_ranges` from `weight_utils.py` — only exist at REF (`weight_utils.py:1955`, row unit=C02[STARTUP]+A03b); also gated consumer is `loader.py` (C02) | probe s1: `ImportError: cannot import name '_DIRECT_READ_ALIGNMENT'` | **Do not land `moe_bulk_loader.py` in A07.** Re-tag its A07 row to C02 (with the bulk environ keys). A07 "dispatch" scope is satisfied without it |
| B3 | Gate test patches/needs `nvfp4_moe_swiglu`, `try_nvfp4_moe_swiglu`, `_swiglu_module`, `_nvfp4_moe_swiglu_chunk` in `kernels/ops/gemm/sm120_nvfp4_moe.py` — symbols exist at REF only; file row is unit=**A06**, `hunks=N/A` | probe s3: gate test 6 tests, 4 FAILED (`AttributeError … _nvfp4_moe_swiglu_chunk/_swiglu_module/nvfp4_moe_swiglu`); probe s4 after overlaying REF `sm120_nvfp4_moe.py`: **6/6 OK** | A07 C4 gate is green **only if A06 landed the swiglu entry-point hunks**. Require A06 card to enumerate these symbols before A06 execution (decision D3) |
| B4 | `test/test_expert_tier_launcher.py` shells out to `ROOT/serve-fast.sh` (absent at HEAD — LAUNCHER unit); interpreter + launcher tests are pytest-style and the pinned image has **no pytest** (`No module named pytest`, same as A03 report §24; A04/A05 precedent = `python -m unittest`) | container probe + `git cat-file` | Launcher test cannot gate A07 → re-tag to C01/A10. Interpreter test: CPU gate impossible in the pinned image → run at A08/prebuild once pytest is baked in (decision D5), CPU gate = `ast.parse` + import smoke meanwhile |

Baseline drift check (pinned image, `python -m unittest discover -s test/registered/unit/layers/moe`):
pure HEAD = **152 run / 25 errors / 2 skipped** (pre-existing: deepep/aiter/GPU-import errors, not A07);
A07-complete s4 = **158 run / 25 errors / 2 skipped** → A07 adds **6 tests, +0 errors**.

## 4. Dependency-aware commit sequence (each: `git add -- <paths>`, `git diff --cached --check`, `compileall`, `ruff --select F821`, push `u2/wip`; subject `U2-A07: …`, trailers `Source: <sha> <path>` + `Family: QFN-U2-MOE`)

Worktree/branch gate (tasks.md §0.1): only `/srv/community-repos/speedy-wt/U2`, branch `u2/wip`, clean tree.

| C | Feature | How | Paths | Depends on |
|---|---|---|---|---|
| C1 | SM120 NVFP4 MoE JIT kernel (unwired) + Triton router/prune modules | COPY | `kernels/jit/csrc/gemm/sm120_nvfp4_moe_swiglu.cuh`; `kernels/ops/moe/moe_router_softmax_fast.py` **without topk consumer → C3**; `srt/layers/moe/prune_singleton.py`; `srt/layers/moe/router_gemv.py` — but keep `moe_router_softmax_fast.py` with its topk consumer per rule 5 → land it in C3 | none (all imports proven, §2.1) |
| C1′ | expert tier package | COPY 9 files `srt/layers/moe/expert_tier/*` + PORT `srt/layers/moe/fused_moe_triton/layer.py` (expert_tier hook + `get_active_stager` use; REF-only hunks, file untouched at HEAD) | one commit (inseparable producer+consumer per rule 5) | C1 (stager at HEAD already) |
| C2 | singleton-route prune for the CUTLASS runner | PORT `srt/layers/moe/moe_runner/flashinfer_cutlass.py` **minus** oea_prologue/vt_policy hunks (B1): keep `_DONOR_SM120_SWIGLU` gate, `_trace_donor_sm120`, prune hooks (`prune_singleton` import stays top-level, `maybe_prune_singleton_routes`); drop l.34 `oea_prologue`, l.42 `vt_tau` + their call sites (l.355, 455, 482-489 → hand to A09/LATER) | same file only | C1 (prune_singleton) |
| C3 | packed-key fast router | COPY `kernels/ops/moe/moe_router_softmax_fast.py` + PORT `srt/layers/moe/topk.py` (the `_router_fast_topk`/`_rfast` hunk group; ROCm `router_gemv_hip` hunk exists at BASE → judge separately) | 2 paths | C1 |
| C4 | eligibility/fallback gate test | COPY `test/registered/unit/layers/moe/test_donor_sm120_swiglu_gate.py`; runs 6/6 only with A06 swiglu entry points | 1 path | A06 (B3), C2 |
| C5 | JIT kernel bitwise test | COPY `test/registered/kernels/ops/gemm/test_sm120_nvfp4_moe_swiglu.py`; CPU: collects + skips (4) → GPU-pending | 1 path | A06, C1 (`.cuh`) |
| — | COPY verification per row | `git checkout 0bacb363cf5 -- <path>` then `git diff --exit-code 0bacb363cf5 -- <path>` | | |

Deferred out of A07 with evidence: `moe_bulk_loader.py` + `SGLANG_MOE_BULK_LOAD*/SGLANG_MOE_STAGED_H2D*` → **C02** (B2);
`test/test_expert_tier_launcher.py` → **C01/A10** (B4); `oea_prologue.py`, all `vt_*` hunks → **A09/LATER** (B1);
`SGLANG_ROUTER_GEMV` → A05/A06 consumer units (§2.3).

## 5. CPU validation (pinned image, no GPU, no network)

```bash
IMG=13a05020f335; WT=/srv/community-repos/speedy-wt/U2
podman run --rm --network none -v $WT:/work:ro -w /work -e PYTHONPATH=/work/python $IMG \
  bash -c 'python -c "import sglang,sys; assert sglang.__file__.startswith(\"/work/python\")" && \
           python -m unittest -v test.registered.unit.layers.moe.test_donor_sm120_swiglu_gate'
```
- Use `python -m unittest` (image has **no pytest** — A03 precedent; A04/A05 used unittest the same way).
  Do **not** set an empty `CUDA_VISIBLE_DEVICES` (breaks `test_utils.py`, U2-A05 report).
- Gate results expected (measured in probes s3/s4): gate test **6/6 OK**;
  `test_sm120_nvfp4_moe_swiglu` **4 run / 4 skipped** → GPU-pending node IDs:
  `test_runtime_kernel_matches_cutlass`, `test_cuda_graph_replay`, `test_unsupported_shape_returns_none_without_jit`, `test_dispatch_chunks_rows_and_preserves_output` (CPU skip ≠ PASS, rule 7).
- Regression net: `python -m unittest discover -s test/registered/unit/layers/moe -p "test_*.py"` → must stay at
  baseline `25 errors` (pre-existing) with `+6` tests run; any new error = REWORK.
- Static per commit: `python3 -m compileall -q`, `ruff check --select F821` (relative F401 policy), `git diff --check`.

## 6. GPU-pending (feed the G-bundle manifest per AGENTS "Test releases and evidence")
Numerics for the SM120 SwiGLU route (shapes `(512,10,2560,640)`, `(128,8,2048,768)`; tokens 1..512) stay
**DEFER until the D-card numeric proof**; bundle record must carry hypothesis, source hunk/commit,
shape/dtype/profile, baseline metrics, failure mode, next proof, reviewer — and the A07 bundle participates in
the PASS/PASS double review (orchestrator + `local/qwen3.8`) before any boot switch. Route stays default-off; A07
contributes zero runtime behaviour change at boot.

## 7. Decision items for the orchestrator (D-cards/Opus only if unresolved)
- **D1 (scope conflict):** families rows carry `NEEDS-OPUS … DEFER` while the A07 card commands
  default-off dispatch+kernel+tests. Recommended resolution consistent with both: land C1–C5 in
  default-off form (zero boot risk, proven §3/§5); keep *enablement/numerics* DEFER under the D card;
  family `QFN-U2-MOE` stays `HOLD-REWORK` (u2/next gate unaffected — `u2/wip` is ungated per A13).
- **D2 (B1 method):** hunk-PORT `flashinfer_cutlass.py` with oea/vt stripped (recommended; keeps A09/LATER
  ownership) vs. stub modules (rejected: stubs would shadow later real files).
- **D3 (A06 prerequisite):** A06 row `sm120_nvfp4_moe.py` has `hunks=N/A`; before A06 starts, enumerate the
  swiglu entry-point symbols (`nvfp4_moe_swiglu`, `try_nvfp4_moe_swiglu`, `_swiglu_module`, `_nvfp4_moe_swiglu_chunk`,
  loader `sm120_nvfp4_moe_swiglu` builder) into that row, else A07-C4 cannot go green.
- **D4 (row closures):** close A07 tags on `environ.py` (§2.3, zero keys) and `fp8.py` (§2.4, zero hunks).
- **D5 (pytest gap):** decide whether the container card bakes `pytest` into the image (then
  `test_expert_tier_interpreter.py` gets a real CPU gate) or the two pytest-style tests stay collection-only.

## 8. Verdict
A07 is **executable as 5 small commits** on top of an A06 that includes D3, with **zero shared-file risk**
(both shared rows reduce to nothing), zero boot-risk (every route default-off, C4/C5 are test/deferral
landings), and a fully measured CPU gate (unittest, baseline-diff method above). Hard prerequisites before
start: A05 ACCEPT → A06 ACCEPT (with D3 fix). Re-tag `moe_bulk_loader.py`→C02 and
`test_expert_tier_launcher.py`→C01/A10 in `families-u2.tsv` via the orchestrator.
