# U2 task cards — executor-proof plan (v2, after Astra review)

> **Superseded 2026-12-12.** Frozen history of the U2 cards. Active cards: [`docs/tasks-2026-12-12.md`](../tasks-2026-12-12.md); plan: [`docs/plan-2026-12-12.md`](../plan-2026-12-12.md). Do not execute cards from this file.

Architect: Opus. Orchestrator: main OpenCode session on **`mai-code-2#medium`** by default (use `#high` only after a failed card/boot or for a specific integration ambiguity; it owns decisions, status, GPU and integration) (see `runbook-orchestrator.md` §0 cycle). Executors: **`local/qwen3.8`** while an engine is up; otherwise `mai-code-2-flash` for mechanical work and `mai-code-2` for semantic work. Rationale: `plan.md`. Review basis: `reviews-2026-12-05/astra-u2-review.md` (GO-WITH-CHANGES, all required changes folded in here; this file wins over older text in `master-plan-review.md` and `u2-merge.md`).

## Contents
- [0. Rules every executor must follow](#0-rules-every-executor-must-follow)
- [0a. Model per card](#0a-model-per-card-cost-binding)
- [1. Key refs](#1-key-refs)
- [2. Method R2: reference-guided port](#2-method-r2-reference-guided-port)
- [3. Task cards](#3-task-cards)
- [4. GPU cards (orchestrator)](#4-gpu-cards-orchestrator)
- [5. Report template](#5-report-template)

## 0. Rules every executor must follow
1. A-card work used `u2/wip`. For parity cards use the assigned clean worktree under `/srv/community-repos/speedy-wt/` at the newest pinned RC; verify branch, full SHA and status. Never edit an engine being measured.
2. Push each scoped commit to the assigned candidate branch as backup. CPU/card ACCEPT does not move `u2/next`. Only the measured G2 integration series with passing family hook may fast-forward it; G4 tags the owner-approved LKG.
3. **Never:** `--force`, `rebase`, `reset --hard`, `clean`, `checkout .`, `add -A`, `add .`, edits in another worktree or repo (except your report file), touching tags `freeze-20261205/*`.
4. **Never** start/stop containers, use the GPU, or touch port 30000. Only exception: the CPU test container of rule 7.
5. **One patch/feature = one commit.** Subject `U2-<card>: <feature>`; body: `Source: <sha> <path>` lines and a trailer `Family: QFN-U2-<FAMILY>` (ids from card A13). Inseparable producer+consumer go into one commit; never commit something that cannot import if a later card is needed to fix it.
6. Stage only paths named in your card/map row: `git add -- <paths>`. Before each commit: `git diff --cached --check` empty; `git diff --cached --name-only` = exactly the intended paths.
7. **CPU tests** (no GPU, no network, read-only mount):
   ```bash
   IMG=13a05020f335   # localhost/speedy-nightly-base:47c790c8 (image ID is binding; if missing: stop and report)
   podman run --rm --network none -v /srv/community-repos/speedy-wt/U2:/opt/sglang:ro -w /opt/sglang \
     -e PYTHONPATH=/opt/sglang/python $IMG bash -c \
     'python -c "import sglang,sys; assert sglang.__file__.startswith(\"/opt/sglang/python\"), sglang.__file__" && \
      python -m pytest -q -p no:cacheprovider <node ids>'
   ```
   First run with `--collect-only` and list the node IDs. **Not PASS:** collection/import errors, missing test files, or all tests skipped. Tests that need CUDA: list their node IDs under "GPU-pending".
8. Static gate per commit: `python3 -m compileall -q <changed .py files>`; lint relative to base: `ruff check --select F821 <changed .py>` (F401 only if not already present at the base).
9. Unclear? **Do not guess.** Write it under "Open questions", finish only what is unambiguous, stop.
10. Report: `/srv/community-repos/speedy-luni-sglang-rtx6000/docs/u2/reports/U2-<card>.md` (template §5). Do not commit it (orchestrator does). No plans/results in `/tmp`.
11. Memory: never remove/disable a path because it allocates a lot; list it as "memory hotspot" with shape/size.

## 0a. Model per card (cost-binding)
**Local engine first after qualification (owner rule, free):** whenever an engine answers on :30000 (`curl -sf localhost:30000/v1/models`), the candidate's full measurement batch for this boot is committed, and no benchmark is running, cards marked mai-code-2-flash or mai-code-2 go first to **`local/qwen3.8`** (OpenCode provider "Local Qwen", `http://127.0.0.1:30000/v1`). This also serves as a free soak test of the candidate. Fall back to the cloud model when the engine is down, a bench/G-card measurement is running (agent load would distort it), or the local run failed the card's gates once.
**Current handoff (supersedes the single-model fallback above):** after every test/bench batch, commit the evidence and immediately give the next ready card to `local/qwen3.8` (one writer); `hp/qwen4-35b` tests/reviews its immutable SHA after `tools/hp-basalt-gate.py` PASS. Record both assignments/results or the concrete blocker; keep independent CPU work moving. Before the next switch obtain MAI + independent local PASS/PASS on the manifest, then drain **all** agent traffic for the full measurement window. HP review does not replace local pre-switch review.
Cheapest capable model. Escalate one step only after a documented failure or a **specific** scope/ABI/numerics question (not because of file counts): `mai-code-2-flash` → `mai-code-2` → `claude-opus-5.5`. Astra/Fable: not for routine gates (one more Astra review only before G4 if the owner wants).
| Card | Executor | Reviewer | Why |
|---|---|---|---|
| A01 enumerate delta | mai-code-2-flash | orchestrator | mechanical |
| A02 semantic map draft | mai-code-2 | **Opus signs** (one call) | shared-file decisions |
| A03–A07, A09 vertical ports | mai-code-2 | mai-code-2-flash (mechanical checks) | shared files need hunk-level porting |
| A08 FlashInfer nightly contract | mai-code-2 | **Opus** designs the card first | ABI/version |
| A10 exact profile + fraction | mai-code-2 | mai-code-2-flash | argv/env tests |
| A11 boot timing + logs | mai-code-2 | mai-code-2-flash | multi-process lifecycle |
| A12 protected fixes | mai-code-2 | — | semantic re-port |
| A13 family register + hook | mai-code-2 | mai-code-2-flash | gate tooling |
| B01–B06 | mai-code-2 | mai-code-2-flash | verify-then-port |
| C01, C02, C03, C04, C06 | mai-code-2 | mai-code-2-flash | launcher/loader/cache semantics |
| C05 presence audit | mai-code-2-flash | — | grep + report |
| G1–G4 | orchestrator (mai-code-2-flash) | Opus only on runbook §4 triggers; Astra before G4/RC | GPU serialization |
| D new kernels | Opus writes card + exactness test, mai-code-2 implements | Opus judge | numerics |

## 1. Key refs
| Name | SHA | Meaning |
|---|---|---|
| BASE `upstream/main` | `2b71d22d6a0` | U2 base (2026-12-05) |
| REF `u1/merge-20261205` | `0bacb363cf5` | **read-only integration reference**: shows how U1 code fits upstream. Not booted, not qualified, never merged into U2 |
| U2 start | `09ce273be2d` | 4 hand-port commits (A00): NVFP4 KV, Cake, FP4-Local loader, NVFP4 PLE |
| T1 control | A05 `071fe46a3c5` | lab known-good engine; G2 control arm (not `8230dfbfb6f`) |
| `freeze-20261205/t1-next` | `8230dfbfb6f` | 4 Penny QSA/min_p commits (B01 source) |
| `freeze-20261205/t1-f-hyperboost-v3-exact` | `643e21d998f` | GDN AOT `6c0ed8d1bdc`, clone gate `643e21d998f` |
| `freeze-20261205/feat-v3-upstream-fixes` | `3982efcf070` | #55385 `23274b37674` |
| donor v3 | `6398fe0a08c`, squash `1e281be60db` | HyperBurst 04.12 |
| Penny 3.2 | `pennyroyal/pennyroyal-main-sm120-final` (`4742b8e40e2`) | |
| Image | `13a05020f335` = `speedy-nightly-base:47c790c8` | torch 2.14.1, FlashInfer **0.7.5.post1**, sglang-kernel 0.4.11, Triton 3.8.0 (`container/lock-nightly.txt`) |

## 2. Method R2: reference-guided port
Inventory: `git diff --no-renames --name-status -z 2b71d22d6a0 0bacb363cf5` (444 paths: 296 A, 143 M, 5 D). Every path gets exactly one **disposition**:
| Disposition | Meaning | How to apply | Verify |
|---|---|---|---|
| `COPY` | single-purpose file, deps verified | `git checkout 0bacb363cf5 -- <path>` | `git diff --exit-code 0bacb363cf5 -- <path>` |
| `PORT` | shared file (several features or upstream changes) | apply only the listed hunks/symbols; source = `git diff 2b71d22d6a0 0bacb363cf5 -- <path>`, context = `git show 0bacb363cf5:<path>` | hunk present + its test runs |
| `ALREADY` | U2 already has an equivalent (e.g. A00 hand-ports) | nothing | name the U2 commit |
| `KEEP-BASE` | unrelated to us (CI, other models) | nothing | — |
| `DEFER` | unqualified or later feature (e.g. SM120 SwiGLU route, lossy, HiCache) | nothing now; D card later | — |
| `DROP` | donor results, CI, diagnostic dumps, `*_patched_backup`, generated patch diffs | nothing | — |
Binding: keep upstream `.github/` and the **5 deletions** (MUSA RMSNorm + 4 diffusion rasterizer/mesh files) = `KEEP-BASE`. Keep `MODIFICATIONS.md`, `THIRD_PARTY_NOTICES.md`, `third_party_licenses/` with retained code. `git diff --check` is a formatting gate (fix whitespace in your hunks), **never** a reason to exclude a file (`nvfp4_dense.py`, `moe/expert_tier/kernels.py` are functional). Launcher chain is one unit: `serve-fast.sh` → `serve-local.sh` → `server.py` → `tr_compat.py`, `adaptive/w16_c8.json`, `tokenmaps/public_{32768,49152}.pt`, `_front_timing.py`.
The final tree need **not** equal REF.

**Protected U2 fixes** (in U2, missing in REF; never overwrite with REF): `arg_groups/kv_cache_hook.py` QSA exemption for `--kv-cache-dtype nvfp4` (likely cause of U1's no-log boot failure) and `model_executor/pool_configurator.py` QSA-specific NVFP4 pool sizing (REF over-counts → OOM). Any card touching these files ports REF hunks **into** the U2 version (A12 verifies).

## 3. Task cards
Order binding. A card starts when all "Needs" are ACCEPT in `status.md`.

### U2-A01 Enumerate delta (mai-code-2-flash, read-only)
- Do: parse the `-z` inventory (§2). For each path write a row: `status, path, U1 commits touching it` (`git log --format='%h %s' 2b71d22d6a0..0bacb363cf5 -- <path> | grep -v '^.\{11\} Merge' | head -5`), `lines +/-` (`git diff --numstat`), `in U2 start already?` (`git diff --quiet 09ce273be2d 0bacb363cf5 -- <path>` → SAME/DIFF; and whether `09ce273be2d` touched it vs BASE).
- Output: `docs/u2/delta-u2.tsv` (notes repo) + report with counts.
- Done: set of paths in TSV == set from `-z` inventory (check with `sort | comm -3` → empty), 444 rows, no duplicates.

### U2-A02 Semantic map (mai-code-2 draft → Opus signs)
- Needs: A01
- Do: add columns to `delta-u2.tsv` → `docs/u2/families-u2.tsv`: `disposition, family, feature, unit(card), hunks/symbols (PORT only), prerequisite paths, test node IDs, reason`. Families (A13 ids): `LOADER` (CSF, ModelOpt mixed, PLE loader), `QSA-KV` (NVFP4 KV, Cake, scratch, budget, #55385), `MODEL` (qwen4_exp PLE/HC/GDN paths), `RUNTIME` (args/env/runner/scheduler hunks, model scopes), `MOE` (SM120 MoE dispatch/kernels — DEFER route enablement), `FI-OVERLAY`, `SPEC` (adaptive NEXTN, draft), `LAUNCHER`, `STARTUP`, `LOSSY` (DEFER), `HICACHE` (DEFER).
- Runtime/args/env hunks belong to the unit of their **first consumer**. `loader.py`, `qwen4_exp.py`, `environ.py`, `model_runner.py`, `eagle_worker_v2.py` are always `PORT`, split by hunk.
- Done: every row has a disposition; every COPY/PORT row has a unit and a test (or "no test possible" + reason); Opus sign-off line at top of the report.

### U2-A13 Family register + engine hook for u2 (mai-code-2)
- Needs: A02. Notes repo changes go to the report as a patch; orchestrator lands them.
- Do: add `QFN-U2-<FAMILY>` rows to `patches/families.yaml` (state `HOLD-REWORK` until measured, hypothesis + next_proof filled); extend `scripts/engine-pre-push` to cover `refs/heads/u2/next` (accept commits with a known `Family: QFN-U2-*` trailer, reject diagnostic commits and `diff --check` errors); install it into `/srv/community-repos/speedy-sglang/.git/hooks/pre-push`. Tests in `tests/test_family_gate.py`: unknown family, diagnostic commit, non-fast-forward are rejected.
- Note: `u2/wip` is a backup ref and is **not** gated; `u2/next` is.

### U2-A03..A09 Vertical units (mai-code-2, one card each, strictly sequential)
Each unit applies its rows from `families-u2.tsv` (COPY/PORT), one commit per feature, must import and pass its tests at the end of the card.
| Card | Unit | Must include | Key tests |
|---|---|---|---|
| A03 | LOADER | CSF/mixed loader + config/env declarations + packing; reconcile with U2 `3f3def8be31` | `test/registered/unit/layers/quantization/test_modelopt_nvfp4_csf.py`, `unit/model_loader/*` |
| A04 | QSA-KV | QSA recipe, budget/sidecars, eager + captured metadata, Cake route, **B02 (#55385)**; reconcile with `be9012ade57`, `7f16c2d2cdb` | `unit/layers/attention/test_qsa_nvfp4_kv.py`, `test_qsa_cake_nvfp4_decode.py`, new `unit/mem_cache/test_kv_pool_v_head_dim.py` (fails on any packed-pool value read) |
| A05 | MODEL | PLE model + `python/sglang/kernels/ops/qwen4_ple.py` + masked wide gather; HC and GDN as separate flag-gated commits; reconcile with `09ce273be2d` | `unit/models/test_qwen4_exp*.py`, PLE gather test |
| A06 | RUNTIME | remaining runtime/args hunks; target `model_context()` vs `draft_model_scope()` at MTP prefetch, adaptive-state activation, GDN graph capture (see `reviews-2026-12-05/u2-merge.md`) | scope unit tests |
| A07 | MOE | SM120 MoE dispatch + kernel + eligibility/fallback tests; route **disabled by default** until its own numeric proof (D card) | `unit/layers/moe/*` |
| A08 | FI-OVERLAY | see card below | |
| A09 | SPEC | adaptive NEXTN + scheduler/graph deps | `unit/spec/test_adaptive_{runtime_state,spec_params}.py`, `unit/speculative/*` |

### U2-A03b Behaviour hunks that still affect loading/forward (mai-code-2)
- Needs: C02/A06 hunk plan and A03 at `f018975e`; this card is conditional, not a new feature family.
- Do: port only hunks from `loader.py`, `weight_utils.py`, `model_loader/utils.py`, `quantization/unquant.py`, or `quantization/utils.py` that change checkpoint load/forward behaviour. Generic nested-index/shard filtering, weight-name iterator filtering and A00 CSF reconciliation are included. Bulk/shard/PLE prefetch timing belongs to C02; registry fast-front and BF16 logging belong to A06/C05.
- Done: list every REF hunk as A03b/C02/C05/A06; no unowned hunk remains. If no behaviour hunk is left after inspection, write `no A03b source delta` and close the card without an engine commit. One feature per commit, `Family: QFN-U2-LOADER`, push `u2/wip`.

### U2-A08 FlashInfer nightly contract (Opus designs, mai-code-2 executes)
- Fact: image has FlashInfer **0.7.5.post1**; REF `tools/assemble_flashinfer.py` + `flashinfer-overlays/MANIFEST.json` require **0.6.17** (wheel RECORD hashes). U1 ran on this image — first find out how (assembler skipped? stock used?) and record it.
- Do: per overlay file (vt, vtoea) decide: stock 0.7.5 already equivalent / port delta against 0.7.5 / required. Generate a new manifest for 0.7.5.post1; do not loosen version checks; do not borrow ignored trees from other worktrees. Prepare artifacts (`container/prebuild.sh "$ENGINE" 13a05020f335`) keyed by image ID + overlay hash + SM.
- Done: CPU container imports both variants (paths + digests in report); list of GPU-pending binding checks for G1.

### U2-A12 Protected fixes check (mai-code-2)
- Needs: A04, A06. Verify both protected fixes are present after the A cards (`git diff 09ce273be2d -- <file>` shows only intended REF hunks added). Tests: QSA config + `--kv-cache-dtype nvfp4` parses; QSA NVFP4 pool sizing uses the QSA method.

### U2-A10 Exact profile + single fraction (mai-code-2)
- Needs: A09, LAUNCHER unit applied.
- Exact profile = canonical env, set explicitly: `SGLANG_MOE_PRUNE_SINGLETON_TAU=0 SGLANG_MOE_PRUNE_IN_PROLOGUE=0 SGLANG_GDN_QKVZ_NVFP4=0 SGLANG_HC_MIX2_FP8=0 FLASH_NEXT_EDITION=normal OEA=0`; no FR-Spec, no target-head requant. Audit and list `SGLANG_MTP_LMHEAD_NVFP4`, draft shortlist/token maps (draft-side approximations are allowed only if target verification stays exact — state the proof).
- Fraction: one source. `serve-local.sh` emits `--mem-fraction-static` from `MEM_FRACTION`; display reserve (`DISPLAY_RESERVE_GB` 4.2 / 95.6 GB) is subtracted **once**. Test value: resolved effective fraction ≈ 0.80. Refuse extra CLI overrides in WA.
  Historical A10 profile; `ee12c550cf` supersedes the reserve default. Use `U2-30-stock` below for headless controls.
- Done: `TARGET_MODEL=/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local CONC=8 bash serve-fast.sh wa --print` JSON (in CPU container) shows exactly one fraction flag, exact env values, graph sizes, KV/draft dtypes; test asserts it.

### U2-A11 Boot logging (mai-code-2)
- Needs: A10
- Do: `container/run-u2.sh` (notes repo, see C01) creates the run dir **before** launch and keeps stdout/stderr, `podman inspect` exit/OOM state even if `/health` never answers. Phase marks: use REF `_front_timing.py` (`[sglang-front] pid=… seconds=… phase=…`); normalize to one wall-clock origin (launch time) in `boot.tsv`: launch, target-load, draft-load, KV alloc, graph capture, HTTP ready, **first successful inference**.
- Done: extractor tested on a success log and a pre-ready failure log (fixtures).

### U2-B cards (mai-code-2) — verify first, then port
For each source: `git show --stat <sha>`, `git diff <sha>^ <sha> -- <path>`; check whether U2 already has the postcondition. Report one of: `present + test`, `missing + scoped port`, `conflict + semantic decision (Opus)`. No empty cherry-picks, no whole-file conflict resolution.
| Card | Source | Acceptance |
|---|---|---|
| B01 | `356404c066b`, `3a07b99ff3b`, `2e7434e33d9`, `8230dfbfb6f` | keep order/intents; no second #53163; test captured scratch lifetime, grouped scorer flag off/on with adaptive widths, NEXTN `min_p` (`test_spec_verify_min_p.py`) |
| B02 | (merged into A04) | — |
| B03 | `d63dd6dd154` (FI #10149) | resolve on the **0.7.5** source; if stock has it: no patch. Test unaligned linear-scale stride, finite vs oracle |
| B04 | `237ed6bc109`, `d1fb9784809` | keep upstream scopes + ring stride; tests: 3↔15 activation success/failure, rollback, partial rejection, slot reuse |
| B05 | `16d021db95d 3238f400399 4067427eec8 0f562b16668` | REF already builds the table; port only missing mapping/delegation + tests in `unit/models/test_qwen4_exp_mtp.py` |
| B06 | `0248b5a15ec` | expected `present` (REF wires `DonorLRUVocab`); verify call site + tests |

### U2-C cards — startup
| Card | Model | What | Acceptance |
|---|---|---|---|
| C01 | mai-code-2 | `container/run-u2.sh` (notes repo): engine `speedy-wt/U2`, container `speedy-prod`, **port 30000**, image ID `13a05020f335`, cache namespace `/srv/llm-cache/speedy/u2/<sha>` with persistent JIT/FI/Triton/CuTe/inductor dirs, explicit env array (exact profile from A10), **no** `SGLANG_DONOR_SM120_SWIGLU=1`; reuse WA's 1..CONC decode graph list | `--print` diff vs A05 launcher documented |
| C02 | mai-code-2 | reconcile 3 shard selectors (index filter, `SGLANG_MTP_INDEX_PLAN`, Penny `47377f1` headers) → one; draft only; stale index/unreadable header → full scan or explicit error, never silent omission | `unit/model_loader/test_mtp_shard_selection.py`: misleading index, shared shards, target unchanged, key-set equality |
| C03 | mai-code-2 | `6c0ed8d1bdc` GDN WY AOT cache adapted to FI 0.7.5 (after A08) | `test/test_gdn_wy_dsl_object_cache.py`, cold miss/warm hit/invalid key |
| C04 | mai-code-2 | `643e21d998f` clone gate (runtime) | `unit/layers/moe/test_skip_shared_clone_gate.py`; show the model hits the branch |
| C05 | flash | GC knobs already in REF/serve-fast: presence audit only | report |
| C06 | mai-code-2 | CSF fast decode, embed-table cache, autotune replay: verify consumers, then enable | bytewise CSF check, cache key/corrupt fallback, replay hit vs miss |

### U2-D cards (Opus writes them after G3)
Penny rest (#189/#190/#197, mamba guards, EOS flag), Lesilva 0005/0006 exact parts, HotRS, dynamic draft vocab, wide-verify, small-M MXFP8, low-M MoE from squash, SM120 SwiGLU route qualification, qfuse, Penny SM12x runner, `QFN-R01-MEMACCT` capacity, lossy editions, HiCache.

### U2-P parity closure (historical critical path — 2026-12-09 audit)

Owner of measurement and switches: orchestrator. One candidate writer; tester independently reviews the same immutable SHA. The following is execution order, not permission to switch during an active suite.

1. **Completed CPU/tool closure (2026-12-09):** `u2/p25-audit-fixes` (`d5d115f1a86`, pushed) closes `P25a` (QSA `_triton_decode_attn` precedence over `_try_fused_kv_attention` + fail-closed `cake`), `P22b` (`_split_cutlass_moe_input_sf` for unscaled/FP8-block/linear/128×4 swizzled scales), and `P25b` (upstream `#54948` PLE abort `drop_prefetch()`). Notes `wip/u2-audit-20261209` closes `P15` (atomic Cake staging/manifest/probe in `run-u2.sh`), `P16` (hardened TF gate + narrow template norm & `REPLACE` rules in `u2_kernel_parity.py` + canonical v2 `acc-run.sh`/`acc_eval.py`/`acc_compare.py`). `P20` (H2, off-profile with `MIX2=0`) and `P24` (startup stager) are deferred to `U2-35` and `U2-34`.
2. **Historical decision:** streamlined G2 throughput/P18 at `38f758db5c39`; `fde4f4ffd0a` stock 241.3/595.2 was a later C1/C8 screen. Both used 4.2 GB reserve. See the [independent audit](reports/U2-astra-review-2026-12-10.md) for the cross-product TF discrepancy and limits.
3. **U2-31 HOLD-REWORK.** Opus's 0.73×/0.72× refers to aggregate C1/C8 (decode medians 0.62×/0.96×). Keep `SGLANG_SM120_LOWM_MOE=0`. The earlier order (profile → custom microbench → safety) is superseded below.

### U2-3 execution order (2026-12-10)

**Next GPU release: correctness + same-config stock control.** Use the newest reviewed descendant of `c08b7c1af70` (G2 ancestor `38f758db5c39`). A stock observation on the current boot is useful pre-fix evidence; a change to the head/config requires its own stock control. Do not wait for experimental MoE to fix or profile stock.

| Card | Needs / executor | Done when |
|---|---|---|
| U2-PROV (P0) | CPU; notes/tooling owner | Allowlist safe fields **before** collecting argv/env/inspect/logs; sentinel absent from all serialized artifacts. Hash final sanitized files. Pin loaded `.so` path + SHA-256 to source/build flags/toolchain/image; reject mismatch or silent JIT substitution, record absent on stock. Timestamp request counters/IDs before/during/after each timed level; reconcile *all* expected requests (including prefill), queues, resets, restarts and foreign traffic. Missing proof ⇒ diagnostic only. **Launcher readiness (2026-12-10):** `run-u2.sh` reported `boot=ok` on a cold per-SHA cache while the first real decode still JIT-compiled for ~10 min (scheduler stalled 15:06:40→15:16:55, detokenizer health failures). Readiness must require a completed warm decode+verify batch at C1 and C8 (graph replay, MoE/QSA/GDN kernels) before `boot=ok`; record the warmup duration in `boot.tsv`. |
| U2-COR (P0) | CPU; one candidate writer + HP review | One scoped commit per fix. B01: exercise mixed `min_p` on dense/sparse NEXTN accept **and** bonus draw/filtering; retain working consumers. Fix partial-page ceiling in both QSA writers and eager fallback; test partial last page and replay after scratch growth. B04: producing batch/width, desired vs active, commit after successful 3↔15 activation; failure/late verify/slot reuse. B03: compare actual VT and VTOEA 0.7.5.post1 `writeSF` to #10149; test unpadded **input** stride vs padded destination, linear + swizzled. Preserve P22b OOM splits. |
| U2-COR (continued) | C02, launcher, notices | Before accuracy, prove draft shard selection equals full-scan key set on shared/stale/unreadable indexes; target unchanged. Restore argv redaction + adapted `test_argv_redaction.py`; test both CLI forms and print/log paths. Restore four mapped donor notices and check attribution for the imported hunks. Manifest records per-fix CPU PASS and exact GPU cases; T2 for changed kernels before integrated qualification. |
| U2-30-stock (P0) | COR CPU gates + PROV; orchestrator | On **corrected SHA**: LOWM=0, reserve=0, WA=0.85; verify effective fraction, pools, image/overlay/checkpoint, graphs, caps and exact flags at runtime. Warm C1/2/4/8; time C1/2/4/6/8, 48/48 each, warm repeat for noise. Separate aggregate, decode median, TTFT, output tokens, steps/s and accepted tokens/step. Smoke COR cases, 12-ID/447-position stock repeats, target decode/verify golden, two pinned 250-item suites. Keep this control with every later A/B; no speed credit for a config/fix change. |
| U2-30 (P1) | Stock warm; orchestrator, same boot outside timed arms | Capture shape-tagged C1/C8 traces, matched 60 spec steps and separate prefill. Split critical-path ms/step by draft/verify, MoE, QSA, GDN, dense/host gaps; report M/width/route frequencies, overlap and uncertainty. Rank removable **wall** ms/output token incl. accepted tokens/step. FI upgrade/upstream picks get a separate image/control. |
| U2-31a (P0 for custom launch) | CPU first | Replace spin grid sync with a guaranteed-progress launch or split kernels; occupancy alone under competing streams is insufficient. Disable persistent PDL; reject cold capture/unknown occupancy, unvalidated M/SM and unsupported routing/policy at the caller. Isolate scratch/barriers per overlapping invocation or enforce serialization. Test decline paths, launch errors and ≥1,000 bounded eager/graph launches with concurrent work before timing. |
| U2-31b (P0 for exact) | 31a before persistent GPU work | Compare same inputs/routes/weights and both FC scales to **deployed stock**. W4A16 and dyn-gs are non-exact; static v3 also needs FP4-equivalent low-occupancy expert handling. Test hot/sparse experts, VT tails, invalid rows, stride, eager/replay, threshold edges 8/9/15/16/64/65. Record per-shape differences incl. top-1/absolute tails against a frozen stock oracle; determinism/cosine alone cannot pass. |
| U2-31c (P1) | 30 + safe route + 31b; orchestrator owns GPU | Time whole stock CUTLASS path vs eligible custom (quantize, route and finalize included) at M=1/2/4/8/16/32/52/64 plus trace shapes; realistic routing, tau=0, graphed, warm vs L2-evicted weight sets, repeated µs and CV. Sweep PDL only on safe paths. Admit custom e2e only with stock parity and ≤0.90× stock time throughout the enabled band; validate stock fallback, then paired on/off on the **same immutable head**. |
| U2-31d / 31e; U2-33 | Profile-ranked independent candidates | 31d: draft-fast/WHILE + W=32 hybrid PLD, separately toggled; prove proposal/target verification incl. stochastic rejection. 31e: v5 dense/shared expert/GDN decode; preserve checkpoint dtype, stage oracles and fallback. U2-33: isolate H4 draft with identical target revision/weights, verify accepted tokens/step **and** ms/step and exact target distribution. No dependency on a custom-MoE win. |
| U2-36 (P1 capacity) | Start byte ledger with 30-stock; `QFN-U2-MEMACCT` | At fixed fraction price NVFP4 KV, Mamba main/tracking/intermediate, workspace, draft and graphs through load/capture/8K prefill; reconcile predicted vs allocated bytes. Separate KV tokens, reusable Mamba slots and running/graph caps. Isolated serial vs stepped concurrent long-prefix continuations: headroom, hit/eviction/recompute, queue, TTFT, completions/s, OOM/retractions and exactness. Use matched arms for any accounting/pool change; flags alone do not pass. Test C12 only with matched admission/graph support. |

Rank U2-32/35 by U2-30; U2-35 owns both deferred HC Triton kernels and P20. U2-34 retains P10/P24/startup savings separately; C02 correctness has moved forward. Before G3, reconcile remaining COPY rows (equivalent test or explicit deferral + owner; changed COPY → PORT) and register enabled experimental families separately from G2's disabled-route ACCEPT. For promotion, preserve the backup refs; prepare a FF series with valid `Source:`/`Family:` per commit and qualify its actual head. U2-4 lossy stays separately labelled; U2-5 tiered KV **and** Mamba reuse still gates host/storage parallelism claims.

### Owner review 2026-12-11 (`review.md`, binding; supersedes capacity-first ordering)

Goal: stable ≥1M usable KV, **C4 ≥710.2 agg**, C1 ≥369.9 (300 floor). Current qualified point: 1.16M, C1 242.5 / C4 499.5 (`c883073484e8`). C4 needs +42.2 %.

| Order | Card | Rule |
|---|---|---|
| 0 | HOLD | No cap-ladder steps beyond the running U2-37d proof boot; no new experimental kernels; no repeated identical OOM signatures. U2-36b ladder 1.20→1.30M **cancelled** until C4 path is proven. ≥1.4M capacity recovery is a separate later profile. |
| 1 | U2-37g profiler (P0) | One GPU window on the ≥1M head: torch-profiler/nsys attribution at C1 and C4 (MoE, dense FP8, QSA, GDN, graphs, lm head, draft, CPU scheduling, transfers), actual runtime dispatch per op, verify-row histogram, accepted tokens per verify. Output: ranked gap table → decides 2–5. |
| 2 | U2-31q low-M / MoE dispatch (P1) | Only via verified donor/upstream path; custom path measured 0.73× and blocked by 31a/31b — blockers stay. Compare immutable stock vs donor at C1/C4 with the stock oracle. |
| 3 | Arm C (37a) | Only if the row histogram hits 17–128. |
| 4 | Arm D (37b) | Port `0e0db602754f` + companion test; independent A/B, not assumed additive. |
| 5 | Arm E (37c) | Penny 3.2.1 lossless scale packing; verify bytes and exact scale restore; no speed sacrifice for memory. |
| 6 | U2-37h | Adaptive MTP width per concurrency after fast dispatch; log accepted tokens/time. |
| P1 evidence | U2-PROV-b/e | Sampler must have nonzero in-window samples to qualify (warning insufficient); record loaded `.so` hashes, cache-hit counters, actual output lengths; historical flash-next-fast identities (U2-HIST) or label as public reference. |
| P3 memory | U2-36c/37e/37f | Peak-lifetime accounting (NVML vs allocator, phases), reusable workspaces; ledger arithmetic corrected (GiB; draft ~1,019 B/token from live tensors). |
| P3 PLE | U2-PLE-PIN | mlock of the 23.84 GiB PLE host buffer fails on every U2 boot since ≥2026-12-06 (RLIMIT_MEMLOCK 13.7 GiB host hard limit, rootless podman, CAP_IPC_LOCK=False); buffer is CUDA-pinned but not locked. Not a new U2 regression. Fix needs host limit change (workstation-setup, owner approval); measure H2D timing before/after. |
| P0 (independent review) | U2-DONOR-AB | `review-independent.md` §4: before any further port, A/B/B/A the qualified Speedy profile against ONE finished exact HyperBurst donor on real 150–200K code contexts + continuations (task completion, TTFT p50/p95, stalls, OOM, Wh/task). Feasibility 2026-12-11: local donor `8edd1fab4b6c` (C4 666.8 agg, FP8 KV, 4 slots, graphs 1–4; `bench/HB-REFERENCE-RC1.md`) is still in the engine repo, but its raw dir/process snapshots (`/srv/llm-cache/qwen38-flashnext/`) are gone → image + command line must be reconstructed and labelled. Profiler (37g) runs first in the current window because the engine is already up; it does not replace this A/B. |
| Stop rule | — | One compact report (identities, matched C1/C4 ≥1M, dispatch, regression causes, quality, ledger, one next experiment). Freeze on no gain/quality fail; prefer adopting the best public engine if integration cannot reach C4 goal. |

### U2-37 Arm C/D/E port sequence (2026-12-11, after valid Arm B baseline)

Precondition met: Arm B valid fail-closed C1/C4 ×3 (2026-12-11, 1.04M cap, `c883073484e8`, chunk 4096, warm; C1 240.5 med agg, C4 455.7 med agg). U2-36 cap ladder complete (1.16M qualified C1 242.5 / C4 499.5; 1.18M hard ceiling on `c883073484e8`) — all Arm C/D/E boots keep the same engine SHA until U2-37d lands, because each new SHA pays a cold per-SHA FlashInfer JIT (~40 min nvcc). One factor per boot; stock oracle and NVFP4 target KV preserved throughout; the P1a audit order is binding (`docs/u2/reports/U2-P1a-kernel-audit-2026-12-10.md`, items 4–6).

| Card | Source | What | Done when |
|---|---|---|---|
| U2-37a (Arm C) | `226930aa9de`, `1e968ca96f1`; `hillclimb_wide_gemm.py` | Wide Verify dense FP8 for 17–128 verify rows, flag-gated, stock rowwise W8A16 fallback kept | Only after the Arm B profile confirms the 17–128 row band is hot (skip if C4 stays inside the 1–16 W8A16 band); zero-tolerance rowwise exact fixtures; CPU gate + independent review; then paired on/off A/B on the same immutable head |
| U2-37b (Arm D) | inspect `0e0db602754f` against B54 `mqa.py:912-951` | Grouped-QSA dispatch allow for page-64/SM120 — a two-condition dispatch allow, not a kernel re-port (grouped kernel already present via upstream `49b9657aba9`) | Only after C is stable; graph-capture, 4-row dispatch and decode-selection proof; decline paths for non-allowed shapes retained and tested |
| U2-37c (Arm E) | Penny `916224dea76`, `accd7dd028c`, `fb193a23832`, final selector `81385579d00` | Penny 3.2.1 scale packing: complete paired loader/codec/selector/FlashInfer stack behind one startup flag | Only after C/D exactness + performance; prove B54 stock FlashInfer exposes the same entry points (`w_scale_csf`, `blob`, `desc`, `capture`, `parts`) before any loader flag is connected; TP1 launch contract; startup-only shared scratch; exactness gates mandatory |
| U2-37d (ceiling) | `qwen4_exp.py:2189` | In-place `gated_value + conv_output` (`torch.add(..., out=gated_value)`) removing the last full 80 MiB PLE activation copy; separate family commit with zero-tolerance exactness + pointer-reuse test (pattern of `c883073484e8`) | Lands after the cap re-raise completes; lifts the activation-chain ceiling so the next cap steps can exceed 1.18M; boot plan accounts for the new SHA's cold JIT cost **State 2026-12-11:** landed `cef507d17cb`, review 3/3 PASS (`505aa4ab71`, `1748c3a5c4`); next proof: 1.18M boot → 32K smoke → C1/C4 ×3 vs 1.16M control. |
| U2-37e (ceiling-2, P1) | deep review 2026-12-11; `qwen4_exp.py:2545/2547` | `_add_ple_embedding`: `out = self.ple(...); out.add_(residual)` (and CP path) — next predicted 80 MiB full-hidden copy at 1.18M+; never mutate `residual` (HC/mix reuse) | pointer-reuse + bit-exact unit test, negative control; boot together with 37d as one MEMACCT factor |
| U2-37f (P2) | deep review 2026-12-11 | in-place `F.silu` on decode/generic `_short_conv` returns; add SP-branch (`:2167-2189`) and decode-fast-path tests for 37d | CPU tests pass; exactness zero-tolerance |
| U2-37g (profile, P1, before Arm C) | deep review 2026-12-11 | Decode attribution at C1/C4 on the newest cap head (torch-profiler/nsys): MoE, verify GEMM, attention, PLE/HC, sampler, TTFT share vs Hyperboost config; record verify-row histogram (decides Arm C skip rule) | ranked gap table committed; sets C/D/E/31q order |
| U2-31q (P1, after cap proof) | U2-31 HyperBurst v5 low-M MoE (landed opt-in) | qualify `SGLANG_SM120_LOWM_MOE=1` as single factor on the qualified cap profile; exactness vs U2-31c stock-oracle schema | fail-closed C1/C4 ×3 + accuracy; likely largest C1 lever |
| U2-37h (P2) | deep review 2026-12-11 | MTP draft depth/acceptance sweep at fixed cap | acceptance + decode tok/s table |
| U2-36b (P1; ladder part CANCELLED by owner review) | deep review | Family label (resolved 2026-12-11: R01 is label of record, head unchanged until GPU evidence): engine commits `c883073484e`/`cef507d17cb` carry `QFN-R01-MEMACCT` (ACCEPT, head `38f758db5c39`) while status/ledger use `QFN-U2-MEMACCT` (HOLD-REWORK). Decide one family; advance head only after GPU proof; then ladder 1.20→1.30M | family_gate OK with matching identity |
| U2-36c (P2) | ledger rows GDN/causal_conv1d/DeltaRule | boot-sized workspace pool instead of on-demand `new_empty` (280/118 MiB) so fragmentation slack stops setting the cap | ledger shows reduced transient peak |
| U2-PROV-b (P1) | tools review | bench-run sampler: shared EXIT trap (done 2026-12-11), zero-sample warning (done); TODO: `engine-metrics.jsonl` hash in manifest, counter-reset detection | mock + live run |
| U2-PROV-c (P1) | tools review | **commit gate done 2026-12-11** (bearer/basic, sk-/hf_/ghp_/glpat-/xox prefixes, URL creds; 6 fixtures, 0 repo false positives); TODO acc-run.sh redaction: add `bearer|authorization|auth`, token prefixes (`sk-`,`hf_`,`ghp_`,`glpat-`), URL credentials, <16-char values; fixture tests | fixture suite passes |
| U2-PROV-d (P2) | tools review | strip leading date from bench labels (double-date run dirs `2026-12-11-2026-12-11-…`); fix doc references | new runs single-date |

## 4. GPU cards (orchestrator)
Lab: one engine at a time, always **port 30000**, container `speedy-prod`, always the **newest** candidate; no restore of old engines. Procedure: `runbook-orchestrator.md` §5.
DAG after historical G2: PROV + COR → corrected headless stock → U2-30 → profile-ranked exact candidates → G3 → G4. Run stock controls on the newest head with features off. Before each switch use `runbook-orchestrator.md` §5.0: immutable manifest, per-commit T1/T2 rows, MAI/local PASS/PASS and release-log entry.
| Card | Needs | What | Gate |
|---|---|---|---|
| G1 | A11, A12, A08, C01 | boot U2 head via `run-u2.sh`; on failure keep logs, dispatch fix card, boot again (no fallback engine) | `/health` 200, 20-request smoke incl. long prefill, verify, slot reuse; `boot.tsv` |
| G2 | final G1, P closure | Historical streamlined whole-product throughput screen: one ABBA, all points ≥0.99 | Supersedes the original G2 lower-bound requirement **only for this screen**. Cross-product exactness unresolved. |
| G3 | COR, 30-stock, ranked exact families | Supersedes one bulk comparison to old G2: fresh same-config stock, feature-isolated tests then combined; preregister 4× ABBA/independence, lower bound and noise rule per level per `plan.md` | throughput gain on named metric, no gated level regression, stock TF/target decode-verify and quality gates; no pooling across heads/images |
| G4 | G3 + owner | tag `lkg/u2-<date>` as a reference point | owner OK, C8 long-prefill soak |

## 5. Report template
```markdown
# U2-<card> report
- Executor/model:
- u2/wip start → end SHA (pushed: `git ls-remote origin u2/wip`):
- Commits: <sha> <subject> | Source: <sha> | Family:
- Paths (count; rows of families-u2.tsv applied):
- Gates: diff --check / compileall / ruff / pytest --collect-only count / pytest result (exact commands)
- GPU-pending node IDs:
- Memory hotspots:
- Open questions (did not guess):
```
