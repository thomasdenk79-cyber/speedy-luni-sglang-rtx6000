# U2-A06 — first safe commits: exact executor checklist (FC-1..FC-3)

Read-only next-card readiness analysis, 2026-12-05, by a local/Qwen subagent.
Immutable inspection head: A05 `7fc644bbf983c44706aa96b4ac747d33d9bf763b`
(`u2/wip`, tree clean; A05 = C1..C5a all landed). **No engine edits, no GPU, no port 30000,
no commits.** This card refines `U2-A06-parallel-preflight.md` (written at `a8745e71230`)
for the first three commits and supersedes it where they disagree (delta §1).

Contents: §1 re-measured delta · §2 FC-1 C4 field+validator · §3 FC-2 none-mode sizing
vs producers · §4 FC-3 args/env core · §5 environ ownership table · §6 CPU test commands ·
§7 protected-file invariants · §8 decisions for orchestrator · §9 verdict.

## 1. Re-measured at A05 head `7fc644bbf98` (delta vs preflight at `a8745e71230`)

| Item | Prefflight said | Verified now | Consequence |
|---|---|---|---|
| `arg_groups/fields/model.py` | PORT still-at-BASE | **EQ-REF already** (landed by earlier card) | FC-3: verify-only row, no commit |
| `fields/exec_.py` | +9 vs REF | still BASE, +9 vs REF (`gdn_mtp_cache_mode` only) | FC-1 |
| `fields/spec.py` | +18 vs REF | still BASE, +18 (map row unit = **A06**) | FC-3 |
| `arg_groups/overrides.py` | +115 vs REF | still BASE; REF delta = **redaction fns only** (`redacted_server_args`, `_sensitive_argv_options`, `redacted_argv`); REF consumers: overrides.py itself + `test/registered/unit/test_argv_redaction.py` (absent at HEAD) | FC-3 (COPY test with it) |
| `arg_groups/cuda_graph_hook.py` | +11 vs REF | still BASE; hunk = HyperBoost Qwen4Exp eager-prefill predicate; helper `model_config_of` already imported at HEAD → applies clean | FC-3 |
| `server_args.py` | +3 vs REF | still BASE; 3 lines = `front_phase` import + `Qwen4ExpForConditionalGeneration` arch entry + `front_phase()` call | FC-3 arch line only; hold front_phase hunk (needs C01 `_front_timing.py`, §4) |
| `model_runner.py` | hold `gdn_qkvz_nvfp4 import prepare` hunk if C3 missing | **`python/sglang/srt/layers/quantization/gdn_qkvz_nvfp4.py` + its test are at HEAD (A05)** → hold rule released; whole file still at BASE, 125+/1− vs REF | R2 later, not first commit |
| `environ.py` | A06 slices | HEAD already carries PLE/HC/CSF/QSA-switch keys (position-shifted vs REF — **not** duplicates; `SGLANG_ENABLE_QWEN4_PLE_FUSION` declared once, HEAD environ.py:396); remaining +144/−16 = position shifts + genuinely new keys (table §5) | FC-2/FC-3 |
| `test_gdn_mtp_cache_mode.py` | (A05 row) | landed by C4/C5a at HEAD, `register_cpu_ci` deliberately commented out; header comment names **A06** as owner of field+validator | FC-1 gate |
| `adaptive/w16_mc.json` (+c1,c4,c6,c8,mc7) | not mentioned | **absent at HEAD; exist only in REF; map rows = COPY unit A09** | FC-2 blocker → Q6 |
| qsa backend remaining hunks | 43 hunks @`a8745e` | re-anchor: remaining set = `git diff 7fc644bbf98 0bacb363cf5 -- <path>` (642+/102−) | R4 later |

A05 C5 audit note (protected files): `804167bfd30` **deleted** `kv_cache_hook.py` +
`pool_configurator.py` (1227/2052 lines) and `2100fd76f06` re-added them. Net at HEAD is
byte-identical to U2-start (§7), but commit `804167bfd30` alone is not bootable — do not
bisect onto it; bundle attribution should record this restore pair.

## 2. FC-1 — the `exec_.py` field + validator that A05-C4 needs (unblocks CLI + R0/R2)

