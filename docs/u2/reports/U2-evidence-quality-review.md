# U2 evidence-quality review — are test/bench/boot/patch findings learnable?

- Reviewer: local/qwen3.8 subagent (read-only audit; no GPU, no engine, no code changes, uncommitted by design)
- Date: 2026-12-05
- Audited artifacts: `docs/u2/tasks.md`, `plan.md`, `status.md`, `runbook-orchestrator.md`, `reports/*`
  (A00–A13, preflights, progress/plan/review variants), `delta-u2.tsv`, `families-u2.tsv`,
  `patches/families.yaml` + `scripts/family_gate.py` contract, `bench/runs/*/benchmark-identity.json`,
  `docs/reviews-2026-12-04/dropped-ideas.md`, `docs/reviews-2026-12-05/*`
- Verdict in one line: **the pipeline is excellent at *traceability* (who/what/which SHA) and weak at
  *attribution* (why a hunk was taken or rejected, what a patch was expected to change, what was learned
  from a failure) — the durable layer is prose, not a queryable ledger, and the highest-value findings
  currently live outside Git or in report sentences that nothing later reads.**

## Contents
- 1. What the workflow records well
- 2. Where evidence is useful for learning and patch attribution
- 3. Where knowledge is lost today (concrete, with examples)
- 4. Proposed compact patch-lesson schema
- 5. Minimal adoption steps (no executable-code changes required)
- 6. Priority

## 1. What the workflow records well

| Layer | Artifact | Strength |
|---|---|---|
| Commit identity | `Family:` + `Source:` trailers, one-feature-per-commit, `u2/wip` push-per-commit | Every engine change is attributable to a card and a REF source; rework history survives peer pushes |
| Row-level port plan | `families-u2.tsv` (disposition/family/unit/tests) | COPY/PORT/ALREADY/DEFER per path; runbook §3 re-verifies COPY against REF bytes |
| Card state | `status.md` + §5 report template | Start/end SHA, gate commands with exact invocations, GPU-pending node IDs, memory hotspots, open questions |
| Review trail | Opus rulings inside `U2-A03.md`/`U2-A04.md`, independent scope reviews | Failure reasons are written *into the card report*, not only in chat — genuinely reusable |
| Measurement identity | `benchmark-identity.json` v1 (engine SHA, dirty count, image digest, effective flags) | ABBA numbers are trustworthy and re-checkable; `--expect-sha` gate prevents stale-engine labels |
| Anti-drop discipline | `families.yaml` hypothesis + next_proof, `HOLD-REWORK`, `dropped-ideas.md` with WRONGLY-DROPPED audit and strong/medium/weak labels | The single best *learning* artifact in the tree — but it is one curated document, not a per-patch habit |

The A04 report is the model case: a broad CPU run of "32 tests, 7 skipped, 1 failure, 5 errors" is
explicitly **not labelled green**, the failures are attributed to not-yet-ported dependencies, and the
REF `QSA_VARIANT_TOKENWISE` source defect is recorded with a re-enable condition. That is exactly the
kind of finding that must outlive the card.

## 2. Where evidence is currently usable for attribution

- **"Which commit changed this file?"** — answered by `git log -- Family:`/`Source:` and `families-u2.tsv`. Works.
- **"Was this test result real?"** — answered by identity JSON + `--expect-sha` + dirty counts. Works for GPU benches.
- **"What is still owed per family?"** — answered by `families.yaml` hypothesis/next_proof per *family*.
- **"Why was this REF hunk *not* taken?"** — answered **only in free prose** inside one of several report
  files for the card (e.g. A05's Taken / Kept-from-A00 / Excluded lists, A04's row audit). No tool reads
  these; the next card that touches the same file re-derives the answer from scratch (this is exactly how
  U1 lost the Cake workspace-owner insight, see D1 in `dropped-ideas.md`).
- **"Which measured delta belongs to which hypothesis?"** — **not answered anywhere.** Identity JSON has
  no card/family/hypothesis field; labels are hand-made strings (`u2-<card>-<arm>-r<N>`) and the G2 ABBA
  is whole-stack. The link hypothesis→expected-metric-delta→observed-delta exists only in the
  `dropped-ideas.md` retroactive reconstruction.

## 3. Where knowledge is lost today

