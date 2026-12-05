# U2 test-release manifest schema (design, read-only proposal)

**Status:** design proposal only — no commit, no GPU, no engine traffic.
**Goal:** one YAML record per GPU **test release / bundle** (labelled `BLN-…`), so that a
reboot-amortizing bundle is fully attributable, dual-reviewed PASS/PASS, and reproducible
from the record alone. This implements the binding AGENTS.md rule: *"Batch multiple accepted
commits/families into a labelled GPU test release/bundle … while retaining per-commit,
per-family, and per-kernel attribution in the manifest and evidence."*

Row-level (per-learning) evidence stays in `docs/u2/learnings-u2.tsv`
(design: `reports/U2-patch-learning-schema.md`); the bundle record is the nested lifecycle
object that links commits, families, kernels, runs and reviews together.

## Contents
- [1. Design principles](#1-design-principles)
- [2. Where it lives and how it joins](#2-where-it-lives-and-how-it-joins)
- [3. Record layout](#3-record-layout)
- [4. Field specification](#4-field-specification)
- [5. Validation rules (fail-closed)](#5-validation-rules-fail-closed)
- [6. Lifecycle states](#6-lifecycle-states)
- [7. Gate integration (proposed)](#7-gate-integration-proposed)
- [8. Deliberately excluded](#8-deliberately-excluded)

## 1. Design principles

- **One fact, one home.** The manifest links, it does not restate: family verdicts live in
  `patches/families.yaml`, per-claim measurements in `docs/u2/learnings-u2.tsv`, raw
  measurement identity in `bench/runs/<dir>/benchmark-identity.json`. The manifest owns only
  the *bundle* facts: membership, boot identity, review lifecycle, switch decision.
- **Immutable after `measured`.** Once GPU measurement started, `commits`, `image`,
  `container`, boot fingerprint and microbench shapes are frozen; a rework spawns a new
  `BLN-…` with `supersedes:` pointing back. Never edit a measured manifest in place.
- **Dual PASS/PASS before switch.** Per AGENTS.md, the same immutable bundle is reviewed
  twice (orchestrator `mai-code-2` + independent `local/qwen3.8`); only PASS/PASS permits
  stop-old / boot-newest / measure. Any REWORK ⇒ `HOLD-REWORK`, no boot.
- **Quiet-window proof is recorded, not assumed.** "No agent traffic" during boot and the
  full measurement suite must be evidenced (lock holder, timestamps, monitor snapshot),
  otherwise the record cannot leave `measured`.
- **YAML for nesting, TSV stays for rows.** A bundle is a tree (commits → families → kernels
  → shapes → metrics), so YAML; flat claim rows stay TSV.

## 2. Where it lives and how it joins

```
docs/u2/test-releases/BLN-NNNN.yaml      ← one file per bundle (TEMPLATE.yaml = skeleton)
docs/u2/bundles-u2.yaml                  ← index: id → file, lifecycle state, decision
  │ commits[].sha        ──► git in speedy-sglang (u2/next)        [landing]
  │ commits[].family     ──► patches/families.yaml id (QFN-…)       [family verdict]
  │ kernels[].learning   ──► docs/u2/learnings-u2.tsv id (U2L-…)    [kernel proof rows]
  │ runs / abba.runs     ──► bench/runs/<dir>/benchmark-identity.json [measurement identity]
  │ reviews[]            ──► docs/u2/reviews-*/ records             [review artifacts]
```

Joins are exact-string equality (family id, git SHA, run-dir path, learning id).

## 3. Record layout

Top-level keys, fixed order (see `test-releases/TEMPLATE.yaml`):

| Section | Owns |
|---|---|
| `id`, `title`, `date`, `supersedes` | bundle identity |
| `commits[]` | immutable commit list (sha, family, card, paths) |
| `families[]` | per-family records (hypothesis, status, expected/observed, exactness, next proof) |
| `kernels[]` | per-kernel records (shape/dtype/profile, microbench runs, exactness, CPU gates) |
| `cpu_gates[]` | CPU/unit/import/static gate runs before GPU |
| `engine` / `image` / `container` | engine, image, container identity + boot fingerprint |
| `reviews[]` | the two mandatory reviews + verdict |
| `traffic_quiet` | quiet-window evidence |
| `abba` | ABBA arm design and run dirs |
| `metrics[]` | expected vs observed per planned measurement |
| `decision`, `next_proof`, `decision_by` | bundle verdict |

## 4. Field specification

| Key | Type / format | Required when | Notes |
|---|---|---|---|
| `id` | `BLN-NNNN`, unique, never reused | always | also in `bundles-u2.yaml` index |
| `title` | short label | always | e.g. `u2-bundle-1: fp4-local + nvfp4-kv` |
| `supersedes` | `BLN-…` or `N/A` | rework of a failed bundle | forward link only |
| `commits[].sha` | 7–40 hex | always | `git cat-file -e` must succeed on engine repo |
| `commits[].family` | `QFN-…` | always | must exist in `patches/families.yaml` with status `ACCEPT` (bundle rule: only accepted commits are batched) |
| `commits[].card` | card id | always | must exist in `tasks.md`/`status.md` |
| `commits[].paths` | explicit path list | always | matches `log/actions.log` provenance record |
| `families[].hypothesis` | sentence | always | mirrored verbatim from the register (link check, not paraphrase) |
| `families[].expected` / `observed` | `metric=num[unit];…` | before/after measurement | same metric names both sides; `observed` `PENDING` until measured |
| `families[].exactness` | `bitwise` \| `tolerance:<spec>` \| `n/a` | numerics-affecting commits | tolerance spec names oracle + bound (e.g. `rtol=2e-2 vs stock fp8`) |
| `families[].next_proof` | cheapest concrete test | status `HOLD-REWORK` | mirrors family-gate HOLD rule |
| `kernels[].shape_dtype_profile` | `K=V;…` pairs (`M=16/512/8192;bfloat16;prefill`) | kernel records | the exact shape set benchmarked |
| `kernels[].cpu_gates` | pytest node ids | always | unit/import/static proof of the kernel record before GPU |
| `kernels[].microbench_runs` | `bench/runs/<dir>` list | always | per-kernel microbenchmark evidence before integration |
| `cpu_gates[]` | gate name + command + result | always | at minimum: unit tests, import smoke, `git diff --check`, `family_gate.py check`, static/lint |
| `engine.source_repo` + `engine.sha` | repo path + SHA | always | the SHA the container actually mounts; identical to `commits[]` head |
| `image.id` / `image.digest` | docker image id / `sha256:…` | always | e.g. `13a05020f335` |
| `container.name` | string | always | `speedy-prod` is the historical single-GPU container |
| `container.port` | integer | always | `30000` only (AGENTS.md binding) |
| `engine.boot_fingerprint` | argv+env hash or serialized argv/env | measured bundles | distinguishes same-SHA different-launch runs |
| `reviews[]` | `{reviewer, model, verdict PASS\|REWORK, date, record}` | always | exactly 2 entries before boot: orchestrator + `local/qwen3.8`; both `PASS`; executor may not review |
| `traffic_quiet.lock` | GPU lock holder/path | before boot | who held the lock, when acquired |
| `traffic_quiet.agent_sessions_stopped` | bool + timestamp list | before boot | evidence all subagent/agent traffic was stopped |
| `traffic_quiet.monitor_snapshot` | `bench/runs/…` or `docs/u2/reports/U2-live-monitor-current.tsv` row | during suite | snapshot showing no concurrent traffic while measuring |
| `abba` | `{control_sha, candidate_sha, arms: [A,B,B,A], concurrencies, runs[]}` | numerics/perf decisions | ≥1 full ABBA per headline metric; run dirs per arm |
| `metrics[]` | `{metric, arm, expected, observed, delta, verdict, run}` | always | `expected` fixed pre-boot; `observed` only from recorded run dirs |
| `decision` | `PASS-DEPLOY` \| `HOLD-REWORK` \| `ROLLBACK` | always | see §6 |
| `next_proof` | concrete cheapest test | `HOLD-REWORK`/`ROLLBACK` | what would promote a successor bundle |
| `decision_by` | `<model-or-person> YYYY-MM-DD` | always | judge = orchestrator, with evidence links |

## 5. Validation rules (fail-closed)

Any violation is a gate error (exit 1), not a warning — same posture as
`scripts/family_gate.py`.

- **V1 identity:** `id` matches `BLN-[0-9]{4}` and is unique across
  `test-releases/` and the `bundles-u2.yaml` index; index and file agree on
  `title`/`decision`.
- **V2 immutability:** a bundle whose `decision` ≠ `draft` may not have its
  `commits`, `engine`, `image`, `container`, `cpu_gates` or `kernels[].shape_dtype_profile`
  edited (diff check against the last committed version); rework = new `BLN-…` +
  `supersedes`.
- **V3 commit join:** every `commits[].sha` resolves in the engine repo, is an ancestor of
  `engine.sha`, and its `family` exists in `patches/families.yaml` with status `ACCEPT`;
  every `ACCEPT` family head scheduled for this bundle appears in `commits[]`
  (no silent exclusion — exclusions need a `DEFER` note naming the successor bundle).
- **V4 CPU gates first:** every `cpu_gates[]` entry has `result: pass` with a
  non-`NONE` run/log reference; `PASS-DEPLOY` is illegal while any gate is
  `pending`/`fail`.
- **V5 dual review:** exactly 2 review entries before any `observed` metrics or boot:
  reviewers are `mai-code-2` (orchestrator) **and** `local/qwen3.8` on the *same* bundle
  content hash; both `PASS`; no reviewer is the executor of any member commit.
- **V6 quiet window:** before boot evidence — `traffic_quiet.lock` names an existing GPU
  lock acquisition, `agent_sessions_stopped=true` with timestamps preceding the first
  `engine.boot_ts`, and a monitor snapshot within the suite window shows no foreign
  traffic.
- **V7 engine identity:** `engine.sha` equals the tip of `commits[]`; each measurement run
  dir contains `benchmark-identity.json` with `engine.source_repo.sha` matching
  `engine.sha` (same rule `family_gate.py` enforces for `ACCEPT`); container name and
  port are the single-GPU canonical values (`speedy-prod`, `30000`); image
  `digest` matches `image.id`.
- **V8 metrics:** for every `metrics[]` row `observed ≠ PENDING` at `PASS-DEPLOY`;
  metric names match `families[].expected`; `delta` recomputes from `expected`/`observed`;
  at least one complete ABBA (arms `A,B,B,A`, ≥2 runs per arm, same SHA both arms except the
  candidate hunk) covers every headline metric used for an `ACCEPT`-supporting claim.
- **V9 decision gates:**
  - `PASS-DEPLOY`: V1–V8 all pass, every family record has `observed` + `exactness`,
    no metric verdict `regression` unresolved;
  - `HOLD-REWORK`: `next_proof` non-empty; slow/neutral/OOM alone is legal here —
    never a `DROP` reason;
  - `ROLLBACK`: names the reverted `BLN-…`/commit and the regression run dirs.
- **V10 hygiene:** no secrets patterns, no `/tmp`-only evidence (all run dirs committed),
  no free-text numbers that lack a run-dir link, YAML parses, keys present in §3 order.

## 6. Lifecycle states

```
draft ──(CPU gates pass + commit list frozen)──► reviewed
reviewed ──(2× PASS on same content hash)───────► cleared      ← only state allowed to boot
cleared ──(quiet window + boot + full suite)─────► measured
measured ──► PASS-DEPLOY | HOLD-REWORK | ROLLBACK (terminal for this BLN id)
any ──(rework)──► successor BLN with supersedes: this
```

`REWORK` on either review returns `reviewed` → `draft` (fixed content = new content hash,
both reviews rerun). A boot attempted outside `cleared` is a gate incident, not a state.

## 7. Gate integration (proposed)

- `scripts/family_gate.py` subcommand `bundle-check <file|all>`: runs V1–V10 (reuses
  `load()`, `git()`, and the benchmark-identity code).
- `tools/bench-run.sh --expect-sha` already refuses identity mismatch; extend it to warn
  when no `BLN-…` manifest lists the engine SHA (unbundled GPU runs become visible).
- `tools/dispatch.py`: a card may only turn `done` when its commit is listed in a bundle
  that reached at least `reviewed`.
- Index `bundles-u2.yaml` regenerated from the per-file records; hand edits fail V1.

## 8. Deliberately excluded

- No raw logs, traces or per-request data (they stay in `bench/runs/<dir>/`).
- No family verdicts (register is law) and no learning rows (TSV is law); the manifest
  links both by id.
- No secrets, env dumps with keys, or command lines containing credentials (boot
  fingerprint stores argv with redacted values).
- No multi-GPU / multi-container fields — single-GPU, single-engine-on-30000 is the
  current binding constraint; adding columns before the hardware exists creates dead fields.
