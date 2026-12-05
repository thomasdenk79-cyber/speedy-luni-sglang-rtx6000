# U2-A10 parallel preflight (LAUNCHER: exact profile + single fraction) — read-only, 2026-12-05

Subagent preflight for the later local executor. No engine edits, no GPU, no commits.
Identities: BASE `2b71d22d6a0`, REF `0bacb363cf5` (read-only reference), U2 start `09ce273be2d` (A00),
`u2/wip` head at preflight time `a8745e71230` (A05 in flight: PLE/HC commits landed, GDN commit still
uncommitted in the worktree — `gdn_qkvz_nvfp4.py`, `test_gdn_qkvz_nvfp4.py`, `triton_gdn_fused_proj.py`
dirty/untracked; do not touch). Repo `/srv/community-repos/speedy-wt/U2`, branch `u2/wip`.
Engine UP on :30000 = T1 control `071fe46a3c5` (`/srv/community-repos/speedy-wt/A05` mounted as
`/opt/sglang`, `speedy-prod`, port 30000, G2 control arm).

## 1. Row set (families-u2.tsv, unit == A10)

| Status | Path | Disposition | Note |
|---|---|---|---|
| A | `serve-fast.sh` | COPY | 486 L new at REF; absent BASE and head (verified `git cat-file`) |
| A | `serve-local.sh` | COPY | 169 L; emits `--mem-fraction-static "$MEM_FRACTION"` (REF L67) |
| A | `server.py` | COPY | 62 L; admin-key via env, PLE early reader, import-GC off; imports `tr_compat.py` (L54) |
| A | `tr_compat.py` | COPY | 134 L; dormant TR loader, rejects `SGLANG_TACTIC_ROWS!=1` |
| M | `python/sglang/launch_server.py` | PORT | 2 hunks BASE..REF == 2 hunks head..REF (untouched by A03–A05): header + `SGLANG_FAST_FRONT` branch (uses `os.getenv` — ensure `import os`, ruff F821 will catch) |
| M | `python/sglang/srt/entrypoints/http_server.py` | PORT | 1 hunk: MODIFICATIONS header only |
| M | `python/sglang/srt/model_executor/model_runner.py` | shared | unit `A06+A09+A10+A11`; A10 takes **no bulk hunk** — `_boot_gc_setup`/`_front_timing` symbols belong to A11's card, decide ownership then |

Chain prerequisites owned by other cards (do not COPY them in A10): `adaptive/w16_c{1,4,6,8,mc,mc7}.json`
and `tokenmaps/public_{32768,49152}.{pt,sources.json}` are **A09 COPY**; `configs/pennyroyal/serve-*.sh`
are A06 COPY; `python/sglang/_front_timing.py` is C01–C06 COPY. The A10 `--print` run needs
`tokenmaps/public_49152.pt` (default `TOKEN_MAP`, REF L23) and `adaptive/w16_c4.json`
(`WA_DEFAULT_CONFIG`, REF L79) present in the tree → A10 hard-mechanically depends on A09 landing.

## 2. Entry gate and current status

- tasks.md A10: "Needs: A09, LAUNCHER unit applied" (the LAUNCHER unit **is** A10). dag.tsv: `A10 needs A12`.
  Binding chain (status.md + dag.tsv): A05(running) → A06 → A07 → A08 → A09 → A12 → A10 → A11 → C01 → G1.
  All of A06–A09, A12 are `todo`. A10 starts only when A05..A09 and A12 are ACCEPT.
- A05 must land its GDN commit (`SGLANG_GDN_QKVZ_NVFP4` env key is **still missing** in
  `python/sglang/srt/environ.py` at head — verified). Re-run every `git diff head..REF` number at
  card start; head will have moved by 4+ units.
- Protected A00/A12 fixes: neither of the seven A10 rows touches `arg_groups/kv_cache_hook.py` or
  `model_executor/pool_configurator.py` (verified against the row set). Guard: A10 must **not** add any
  pool/slot sizing via launcher flags — that belongs to `QFN-R01-MEMACCT` / `QFN-U2-MEMACCT`
  (both HOLD-REWORK in `patches/families.yaml`, rows 48 and 138). AGENTS.md rule: launch-flag tuning is
  not a fix.
- A10 commit trailer: `Family: QFN-U2-LAUNCHER` (exists, status HOLD-REWORK, refs `u2/next`;
  `u2/wip` is ungated backup). Keep `MODIFICATIONS.md`/`THIRD_PARTY_NOTICES.md` rules from tasks.md §2.

## 3. Single-fraction finding (the core of A10 — confirmed defect)