1. **Boot-failure root causes live outside Git.** Runbook §5.2 keeps server logs and `podman inspect`
   state in `/srv/llm-cache/speedy/u2-logs/` (currently empty/dir absent); the actual diagnosis survives
   only as a one-line `status.md` Note and inside the fix-card dispatch prompt. A11 (`boot.tsv`, phase
   marks) is still `todo`, so no boot ever produced a committed structured timing/failure record. A cache
   wipe erases the entire boot-failure corpus — the class of knowledge that caused the U1 no-log boot
   mystery (protected-fix guess in tasks.md §2).
2. **Hunk-level take/reject decisions are prose-only and unindexed.** A05 lists ~20 excluded symbols by
   name with no hunk reference and no owner card for each; A03's blocker triage (which leftover hunks go
   to A05/A06/A07/C02) exists because Opus wrote it, not because the schema demanded it. Nothing checks
   that "every REF hunk has an owner" except manual re-reads (A03b card exists precisely to mop up
   unowned hunks).
3. **GPU-pending node IDs are per-report and never aggregated.** A03, A04, A05 each list GPU-pending
   tests; G1's gate ("smoke + boot.tsv") has no checklist consumer, so a pending item can silently vanish
   and later a boot problem gets misattributed to the wrong family.
4. **Known-red CPU results have no ledger with an expected-fix owner.** A04's honest "not green" run
   names categories ("not-yet-ported backend dependencies") but no named test→card mapping; nobody owns
   making those specific tests green, and nobody re-runs them as a set to see the set shrink.
5. **Confidence is unlabelled outside the one review doc.** `dropped-ideas.md` invented strong/medium/weak
   — the right idea — but card reports, families.yaml rows and status notes carry no confidence field, so
   a static-only grep claim reads the same as a measured ABBA claim.
6. **Review verdicts are unstructured.** "Opus signs", "Opus hunk audit", "independent review" appear as
   report sentences; `dispatch.py` gates `done` on review PASS, but there is no per-review record
   (reviewer, model, scope, PASS/FAIL, findings list) that a later audit can query — the 2026-12-04
   "review before done" gate leaves no artifact behind beyond the state transition.
7. **Report sprawl without an index.** One card can own up to six files (`U2-A03`, `-A03b`,
   `-A03-remaining-plan`, `-A03-scope-review`, `-A03b-final`, …); `status.md` links exactly one. A
   newcomer (or a model with a fresh context) cannot tell which file is truth and which is superseded.
8. **Open questions are collected but never aggregated.** Every report has an "Open questions" section;
   there is no owner list, so items like "RND PLE side-stream hooks deferred" (A05) depend on someone
   remembering to re-read the old report.

Net effect: the **commit trail and the bench identity make attribution *possible*, but only for someone
who already knows where to dig**. For "learning" (using yesterday's failure to price tomorrow's card),
the workflow currently relies on heroic individuals re-reading prose — the same failure mode that
produced the nineteen WRONGLY-DROPPED entries in the 2026-12-04 audit.

## 4. Proposed compact patch-lesson schema

One row per patch-level fact worth reusing: every ACCEPT commit, every rejected hunk with a reason, every
boot/OOM/fallback failure, every measured delta that changes a family decision. Keep it as ONE append-only
file, `docs/u2/lessons.jsonl` (one JSON object per line, landed via `u2-notes-commit.sh`), so it is
diffable, greppable and later loadable by `family_gate.py` without parsing prose.

| Field | Meaning | Example (A04 tokenwise) |
|---|---|---|
| `id` | `L-<seq>` stable key, cited from reports/status | `L-014` |
| `card` / `owner` | producing card; responsible card if finding hands off work | `A04` / `A04` |
| `family` | `QFN-U2-*` id (join key to `families.yaml`) | `QFN-U2-QSA-KV` |
| `commit` | landing SHA on `u2/wip` (or `n/a` for reject-only rows) | `n/a` |
| `source` | REF/donor SHA + **hunk locator** `path @@ symbol/hunk-header` | `0bacb36 …:dsa_indexer.py @@ QSA_VARIANT_TOKENWISE` |
| `hypothesis` | what this patch was expected to make true (one sentence) | "tokenwise QSA variant works on U2" |
| `test` | node ID + outcome (`pass/fail/skip/gpu-pending`), or `no test possible + reason` | `import fails: symbol missing in config.py` |
| `metric_delta` | arm, method, value, CV/CI, `run_id` of the identity JSON, or `unmeasured` | `unmeasured` |
| `failure_mode` | taxonomy code (§4a), empty if none | `source_defect` |
| `decision` | `taken` / `rejected` / `deferred:<owner card>` / `hold-rework` | `rejected` |
| `confidence` | `strong` (ABBA+identity or exactness proof) / `medium` (controlled screen) / `weak` (static-only, confounded) — reuse the dropped-ideas.md definitions | `medium` (static proof of defect) |
| `next_proof` | cheapest experiment that would change the conclusion | "repair source contract upstream, then re-enable behind flag" |
| `links` | report file, run dir, related lesson ids | `reports/U2-A04.md`, `L-006` |