Why first: C4 code at HEAD reads the field only via `getattr(..., "full")` fallbacks
(`gdn_backend.py:683,734`; `gdn_flashinfer.py:1080`) so HEAD boots, **but**
`maybe_capture_gdn_recovery_graphs` (REF model_runner, to be ported in R2) does
`self.server_args.gdn_mtp_cache_mode == "full"` **without fallback**, and R0's test
overrides the field via `override_server_args()`, which hard-rejects unknown
`__struct_fields__` names (`runtime_context.py:1275-1281`). The field must exist before
both. A05's own test header (landed, at HEAD) says: "Re-arm this registration when A06
lands the validator" — the spec is that test file.

Paths (all A06 map rows):
- `python/sglang/srt/arg_groups/fields/exec_.py` — PORT one hunk:
  `git diff 7fc644bbf98 0bacb363cf5 -- python/sglang/srt/arg_groups/fields/exec_.py`
  (single +9: `gdn_mtp_cache_mode: A[str, Arg(help=..., choices=["full","none"])] = "full"`
  inserted after `mamba_track_interval ... = 256`, before `enable_int8_mamba_checkpoint`).
- `python/sglang/srt/server_args.py` — **NEW code, not in REF** (verified:
  `_validate_gdn_mtp_cache_mode` is defined nowhere in REF; only the test calls it).
  Add method `ServerArgs._validate_gdn_mtp_cache_mode(self) -> None`.
- `test/registered/unit/server_args/test_gdn_mtp_cache_mode.py` — re-arm: uncomment
  `register_cpu_ci(est_time=5, suite="base-a-test-cpu")`, delete the DEFERRED block.

Validator contract (from the landed test, lines 44-135 — binding, exact message fragments):
1. `gdn_mtp_cache_mode != "none"` (e.g. `"full"`, `"auto"`) → return `None` immediately,
   no other checks (test also passes `"auto"`, so do **not** re-validate choices here).
2. mode `"none"` + (`enable_linear_replayssm_spec` **or** `enable_linear_replayssm`) →
   `raise ValueError` containing
   `--gdn-mtp-cache-mode=none is mutually exclusive with ReplaySSM`.
   **This check runs first** (`test_replayssm_guard_wins_over_topk_guard`: message must
   contain "mutually exclusive with ReplaySSM" and **not** contain "linear draft chain").
3. mode `"none"` + `(speculative_eagle_topk or 1) > 1` → `raise ValueError` containing
   `--gdn-mtp-cache-mode=none requires a linear draft chain` and
   `--speculative-eagle-topk=<value>`.
4. Accepted (return `None`): topk `None`/`1`; `extra_buffer`/`extra_buffer_lazy` with
   radix on; `extra_buffer` with `disable_radix_cache=True`; `no_buffer` + radix on.
   All consumed fields exist at HEAD (verified in `fields/exec_.py`/`fields/spec.py`).
5. Boot wiring: **do not touch** `validation_hook.py`/`attention_hook.py` (not A06 rows,
   EQ vs REF → not editable). Optional same-commit wiring is limited to `server_args.py`
   itself: call `self._validate_gdn_mtp_cache_mode()` inside the existing
   `ServerArgs.check_server_args()` wrapper (delegates to `validation_hook` — add the call
   beside it). Default `"full"` makes it a no-op at boot → zero regression risk.
   Decision Q7.

Commit gates (pinned image, §6): `python -m unittest
test.registered.unit.server_args.test_gdn_mtp_cache_mode` **all three classes green**
(validator + `TestFiRecoveryKernel` + `TestFlashInferTargetVerifyPolicy`), plus
`test.registered.unit.server_args.test_server_args`, plus static gates
(`git diff --cached --check`, `compileall`, `ruff --select F821,F401,F811,F841` — ruff on
host `~/.local/bin/ruff`), trailer `Family: QFN-U2-RUNTIME`, `Source:` lines citing
`0bacb363cf5` hunk + "validator: NEW, spec = A05-landed test".

## 3. FC-2 — none-mode sizing test **vs producers**: verdict and exact work

Verdict: a bare COPY of `test/registered/unit/mem_cache/test_mamba_none_mode_sizing.py`
is **not landable green today**. All four producer pieces are missing at HEAD
(verified by grep/`cat-file`):

