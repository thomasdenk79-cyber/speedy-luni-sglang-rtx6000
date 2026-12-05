# U2-A06 — ownership decisions for preflight Q1–Q5

Read-only adjudication 2026-12-05 (subagent, P1 support for the A06 card). No engine
edits, no GPU, no port 30000, no commit. Every verdict below was resolved from
`docs/u2/families-u2.tsv` rows plus hunk-level diffs at the live engine heads
`u2/wip`/`u2/next` = `7fc644bbf98` (A05 C1–C6 landed: `3be2a632e73`..`7fc644bbf98`)
against REF `0bacb363cf5` and BASE `2b71d22d6a0` in `/srv/community-repos/speedy-wt/U2`.
This report supersedes the "Open questions" list of `U2-A06-parallel-preflight.md` §9;
it does not change its §§1–8 (inventory measured at `a8745e71230` — see §Drift below).

## Q1 — qwen4_exp MTP draft prefetch: NOT A06; single owner = C02[STARTUP]

Facts (all verified):
- REF `qwen4_exp.py` has exactly one prefetch hunk: the 4-line classmethod
  `mtp_draft_prefetch_filter(cls)` (REF L3636) delegating to
  `qwen4_exp_mtp.mtp_draft_prefetch_filter`. Absent at HEAD.
- `qwen4_exp_mtp.mtp_draft_prefetch_filter()` **is at HEAD** (L146, landed by A05-C6
  `7fc644bbf98`) — a passive callable, harmless alone.
- Producers `start_mtp_draft_prefetch` / `release_mtp_draft_prefetch` live in
  `model_loader/weight_utils.py` (REF L1230/L1239). Map row unit:
  `C02[STARTUP]+A03b[behavior]`.
- Consumer `_maybe_start_mtp_draft_prefetch` + `release_mtp_draft_prefetch("draft
  loaded")` live in `model_loader/loader.py` only. Map row unit:
  `A03b[behavior-structure]+A04[QSA-KV]+A09[SPEC]+C02[STARTUP]` — **no A06**.
- The loader import block also drags the `weight_utils` helpers
  (`safetensors_files_holding/_in_index`, `SafetensorsReadStats`,
  `filter_safetensors_files_by_weight_name`, `resolve_safetensors_files`,
  `safetensors_supports_pread`) — same producer card.

**Decision:** the whole MTP-draft-prefetch cluster (weight_utils producers + safetensors
helpers, loader hooks, and the `qwen4_exp.py` classmethod delegator) is owned by
**C02[STARTUP]** — one card lands producer+consumer+hook together, keeping feature
provenance and import closure in one place. A06 R5 shrinks to: COPY `layers/mtp_entry.py`
(consumer verified: `qwen4_exp_mtp.py` L323 lazy-imports `mtp_entry_fused`; bench/test
REF consumers are DROP rows) + the scope/GC/import hunks **only in A06-owned files**.
A06 does not touch `loader.py`, `weight_utils.py`, or any prefetch hunk.
HEAD is safe without the classmethod: the loader `getattr(..., None)` degrades to
no-prefetch.

**Mandatory map edits:**
1. `qwen4_exp.py` row: unit becomes `A05[MODEL]+A06[RUNTIME]+A04[QSA-KV]+C02[STARTUP-hook]`;
   hunk note "MTP-prefetch classmethod (REF L3636) reserved for C02".
2. `weight_utils.py` and `loader.py` rows: append "MTP draft prefetch cluster
   (start/release/helpers/_maybe_start/release-on-draft-loaded)" to the C02 scope in
   `hunks_symbols` so the C02 executor cannot miss it.

## Q2 — qwen3_5.py double ownership: RESOLVED AS NON-ISSUE (two different files)

The map has **two distinct rows**, no duplication:
- `python/sglang/srt/models/qwen3_5.py` — PORT MODEL `qwen4-exp-model-paths` **A05**:
  fully landed at `7fc644bbf98` (18 hunks incl. `_GDN_FRONT_OVERLAP` consumer at L303/
  L1299/L1397 — verified present at HEAD).
