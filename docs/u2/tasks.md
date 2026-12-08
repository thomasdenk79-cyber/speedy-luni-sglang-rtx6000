# U2 task cards — executor-proof plan (v2, after Astra review)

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

### U2-P parity closure (current critical path)

Owner of measurement and switches: orchestrator. One candidate writer; tester independently reviews the same immutable SHA. The following is execution order, not permission to switch during an active suite.

1. **Finish RC4/RC5 evidence as labelled.** Treat short suites as screens. P19/P21/P22/P23 review commits are not in RC5 `af5b8ac`. Diagnose cross-arm TF at fixed positions first; split input prefill, target verify and replay. Keep current threshold until the source of the difference is identified.
2. **P0/P1 reproducible candidate.** Integrate the reviewed fixes, implement **P15** in launcher: pinned source/toolchain/ABI manifest, stage build in temporary sibling, publish atomically after checking both imports in the serving environment, fail when Cake requested but unavailable. Qualify a fresh SHA/cache; verify actual Cake kernel hits on eligible shapes. For **P22b** compare packed scales for second-half rows against the unsplit buffer; `swizzled_input_sf` is a layout flag, not a tensor. Use explicit format/stride, split before quantizing or at tile boundaries with correct padded scale offsets; retain capture/VT no-split guard. Tests: unscaled, linear and 128x4 swizzled, odd and tile-boundary row counts, recursive retry and no second-half reuse. Tail rows must not change active results.
3. **P16 proof before ACCEPT.** Gate validation and C2 noise protocol are in `plan.md`. Add failure fixtures for valid-looking empty/truncated TF and traces, dropped but nonzero route count and FP32 router fallback; calibrate on control self-comparison. Record call site *and* observed route. P04b: compare A05's identity-free full-row PLE verify slice vs ragged/padded fallback; implement if the A05 exact workload fires it, otherwise document off-profile scope. For P20 demonstrate whether A05's H2 K0 actually fires with MIX2 off before changing layer-boundary protocol. If needed, model a **separate** FFN update kind, with matching facts/readout support, owning `{producer HC, routed output, residual, partials, shared output/gate}` until exactly one consume/materialize. Guard TP/DP/CP/EP/SP, PLE (one-based IDs), stage end, last layer, draft singleton, aux/hidden capture and empty rows. Use real PP partition bounds from model construction, not layer-local defaults. Test adjacent PLE indices, eager/captured 1/16/>16 rows, forced materialize vs reference; never flip `outlives_layer` alone.
4. **P18 before identity freeze:** immutable backups; rebuild only into a new FF series from `u2/next` with the broken ranges folded (or submit another independently reviewed provenance-preserving landing design). Compare tree IDs byte-for-byte with the intended bundle, preserve family mapping and trailers, simulate `family_gate.py land` and resolve per-commit whitespace without editing unrelated upstream files. Generate G1/G2 evidence at that exact SHA; set family ACCEPT only with matching identities and refresh the notes checkout the actual engine hook reads. No history rewrite of published/measured RCs.
5. **Post-G2:** U2-30 profile C1/C8 including prefill/verify/draft split. Rank B/U2-31…37 by observed cost and gate kernel exactness before composition; C02/P05/P10/P24 form a separately timed startup bundle. P24 ports A05 `fused_moe_triton/layer.py` stager call sites *after* shard/padding selection, including scalar/input scales and checked fallback; require byte equality, nonzero target/draft counters, wall time and bounded pinned memory. G3 compare to G2 U2, G4 soak/tag; U2-4 lossy in separately named profiles, U2-5 KV+Mamba tier correctness and reuse/TTFT.

## 4. GPU cards (orchestrator)
Lab: one engine at a time, always **port 30000**, container `speedy-prod`, always the **newest** candidate; no restore of old engines. Procedure: `runbook-orchestrator.md` §5.
DAG: A01→A02→A13→A03…A09 (+A08)→A12→A10→A11→C01 → G1 → parity closure → **G1 + G2 on final head** → U2-30 and ranked B/C cards → G3 → G4.
| Card | Needs | What | Gate |
|---|---|---|---|
| G1 | A11, A12, A08, C01 | boot U2 head via `run-u2.sh`; on failure keep logs, dispatch fix card, boot again (no fallback engine) | `/health` 200, 20-request smoke incl. long prefill, verify, slot reuse; `boot.tsv` |
| G2 | final G1, P closure | Whole-product non-inferiority U2 vs A05, same exact profile/fraction/method; preregister balanced boot pairs, C1/2/4/6/8 with 48/48, both 250-item suites (≤4 fewer), teacher-forced and matched-route proof | `plan.md` G2 protocol; all levels ≥0.99 with lower bound ≥0.99; inconclusive stays HOLD; greedy text informational |
| G3 | B, C cards | one bulk boot of new U2 head vs G2 U2 numbers; restart-bisect only if regression | no regression; boot time recorded |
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