| Producer piece | State at `7fc644bbf98` |
|---|---|
| `envs.SGLANG_OPT_MAMBA_NONE_MODE_SIZING` | **absent** from `environ.py` (REF adds it, hunk `@@ -2222,6 +2346,7`) |
| `get_exec().mamba.gdn_mtp_cache_mode` field | absent → provided by FC-1; **FC-2 must sit on FC-1** |
| `KVCacheConfigurator._none_mode_intermediate_sizes` + `_spec_intermediate_bytes` none-mode branch + joint-solve none-mode branch + `_none_mode_sizes` field | absent (kv_cache_configurator.py 101+/20− vs REF, hunk list below) |
| `adaptive/w16_mc.json` fixture | absent; REF-only; map unit **A09** — Q6 (test hard-opens the file: publish path `set_server_args` → `max_draft_tokens_of` → `resolve_candidate_steps_from_config` → `_load_adaptive_config` → `open(cfg_path)`, `adaptive_spec_params.py:95-103`) |

The A04 "producers" named in preflight §4 (`9a3428cecd8`, `50bc24bca17`, `5adf2dd6e66`)
are ancestors and must not regress, but they are **not** the none-mode producers: the test
was deleted by `0e21d33605c` precisely because the none-mode/GDN-sizing hunks were
left for A06. Do not expect the test to pass without the port.

Commit content (one feature = producer hunks + env key + test + fixture, one commit):
- `python/sglang/srt/environ.py` — one line: `SGLANG_OPT_MAMBA_NONE_MODE_SIZING =
  EnvBool(False)` (+ its two comment lines if the REF hunk carries them) from
  `git diff 7fc644bbf98 0bacb363cf5 -- python/sglang/srt/environ.py` hunk `@@ -2222,6 +2346,7`.
- `python/sglang/srt/mem_cache/kv_cache_configurator.py` — port these REF hunks
  (`git diff 7fc644bbf98 0bacb363cf5 -- <path>`, 101+/20− total). Verified preconditions at
  HEAD: `envs` imported (line 45), `get_spec`/`get_schedule`/`get_exec` imported,
  `_handle_max_mamba_cache` at 3858 with `pp_layer_scale`/`has_spec_dec`/`replayssm_active`
  locals (3880/3891/3899), `_spec_intermediate_bytes` at 3694, joint solve present,
  `conv_window_dedup_enabled(is_npu,is_cpu,speculative_eagle_topk,is_kda)` signature
  matches (`memory_pool.py:142`), `kimi_linear_config` exists in `configs/hybrid_arch.py`.
  1. `MODIFICATIONS.md` header line + `import os` (keep only if `os` stays used; else skip — F401).
  2. **Skip** the REF import `from sglang.srt.arg_groups.overrides import
     max_speculative_num_draft_tokens`: the later `runtime_context` import of the same
     name (already at HEAD, ~line 126-127) wins at runtime, and the double binding trips
     the `F811` gate. The 0-arg calls must resolve to the runtime_context version
     (`runtime_context.py:2055`), which the test's adaptive expectation depends on
     (`max(spec.num_draft, spec.max_speculative_num_draft_tokens)`; the `max_*` bound is
     published at `runtime_context.py:1099-1103`).
  3. `kimi_linear_config` into the `configs.hybrid_arch` import block.
  4. `conv_window_dedup_enabled` into the `mem_cache.memory_pool` import block.
  5. `_none_mode_sizes: Optional[Any] = field(init=False, default=None)` after `kv_shard_group`.
  6. (Optional, see Q8) DSPARK/DFLASH KDA guard in `init_new` req-to-token builder — not
     needed by the test; if held, say so in the commit message for later attribution.
  7. `max_running_requests` plumbing: call site in `_build_hybrid_linear_kv_pool` caller +
     keyword add in the def (pair the two; keep A04 content intact).
  8. `_none_mode_intermediate_sizes(num_layers)` method (before `_linear_lossless_verify_enabled`).
  9. none-mode early-branch in `_spec_intermediate_bytes` (uses `logger.info` — the test
     patches `{MODULE}.logger.info` and asserts the exact format string
     `"Mamba none-mode intermediate reservation: old=%d bytes, new=%d bytes"`).
  10. `self._none_mode_sizes` assignment (`has_spec_dec and not replayssm_active`) +
      joint-solve none-mode branch replacing the `(1 + D/ratio)` solve
      (keep the legacy/`_linear_lossless_verify_enabled` path in the `else:` —
      `test_flag_off_*` and `test_*legacy*` cases pin it).