REF (and the identical live control at `071fe46a3c5`) emit **two** fraction flags for profile `wa`:
1. `serve-local.sh` L67 always adds `--mem-fraction-static "$MEM_FRACTION"` (default `0.96`, L24);
2. `serve-fast.sh` L483 (`wa`) appends `--mem-fraction-static "$WA_EFFECTIVE_MEM_FRACTION"` **after**
   serve-local's own flag via `"$@"` → argparse last-wins, WA value silently wins.

This is exactly the U1 launcher-layering defect (`reports/u2-gap.md` L24/L99: "`--mem-fraction-static
0.91` layers on top of `WA_MEM_FRACTION=0.96`") under families `QFN-R01-MEMACCT`/`QFN-U2-MEMACCT`.
`WA_EFFECTIVE_MEM_FRACTION` is computed once at REF L429: `WA_MEM_FRACTION − DISPLAY_RESERVE_GB/GPU_MEMORY_GB`
(defaults 0.96 / 7 / 95.6). Fix direction per card: keep serve-local's `MEM_FRACTION` as the **one**
emitted source; serve-fast converts its reserve math into `export MEM_FRACTION="$WA_EFFECTIVE_MEM_FRACTION"`
and drops its CLI flag; refuse any caller `--mem-fraction-static` in the `wa` branch of `"$@"` (grep before
exec, exit 2). The card's assert test then counts exactly one occurrence in the printed argv.

**Arithmetic gap (blocking Open question OQ1):** the card's test value "resolved effective fraction ≈ 0.80"
does not follow from REF defaults: live control runs `DISPLAY_RESERVE_GB=4.2` with everything else default →
`0.96 − 4.2/95.6 = 0.9161`, not 0.80. To hit ≈0.80 with one subtraction, the exact profile must pin a base of
≈0.844 (e.g. `WA_MEM_FRACTION=0.844` → 0.8001), or the card means a different mechanism (plan.md "reduced
fixed fraction for headroom until U2-4"). Executor: do not guess (rule 9) — put OQ1 to the orchestrator and
land the single-source rework (which is target-independent) even before the base value is fixed.

## 4. Exact-profile audit (card's canonical env vs REF reality)

Card-required values and their REF defaults / consumers (grep evidence at REF):

| Key | Card exact value | REF serve-fast default | Consumer file | Owner card | Risk |
|---|---|---|---|---|---|
| `SGLANG_MOE_PRUNE_SINGLETON_TAU` | 0 | `${PRUNE_TAU:-0.08}` (L273) | `srt/layers/moe/prune_singleton.py`, `moe_runner/flashinfer_cutlass.py` | A07 (both rows DEFER) | inert until A07; set =0 anyway, assert prints it |
| `SGLANG_MOE_PRUNE_IN_PROLOGUE` | 0 | 1 (L274; forced 0 in expert-tier branch L144) | same | A07 DEFER | same |
| `SGLANG_GDN_QKVZ_NVFP4` | 0 | wa-normal branch defaults **1** (L186) | `srt/layers/quantization/gdn_qkvz_nvfp4.py` (A05, in flight) | A05 | must be explicit 0 — REF default is 1 for wa-normal |
| `SGLANG_HC_MIX2_FP8` | 0 | 1 (L253) | `layers/hc_mix2_triton.py` (DEFER!) + `layers/hyperconnection.py` (A05 PORT) | A05 | OQ2: card keeps `SGLANG_HC_MIX2=1` (L249) while its kernel row is DEFER — verify hyperconnection falls back without the module, else also pin `SGLANG_HC_MIX2=0` |
| `FLASH_NEXT_EDITION` | normal | default normal (L55–59) | launcher-local | A10 | assert only |
| `OEA` | 0 | normal ⇒ `EDITION_OEA=0` (L57) | launcher-local ⇒ `SGLANG_OEA_K0=0` (L390) | A10 | assert `SGLANG_OEA_K0=0` in JSON env |
| `SGLANG_MTP_LMHEAD_NVFP4` | audit | 1 in one wa branch (L269), 0 else (L272) | `srt/speculative/eagle_worker_v2.py` (draft-side) | A09 | allowed only with proof target verification stays exact — write proof in report |

Beyond the card's six, REF serve-fast exports many more output-affecting defaults **on** (`SGLANG_FP8_W8A16_GEMV=1`,
`SGLANG_KV_FP8_FUSED_STORE=1`, `SGLANG_GDN_PROJ_DIRECT_LAYOUT=1`, `SGLANG_GDN_CONV_CHAIN_PARALLEL=1`,
`SGLANG_GDN_AB_STASH_DIRECT=1`, `SGLANG_HC_APPLY_MIX_FUSED=1`, `SGLANG_HC_GATE_EARLY=2`, `SGLANG_HC_LAYER_APPLY_FUSED=1`,
`SGLANG_DRAFT_LOGITS_OUT=1`, `SGLANG_DRAFT_SKIP_VOCAB_WEIGHTS=1`, `SGLANG_MTP_EMBED_TABLE=1`, `SGLANG_NORM_INTO_GEMV=1`,
`SGLANG_OPT_DRAFT_MOE_GEMV=1`, `SGLANG_ENABLE_QSA_SHARED_TAIL_PREFIX=1`, `SGLANG_SPEC_MIN_P=1`, sparse-RS/bundle-2 group
L395–424, `SGLANG_OPT_*_TAIL/*_FUSED_*`; `FLASH_NEXT_HICACHE_GB=32` default, live control overrides to 0).
The live control arm runs these REF defaults as-is, so the G2 "both arms same exact profile" rule needs an explicit
stance: keep the card's six + documented `FLASH_NEXT_HICACHE_GB=0`/`DISPLAY_RESERVE_GB=4.2`, or zero the whole
lossy/opt-in group. OQ3 for the orchestrator; the `--print` assert test should pin the **complete** env set the
arms will use.

## 5. Dependencies A06–A09 (measured, not assumed)

157 env keys are exported by the four launcher scripts; 140 are absent in head `environ.py`; **44 of those exist
at REF `environ.py`** and are still missing at head — these are the real A06–A09 landing dependency
(`SGLANG_OEA_*`, `SGLANG_OPT_DRAFT_*`, `SGLANG_OPT_SPEC_SPARSE_*`, `SGLANG_RS_*`, `SGLANG_SPEC_MIN_P`,
`SGLANG_MTP_*`, `SGLANG_ROUTER_GEMV`, `SGLANG_FAST_FRONT`, `SGLANG_STARTUP_*`, `SGLANG_WEIGHT_*`,
`SGLANG_SWIZZLE_ON_DEVICE`, `SGLANG_GDN_QKVZ_NVFP4`, `SGLANG_OPT_GDN_FRONT_OVERLAP`, `SGLANG_CUTE_DSL_PERSIST`,
`SGLANG_MOE_BULK_LOAD`, `SGLANG_GRAPH_GC_COLLECT`, `SGLANG_LOAD_GC_FREEZE`, `SGLANG_OPT_MAMBA_NONE_MODE_SIZING`, …).
Missing keys are **inert, not fatal** for `--print` (bash + stdlib python only, no sglang import), but the card's
"exact env values" assertions only make sense once A06/A09 own their consumers. Launcher *execution* needs
nothing from A06–A09; the *test* needs A09's chain files (see §1). `SGLANG_FRONT_TIMING` default 1 (L321) wires
`_front_timing.py` (COPY is C01–C06/A11 unit) — A10 may export the key; the module import happens inside sglang,
absent-safe for print.

## 6. CPU test plan (image ID binding, rule 7)

```bash
IMG=13a05020f335   # localhost/speedy-nightly-base:47c790c8; if missing: stop and report
podman run --rm --network none -v /srv/community-repos/speedy-wt/U2:/opt/sglang:ro -w /opt/sglang \
  -e PYTHONPATH=/opt/sglang/python $IMG bash -c \
  'python -c "import sglang,sys; assert sglang.__file__.startswith(\"/opt/sglang/python\")" && \
   python -m pytest -q -p no:cacheprovider <node ids>'
```
- Print gate command (card Done): `TARGET_MODEL=/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local CONC=8 bash /opt/sglang/serve-fast.sh wa --print`
  → serve-fast sets `FLASH_NEXT_PRINT_ONLY=1` (L21) and execs `serve-local.sh`, whose print branch (L87–148)
  prints `{"argv":..., "env":...}` JSON. Assert: exactly one `--mem-fraction-static`; `--cuda-graph-bs-decode 1..8`
  (REF L179–180 builds 1..CONC); `--kv-cache-dtype` + `--speculative-draft-kv-cache-dtype` values; the §4 exact
  values inside `env` (whitelist L92–99 passes `SGLANG_*` prefixed keys).
- Pitfalls: (a) missing `flashinfer-vt/vtoea` trees print an error line (L16–19) but print-only continues — test
  must check rc/stdout JSON, not stderr silence; (b) `SGLANG_TACTIC_ROWS` must be unset/0 (L5–7 fail-fast);
  (c) `TARGET_MODEL` only needs to be set (no directory check on the print path); (d) `CONC` ∈ {1,4,6,8}, `CONC>1`
  requires profile `wa` (L99–104); (e) the A03 pytest-availability blocker applies — resolve once with A05/A03.
- Node IDs (run `--collect-only` first): `test/test_bundle2_launcher.py`, `test/test_c8_table.py`,
  `test/test_pycache_launcher.py`, `test/registered/unit/test_argv_redaction.py` (register_cpu_ci
  `base-a-test-cpu`) — all four drive `serve-fast.sh wa --print`/`serve-local.sh` via subprocess; they are
  COPY TEST rows with owner `A03-A09-test` (no card). **Decision needed: assign these four launcher tests to
  the A10 card** (they gate launcher behaviour). Plus the A10 NEW-TEST
  `test/registered/unit/misc/test_u2_tr_compat.py` (tsv row; CPU import + assert the tactic-rows refusal and
  policy-digest pin — REF `tr_compat.py` L15–20) and a new assert test for the single fraction (§6 print gate)
  as `test/registered/unit/misc/test_u2_a10_exact_profile.py` with `register_cpu_ci`.
- GPU-pending (G1 only): real boot with the printed argv; `--qwen4-exp-dense-fp8 shared_expert,attn,linear_attn,lm_head,mtp_dense`
  arg must be accepted by `server_args` (A05 dense_fp8), flashinfer tree presence check (`PRINT_ONLY=0` path exits 2),
  all §4 opt-ins actually resolving.

## 7. Exact commit/test order (each commit: `diff --check` clean, compileall, ruff F821, push `u2/wip`)

1. **COPY chain**: `serve-fast.sh serve-local.sh server.py tr_compat.py` from REF (`git checkout 0bacb363cf5 -- …`,
   verify `git diff --exit-code 0bacb363cf5 -- <path>`). Gate: import-free smoke — `bash -n` all four +
   `--print` still works pre-modification (prints REF double-flag; record baseline in report).
2. **PORT `launch_server.py`** (2 hunks; check `import os`) + **PORT `http_server.py`** (header hunk).
   Gate: `compileall`, ruff, `test_argv_redaction.py` collect + run.
3. **Single-fraction rework**: serve-local sole source; serve-fast wa exports `MEM_FRACTION`, refuses caller
   `--mem-fraction-static` in wa `"$@"` (exit 2). Gate: `test_argv_redaction.py` + new fraction assert test
   (OQ1 base value may still be open — assert "exactly one flag + reserve subtracted once" independent of base).
4. **Exact profile**: explicit six canonical assignments per §4 in the wa-normal branch (or an `EXACT_PROFILE=1`
   section), incl. `FLASH_NEXT_HICACHE_GB=0` decision (OQ3), `DISPLAY_RESERVE_GB=4.2`, `GPU_MEMORY_GB=95.6`.
   Gate: full print-gate asserts of §6.
5. **COPY launcher tests**: the four §6 test rows + the two misc NEW-TESTs. Gate: all node IDs PASS in the CPU
   container; then independent review (mai-code-2-flash mechanical) → orchestrator `awaiting_review`.

model_runner.py: take nothing in A10 unless the A06/A09/A11 hunk split (per families-u2.tsv symbol list
`_boot_gc_setup,trace,maybe_capture_gdn_recovery_graphs`) leaves a genuinely launcher-owned hunk; document the
decision either way.

## 8. Review and evidence hooks (AGENTS.md test-release rule)

Record per commit in the manifest: hypothesis, source hunk (`git diff 2b71d22d6a0 0bacb363cf5 -- <path>` anchor),
profile (`wa`, CONC=8, exact env), current metric (`--print` JSON digest), failure mode (double fraction),
decision, next proof (G1 boot with printed argv), reviewer. A10 commits batch into the first GPU test-release
bundle with A11+C01; before that switch: dual independent review (orchestrator + `local/qwen3.8`) PASS/PASS,
then agent-traffic stop + GPU lock. Do not drop the fraction rework for any boot failure (HOLD-REWORK rule).

## 9. Open questions for the orchestrator (do not guess)

- **OQ1 (blocking the Done gate only):** base fraction that resolves to ≈0.80 — REF defaults give 0.9161 at
  reserve 4.2/95.6. Pin base ≈0.844 in the exact profile, or correct the card's test value to the measured
  control-arm value. Orchestrator/owner decides (tie to `QFN-R01-MEMACCT` ledger, plan.md headroom rule).
- **OQ2:** `SGLANG_HC_MIX2=1` with `hc_mix2_triton.py` DEFER — prove `hyperconnection.py` falls back without the
  module or add `SGLANG_HC_MIX2=0` to the exact profile.
- **OQ3:** stance on the ~25 additional REF `=1` opt-ins (§4 list) for the G2 "same exact profile" arms; the
  live control currently runs them on.
- **OQ4:** owner of the four launcher COPY-TEST rows (`A03-A09-test`) — recommend A10 (rows to re-tag).
- **OQ5:** A11 overlap — `_front_timing.py` COPY and `SGLANG_FRONT_TIMING` export; confirm A10 exports only,
  A11 lands the module.