- `python/sglang/srt/configs/qwen3_5.py` — PORT RUNTIME `runtime-scope-and-environment`
  **A06**: still at BASE (HEAD..REF = +6/−3, the `num_experts=None` dense-vs-MoE fix).
  Its content has no relation to GDN front overlap.

`SGLANG_OPT_GDN_FRONT_OVERLAP` is consumed **only** in `models/qwen3_5.py` (REF grep);
A05-C6 already landed the key + consumer, so the A05-C5 routing assumption in R7 is
moot. **Decision:** drop the R7 deferral as a blocker — A06 may land
`configs/qwen3_5.py` (its own row, 6-line hunk) in R4; do not re-open
`models/qwen3_5.py` and do not re-declare the environ key.

**Mandatory map edit:** annotate the `configs/qwen3_5.py` row
"distinct file from models/qwen3_5.py (A05); no shared hunks" to kill the recurring
confusion.

## Q3 — OEA environ keys: EXCLUDED from A06; land with the LOSSY unit

Verified: REF `environ.py` adds `_OeaK0Env` + 7 keys (`SGLANG_OEA_K0/MODE/WIDTH/MAX_BS/
MIN_ROWS/STATS/CTL_FILE`). Sole Python consumers are `layers/moe/oea_prologue.py`
(row DEFER LOSSY LATER), `test/srt/layers/test_oea_prologue.py` (DEFER LOSSY) and the
`oea` dir row (DEFER LOSSY); the other REF match is the donor `serve-fast.sh`
(A10 LAUNCHER row, exporter only). **Nothing** matching `SGLANG_OEA|_OeaK0Env` exists
at HEAD. First-consumer rule ⇒ **defer the keys with their consumer**: A06's environ
slice must not declare them. A09/A10 keep `OEA=0`; whoever lands `oea_prologue.py`
(LATER/LOSSY card) declares class + keys in that same commit.

**Mandatory map edit:** `environ.py` row — scope note "OEA keys (`_OeaK0Env`, 7
`SGLANG_OEA_*`) excluded from A06; land atomically with `oea_prologue.py` (LOSSY
LATER); A10 must keep any `serve-fast.sh` OEA export inert/defaulted 0".

## Q4 — dense-FP8 vs vt_policy imports: split verdict

- `qwen4_exp_dense_fp8_quant_config`: **resolved by A05-C5/C5a**. Import + all three
  call sites verified at HEAD `qwen4_exp.py` (L70/2195/2206/2708); module
  `srt/qwen4_exp_dense_fp8.py` present; the `arg_groups/fields/model.py` field hunk
  (A06 row) was pulled into C5 and is now **EQ_REF** — A06 R1 treats that file as
  verify-only. No A06 action, no re-port.
- `vt_policy.validate_environment`: still excluded — REF `qwen4_exp.py` L127 import,
  L137 `_VT_TAU = validate_environment()`, and the three `_VT_TAU > 0` gates
  (REF L2887/L3264/L3278) are all absent at HEAD; `speculative/vt_policy.py` is a
  DEFER SPEC **A09** row. **Decision:** those qwen4_exp hunks + the re-port to REF
  import layout belong to **A09** and land atomically with `vt_policy.py`. A06 does
  not touch them.

**Mandatory map edits:** `vt_policy.py` row — note "consumes back-hunks in
`qwen4_exp.py` (import + `_VT_TAU` L137 + gates L2887/3264/3278); A09 lands both
sides". `qwen4_exp.py` row — hunk note "_VT_TAU hunks reserved for A09; dense-FP8
hunks CLOSED by A05-C5 (`2100fd76f06`/`804167bfd30`)".

## Q5 — Pennyroyal serve scripts: A06 COPY stands; A10 audit is binding pre-G1