- `test/registered/unit/mem_cache/test_mamba_none_mode_sizing.py` — COPY
  `git checkout 0bacb363cf5 -- <path>` + `git diff --exit-code 0bacb363cf5 -- <path>`.
  Byte-identical to what `5adf2dd6e66` once added (verified empty diff), so A04's
  delete-by-`0e21d33605c` leaves no residue. Trailer: `Family: QFN-U2-QSA-KV` for this
  path's row (Opus ownership audit), `Family: QFN-U2-RUNTIME` for the producer hunks —
  ask orchestrator which single trailer the engine-pre-push expects (Q9).
- `adaptive/w16_mc.json` — COPY **conditionally, Q6** (map row unit A09; test would
  FileNotFoundError without it; recommendation §8-Q6).

Gates: `python -m unittest test.registered.unit.mem_cache.test_mamba_none_mode_sizing`
(9 tests; `launch_tokens=4` vs `16` equality is the adaptive-table pin — a silent
fixture mis-wire shows up there), plus FC-1 module still green, plus A04 QSA unit suites
(no `qsa_kv_pool`/`pool_host` regressions from the configurator edits), static gates.
If any case is red: **copy-then-delete is NOT the fallback here** (that was A04's move) —
record `HOLD-REWORK` with the missing producer piece, per preflight §4.

## 4. FC-3 — args/env core remainder (after FC-1/FC-2)

One commit (or split further if the reviewer prefers):
- `server_args.py`: PORT only the arch-list line
  (`"Qwen4ExpForConditionalGeneration",` after `KimiK31ForConditionalGeneration`).
  **Hold** both `sglang._front_timing` hunks — `_front_timing.py` is a COPY row of unit
  **C01-C06** (STARTUP), absent at HEAD; import-closure rule 5. Re-check at C01/C05.
- `arg_groups/fields/spec.py`: PORT +18 (map unit A06, verified):
  `speculative_draft_model_override_args`, `_speculative_adaptive_initial_steps`
  (no_cli/resolvable), `speculative_ngram_chain_{min,max,window}_size`. First consumers
  are A09 files — fields-only commit per map; harmless defaults (`None`, `4/12/32768`).
- `arg_groups/fields/model.py`: **verify-only** (already EQ-REF at HEAD, §1) — no stage.
- `arg_groups/overrides.py`: PORT the +115 redaction hunks **with** COPY
  `test/registered/unit/test_argv_redaction.py` (absent at HEAD; its REF blob is the
  gate: `python -m unittest test.registered.unit.test_argv_redaction`). No A06 runtime
  consumer needs `redacted_argv` — land it here because the map row is A06 and the test
  is self-contained.
- `arg_groups/cuda_graph_hook.py`: PORT +11 (Qwen4Exp HyperBoost eager-prefill entry;
  `model_config_of` import already present).
- `environ.py`: keys land **with their consumer hunks**, never orphaned — see §5. The
  pure-declaration hunk for the three loader-block keys that belong to A06's later
  model_runner hunk set (`SGLANG_BOOT_GC_TRACE`, `SGLANG_LOAD_GC_FREEZE`,
  `SGLANG_CUTE_DSL_PERSIST`) moves to the R2 (model_runner) commit, not here.
  `third_party_cache_defaults` refactor (`defaults = {` + `SGLANG_CUTE_DSL_PERSIST`
  → `CUTE_DSL_CACHE_DIR`): land with the R2 model_runner hunk that reads the same key
  (previously assigned to A06 by preflight §2; env-gated default-off; decision Q10).

Gate: `test_server_args` (must stay 394/394 as preflight measured) + `test_argv_redaction`
+ import smoke of every touched module + A05 C1/C2 regression suites (§6).

## 5. Environ ownership (measured consumer → map unit; governs every A06 environ hunk)

Rule applied: a key is A06's iff **all** REF consumers are A06-owned files/hunks
(first-consumer rule). Keys whose consumers live in A03/A03b/A05/A07/A09/A10/C0x/LATER
files stay out of A06 entirely — the later unit declares them (they are absent at HEAD,
verified `HEAD=0`, except where noted).

**A06 declares (with the named consumer commit):**

| Key | REF consumer (map unit) | A06 commit |
|---|---|---|
| `SGLANG_OPT_MAMBA_NONE_MODE_SIZING` | `mem_cache/kv_cache_configurator.py` (row tagged A04; none-mode deferred to A06 by `0e21d33605c` — retag note Q5a) | FC-2 |
| `SGLANG_BOOT_GC_TRACE` | `model_executor/model_runner.py` `_boot_gc_setup` (A06 claim) | R2 |
| `SGLANG_LOAD_GC_FREEZE` | `model_runner.py` `_boot_gc_setup` + `loader.py` (C02/A03b share) | R2, land with the A06 hunk; loader later reads it fine |
| `SGLANG_CUTE_DSL_PERSIST` | `model_runner.py` (A06 boot hunk) + `third_party_cache_defaults` | R2 (Q10) |
| `SGLANG_GRAPH_GC_COLLECT` | `runner/base_cuda_graph_runner.py` (A06) | R2 |
| `SGLANG_STARTUP_AUTOTUNE_REPLAY` | `runner/flashinfer_autotune.py` (A06) + COPY test `unit/model_executor/test_flashinfer_autotune_replay.py` | R2 |
| `SGLANG_ENABLE_BF16_SPLITK_GEMM`, `SGLANG_BF16_GEMM_LOG_SHAPES` | `layers/quantization/unquant.py` (map: A06[RUNTIME-log] + A03b[behavior]) + COPY `kernels/ops/gemm/flashinfer_pr4266_..._splitk.py` | R2/R4 bundle (A03b card explicitly routes "BF16 logging" to A06/C05) |
| `SGLANG_OPT_COMMIT_GLUE_FUSED` | `attention/hybrid_linear_attn_backend.py` (A06) | R4 |
| `SGLANG_ENABLE_QSA_SHARED_TAIL_PREFIX` | `attention/qwen_sparse_attn_backend.py` (A06 remaining hunks) | R4 |
| `SGLANG_MM_PREWARM_POOL` | `entrypoints/engine.py` (A06 R3) (+ `llava.py` not in map) | R3 |
| `SGLANG_OPT_DRAFT_TAIL` | consumers include `runner/eager_runner.py` (A06) **and** three A09 files | hold with A09 unless the R2 eager_runner hunk ports reads it in the same commit — then declare there and note A09 dependency (Q11) |

**Not A06 (defer with the named unit; do not "helpfully" pre-declare):**
MTP_{INDEX_PLAN,PREFETCH,PREFETCH_LOCK,PREFETCH_HOLD_S}, WEIGHT_{READAHEAD*,DIRECT_READ*},
LOAD_CHECKSUM{,_FILE}, SWIZZLE_ON_DEVICE → loader/weight_utils rows (A03b/C02/A04);
ROUTER_GEMV → A03 `w8a16_gemv.py` + A05 `qwen2_moe.py`; EXPERT_MAP_INDEX → A05/A07
(qwen4_exp shared row); OEA* + `_OeaK0Env` class → **confirm preflight Q3: DEFER**
(sole consumer `oea_prologue.py`, LATER/LOSSY);
ADAPTIVE_POLICY/TRACE, RS_*, SPEC_MIN_P, OPT_SPEC_SPARSE_{VERIFY,RS,TOPK},
OPT_DRAFT_MOE_GEMV, OPT_DRAFT_TAIL_FUSED_CONF, OPT_RS_EXTEND_* → A09 (+A07/A03
consumers noted in §5 measurement);
HICACHE_MAMBA_LOAD_WAIT{,_SCOPE} → LATER (cache_controller);
`SGLANG_ENABLE_SPLITKV_VERIFY`, `SGLANG_NGRAM_FORCE_GREEDY_VERIFY` → **no REF python
consumer and absent at BASE/HEAD** (upstream keys; declare only in the final environ
EQ pass, whoever owns it — likely A09 ngram/eagle; do not invent a consumer);
`SGLANG_OPT_QSA_DRAFT_META_BATCH` → **already at HEAD (A04)** — verify, do not re-add;
`SGLANG_ENABLE_QWEN4_PLE_FUSION`, CSF keys, HC keys, five QSA switches → already at HEAD,
position-shifted in REF only (no action; the diff's `+` on moved lines is alignment noise).

## 6. CPU test commands (pinned image; read-only mount; proven A05 recipe)

Image verified present: `localhost/speedy-nightly-base:47c790c8` = `13a05020f335`.
pytest is NOT importable in the image venv — use `python -m unittest` (tasks.md rule 7
adapted per A03/A05 precedent). One container invocation per commit gate set
(three-entry PYTHONPATH is mandatory; `/work/python` alone cannot import the test package):

```bash
podman run --rm --network none -v /srv/community-repos/speedy-wt/U2:/opt/sglang:ro \
  -w /opt/sglang 13a05020f335 bash -c '
    P=/opt/sglang/python:/work/python:/opt/sglang
    PYTHONPATH=$P python -c "import sglang; assert sglang.__file__.startswith(\"/opt/sglang/python\")" &&
    PYTHONPATH=$P python -m unittest -v \
      test.registered.unit.server_args.test_gdn_mtp_cache_mode \
      test.registered.unit.server_args.test_server_args \
      test.registered.unit.mem_cache.test_mamba_none_mode_sizing \
      test.registered.unit.mem_cache.test_qsa_compressed_addressing \
      test.registered.unit.mem_cache.test_qsa_pool_host_unit \
      test.registered.unit.mem_cache.test_kv_pool_v_head_dim \
      test.registered.unit.models.test_qwen4_exp_ple_table \
      test.registered.unit.models.test_qwen4_exp_nvfp4_ple \
      test.registered.unit.models.test_qwen4_ple_verify \
      test.registered.unit.models.test_qwen4_exp_ple_rows \
      test.registered.unit.layers.attention.test_gdn_flashinfer_alignment'
```

Budget: `test_server_args` ≈ 10 min; full set ≈ 15-20 min (preflight measured 394/394,
626 s). Adjust module list per commit (FC-1 = first two; FC-2 = + none-mode + QSA +
configurator-touching; FC-3 = + `test_argv_redaction`, `test_u2_model/spec` NEW-TEST rows
if reviewer requires them per tasks.md NEW-TEST-REQUIRED rows for model/spec/overrides
rows). Collection errors, missing files, or all-skipped = NOT PASS (engine quality gates).
HC 7/7 suite (`test_hc_*`) stays green across all A06 commits. Static gates every commit:
`git diff --cached --check` + `python -m compileall -q <staged .py>` + host
`ruff check --select F821,F401,F811,F841 <staged>` (ruff at `~/.local/bin/ruff`).

## 7. Protected-file invariants (prove at every A06 commit, re-check at A12)

Verified **intact at `7fc644bbf98`** — byte-identical to the A00/U2-start landing
(blob hashes are the invariant):
- `python/sglang/srt/arg_groups/kv_cache_hook.py` = blob `b05fb710c8ec11c643d90415db780cda10c7e889`
- `python/sglang/srt/model_executor/pool_configurator.py` = blob `dfe1dd51842300d02f6d96b2d001696662faf643`

Per-commit check (must print IDENTICAL twice; REF never modified either file —
BASE..REF diff empty, HEAD-vs-REF delta is exactly the A00 fixes +50/−0 and +11/−1):

```bash
for f in python/sglang/srt/arg_groups/kv_cache_hook.py \
         python/sglang/srt/model_executor/pool_configurator.py; do
  [ "$(git rev-parse be9012ade57:$f)" = "$(git rev-parse HEAD:$f)" ] \
    && echo "IDENTICAL $f" || echo "DIVERGED $f"
done
```

No A06 COPY/PORT may stage either file. QSA exemption reachability (A12 will enforce;
run it as CPU probe after FC-3): QSA model config + `--kv-cache-dtype nvfp4` must parse
and QSA pool sizing must select the QSA method, never the generic NVFP4 pool path — no
new global validator in `server_args.py`/`overrides.py`/hooks may reject it first.
Audit trail: A05 `804167bfd30` deleted both files, `2100fd76f06` restored them — net
zero at HEAD (do not bisect onto `804167bfd30`).

## 8. Decisions for the orchestrator (new questions Q6-Q11; confirmations Q1-Q5)

- **Q6 (blocking FC-2):** `adaptive/w16_mc.json` is map unit A09 but FC-2's test
  hard-requires it (`open()` at `adaptive_spec_params.py:103`). Options: (a) recommended —
  amend the A09 row to pull **only** `w16_mc.json` forward into FC-2 (data-only, 77
  lines, no code; note the amendment in `families-u2.tsv` decision_reason, siblings
  `w16_mc7/c1/c4/c6/c8` stay A09); (b) run FC-2 after A09 (breaks bundle cadence);
  (c) fabricate the file (forbidden — COPY means byte-identity with REF).
- **Q5a (FC-2 trailer/ownership):** `kv_cache_configurator.py`'s map row is tagged
  `A04`, yet A04 landed without the none-mode hunks (`0e21d33605c` moved the test to
  A06 and named these hunks A06-owned). Record an explicit row amendment (none-mode
  hunks + `SGLANG_OPT_MAMBA_NONE_MODE_SIZING` → A06) before FC-2, else the family
  register gate (`scripts/family_gate.py`) can refuse on identity grounds.
- **Q7:** boot wiring of `_validate_gdn_mtp_cache_mode` — default = wire inside
  `ServerArgs.check_server_args()` (A06-owned file, default-"full" no-op, zero risk);
  do not touch `validation_hook.py`/`attention_hook.py`.
- **Q8:** DSPARK/DFLASH KDA guard hunk in `init_new` (kv_cache_configurator): port with
  FC-2 or hold for A09? Test does not need it; recommendation: hold, name it in the
  FC-2 commit message as held-for-A09.
- **Q9:** FC-2 spans two family rows (test row `QFN-U2-QSA-KV`, producer hunks RUNTIME).
  Confirm single trailer `Family: QFN-U2-RUNTIME` with a `Source:` line citing the QSA-KV
  test row, or split test COPY into an FC-2b with `QFN-U2-QSA-KV`.
- **Q10:** `third_party_cache_defaults` cute-dsl hunk: with R2 model_runner (per §5) or
  with C06/C01 (`cute_dsl_cache.py`)? Preflight assigned A06; first-consumer rule argues
  C06; key default off makes either safe.
- **Q11:** `SGLANG_OPT_DRAFT_TAIL` split-owner (A06 eager_runner vs A09 draft tail):
  default = defer whole key + eager_runner tail hunks to A09 (draft-tail is an A09
  feature); FC-3's eager_runner port excludes draft-tail hunks.
- **Q1 (confirm):** loader-side MTP prefetch (`_maybe_start_mtp_draft_prefetch`,
  MTP_* keys) stays out of A06 — loader row A03b+A04+A09+C02. Confirmed by measurement
  (§5); have A09/C02 claim it explicitly.
- **Q2 (confirm):** `configs/qwen3_5.py` R7 deferral stands; A05-C5 (landed,
  `804167bfd30`/`2100fd76f06`) owns it — check the C5 report claims the file, else
  re-tag the A06 row before G1.
- **Q3 (confirm, §5):** OEA keys + `_OeaK0Env` excluded from A06 — verified sole python
  consumer `oea_prologue.py` (LATER/DEFER-LOSSY).
- **Q4 (confirm):** `vt_policy.validate_environment` / `qwen4_exp_dense_fp8_quant_config`
  import re-port = A09/C5, not A06.
- **Q5 (confirm):** Pennyroyal serve scripts (R6) stay COPY-mandated; A10 audits the
  single-fraction rule before G1.

## 9. Verdict

**A06 is dispatchable at `7fc644bbf98`** for FC-1 → FC-2 → FC-3 once the orchestrator
(a) marks A05 done (status.md still `running`; C2/C4/C5 reviews on file), (b) rules on
Q6/Q5a/Q9 (all FC-2 inputs), and (c) stops agent traffic / takes the GPU lock only for
the later GPU bundle (A06's GPU-pending list is unchanged from preflight §7; never
CPU-faked). FC-1 is safe today (pure field + spec'd method + test re-arm). FC-2 must
port the producer, not just copy the test, and must not be marked green by skipping
cases. One shared-tree writer per commit; push `u2/wip` after each; record every landing
(HEAD sha + path list) in `log/actions.log` and the A06 report `docs/u2/reports/U2-A06.md`.
Preconditions re-verified this session: pinned image present, protected blobs identical,
A04 producers ancestors, `test_server_args` EQ-REF, C4 consumers getattr-guarded (no
breakage before FC-1), C4→R2 field dependency requires FC-1 before any model_runner port.