Rules that make it durable, not just a form:
- **A card cannot reach `ACCEPT` without lesson rows for (a) every REF hunk it *rejected* and (b) every
  `HOLD-REWORK`/failure it touched.** Pure mechanical COPY rows need no row.
- Every `GPU-pending` node ID and every "not green" test from a report becomes a `test` lesson with
  `decision: deferred:<G-card>` — this turns items 3 and 4 of §3 into a queryable queue:
  `jq 'select(.test.outcome=="gpu-pending")' lessons.jsonl` is the G1 checklist.
- `metric_delta` always names a `run_id` or says `unmeasured`, so a future "why did we keep this?" query
  never has to trust a label.
- `families.yaml` stays the family-level judge gate; the ledger is the patch-level evidence those rows
  cite (`evidence: docs/u2/lessons.jsonl#L-014` style), mirroring the existing
  `evidence: docs/reviews-2026-12-04/dropped-ideas.md#D5` convention.

### 4a. Failure-mode taxonomy (initial codes, grow as needed)
`boot_fail`, `boot_timeout`, `oom_alloc`, `silent_fallback` (stock path taken instead of the family path —
the U1 SM120 lesson), `missing_producer` (consumer ported before producer, the A04-test move),
`source_defect` (REF itself broken, the tokenwise case), `test_contract_mismatch`, `abi_mismatch`
(the A08 class), `env_limitation` (pytest missing in image, numpy on host), `neutral_perf`,
`regression`, `flaky`, `accounting` (memacct/ledger drift). Codes, not prose, so `grep` finds all
prior `silent_fallback` lessons before the next kernel card is priced.

## 5. Adoption steps (all documentation/process; no executable code touched here)

1. **Template:** extend tasks.md §5 with two blocks — "Decisions (rejected/deferred hunks:
   `path @@ hunk → reason → owner`)" and "Lessons: `L-…` ids added this card". Cheap, binds executors.
2. **Ledger:** create `docs/u2/lessons.jsonl` seeded from the findings this review found already written
   down but stranded: A03 pytest-image issue, A04 tokenwise defect + not-green suite, A05 excluded-symbol
   list and A00-divergence review item, A13 non-fast-forward gate finding, the two Opus ownership rulings.
3. **Aggregation files:** `docs/u2/gpu-pending.tsv` (card, family, node id, G-card owner) and a
   per-card canonical-report line in `status.md` (the other report files get a one-line
   `superseded-by:` banner instead of deletion).
4. **Bench linkage (recommendation only, when the owner permits a bench-run change):** pass
   `--family QFN-U2-*` / `--hypothesis L-…` into `benchmark-identity.json` as two extra strings, so an
   ABBA can be attributed to a hypothesis without archaeology. Until then, put the lesson id in the label.
5. **Boot records:** when A11 lands, commit `boot.tsv` + last-200-lines *distillation* (failure_mode code
   + diagnosis) per boot into `docs/u2/boot-log.md`; raw logs may stay in `/srv/llm-cache` but the
   conclusion must be in Git — the log is reproducible context, the lesson is not.

## 6. Priority

Highest value per effort, in order: (1) the lessons ledger seeded from stranded findings — it directly
prevents the WRONGLY-DROPPED pattern this project has already paid for once; (2) rejected-hunk decision
lists in the card template; (3) GPU-pending aggregation feeding G1; (4) bench identity linkage; (5) A11
already covers boot if executed with the commit-the-conclusion rule. None requires GPU time, and all
five are documentation changes consistent with the current gates.