`configs/pennyroyal/serve-flash-next.sh` (+118) and `serve-qwen38-27b-dflash2.sh`
(+119): COPY RUNTIME **A06** rows (R6, self-contained); directory absent at HEAD —
COPY stays mandatory and is not part of the canonical A10 chain (A10 owns
`serve-fast.sh`/`serve-local.sh`/`server.py`/`launch_server.py`/`http_server.py`/
`tr_compat.py`). Verified hard-coded fractions: flash-next `--mem-fraction-static 0.981`
(L98), dflash2 `--mem-fraction-static 0.92` (L95) → they are extra fraction sources
outside the A10 single-fraction chain that `U2-A10-fraction-review.md` currently audits
only for serve-local/serve-fast/`container/run.sh`. **Decision:** A06 R6 COPYs them
unchanged as reference configs (never used to boot :30000); **A10 must audit both
against the single-fraction rule before the G1 bundle boots**; A10's own `--print`
gate remains untouched by A06.

**Mandatory map edits:** both serve-script rows — add
"not canonical launcher; hard-coded fraction 0.981/0.92; A10 single-fraction audit
required before G1".

## Drift corrections to the A06 preflight (measured at head `7fc644bbf98`)

The preflight inventory was taken at `a8745e71230` (pre-A05 C3–C6). Before dispatch:
1. `arg_groups/fields/model.py` — now **EQ_REF** (C5 pulled the A06 field hunk):
   remove from R1, verify-only.
2. `environ.py` — A06 slice shrinks again: A05-C6 added the four keys
   `SGLANG_MTP_ENTRY_FUSED`, `SGLANG_STARTUP_MTP_EMBED_TABLE_CACHE`,
   `SGLANG_OPT_GDN_FRONT_OVERLAP`, `SGLANG_DRAFT_SKIP_VOCAB_WEIGHTS`; do not re-declare.
3. R2 `model_runner.py` gdn-prepare hunk: A05-C3 (`5451e6fd778` chain) has landed, so
   the soft-ordering hold can be re-checked and released.
4. Still absent at HEAD (A06 COPY still owed): `mtp_entry.py`, `fast_topk.py`,
   `flashinfer_pr4266_..._splitk.py`, `configs/pennyroyal/*` (dir missing),
   `scripts/pennyroyal/*`, `tools/build_hot_set.py`, `build_venv_next.sh`,
   `thinkingcap_overlay/*`. `forward_context.py` present but AT_BASE — R2 PORT stands.
5. C4-review carry-over for the A06 card: re-arm the commented `register_cpu_ci` rows
   and open the HOLD-REWORK entries for the two pre-existing CPU loader failures.

## Verdict summary

| Q | Question | Owner decision | Map edit |
|---|---|---|---|
| Q1 | qwen4_exp MTP prefetch | **C02[STARTUP]** (weight_utils+loader+classmethod as one cluster); A06 R5 = COPY mtp_entry + A06-file scope hunks only | rows: qwen4_exp.py, weight_utils.py, loader.py |
| Q2 | qwen3_5 double ownership | **Non-issue**: configs/ (A06) ≠ models/ (A05, landed); R7 unblocked into R4 | row: configs/qwen3_5.py disambiguation |
| Q3 | OEA keys | **Deferred with LOSSY unit**; excluded from A06 environ slice | rows: environ.py, (A10 serve-fast note) |
| Q4 | dense-fp8 / vt imports | dense-fp8 **closed by A05-C5** (model.py verify-only); `_VT_TAU`/vt_policy → **A09**, atomic with vt_policy.py | rows: vt_policy.py, qwen4_exp.py |
| Q5 | Pennyroyal scripts | **A06 COPY (R6)**, inert reference configs; **A10 audits both fractions pre-G1** | rows: both serve-*.sh |

A06 remains **READY to dispatch** at head `7fc644bbf98` with R0–R6 per the preflight
after applying the drift corrections; R7 merges into R4. No A05-C5 or A09 dependency
blocks any A06 row. Independent reviewer should confirm the four hunk-level greps
(classmethod absence, `_VT_TAU` absence, OEA absence, GDN_FRONT_OVERLAP presence)
before the orchestrator marks the card.
