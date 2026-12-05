# U2 local work queue — subagent deliverables, writers, landings, next parallel tasks

- Author/model: subagent, `local/qwen3.8` (OpenCode), read-only inspection, 2026-12-05 ~15:50 CET.
- Scope: audit live subagent deliverables + U2 status; **no engine edits, no GPU, no port 30000 traffic, no commit** (this file lands untracked for the orchestrator via `tools/u2-notes-commit.sh`).
- Pinned identities: notes `origin/main` = `acbfc40` (local checkout `4ca310f`, **59 commits behind**, so local `docs/u2/` shows as untracked — landing is orchestrator-owned); engine worktree `/srv/community-repos/speedy-wt/U2` branch `u2/wip` = `0e434486a6d` clean (C3 at 15:33:58+01); `u2/next` absent (pre-G4, as expected); live engine = T1 control `071fe46a3c5` on :30000 (`speedy-prod`, started 13:31:19Z).

## Contents
- 1. Deliverable completion matrix
- 2. Active writers and write locks
- 3. Notes ready to land
- 4. Next maximum useful parallel local-only tasks
- 5. New AGENTS.md rules binding this queue
- 6. Overlap control and stop conditions

## 1. Deliverable completion matrix

| Artifact (`docs/u2/reports/`) | State | Evidence |
|---|---|---|
| U2-A00/A01/A02/A03*/A04/A13 | **complete + on origin** | status.md rows ACCEPT; origin copies match local except A04 (see §3) |
| U2-A04.md | **local newer than origin** | local = final CPU-candidate text at `0e21d33605c` (16 commits, matches ACCEPT row); origin copy is an older "paused @ `aeee62eb4d4`" variant — stale clobber, re-land local version |
| U2-A05.md | **in flight, local newest** | C1 `3be2a632e73` + C2 `a8745e71230` + C3 `0e434486a6d` landed/pushed; local report adds C2+C3 sections not yet on origin; **C4 (GDN backends/mamba) and C5 (model paths + dense-FP8) outstanding** per U2-A05-execution-plan.md |
| U2-A05-C2-review.md | complete, **local-only** | verdict PASS; two notes-repo corrections; addendum flags `families-u2.tsv` re-tag overdue "before C3 enters review" |
| U2-A06/A07/A09/A10/A11/C01-parallel-preflight.md | **complete read-only preflights**; A06+A10 already on origin, A07/A09/A11/C01 local-only | each verified refs/hunk ownership, no engine writes; A06 marked executor-ready, C01 verdict "not startable today" |
| U2-A08-preflight.md + U2-A08-opus-design.md | complete + on origin | A08 card input done |
| U2-evidence-quality-review.md, U2-local-throughput-audit.md, U2-observability-monitor-plan.md, U2-patch-learning-schema.md, U2-grafana-visual-review.md, U2-local-dispatch-capacity-plan.md | complete + on origin | design/audit reports; grafana = FAIL-CLOSED (stack crash loop, missing mounted config worktree) |
| U2-live-monitor-current.tsv | **live, machine-written** | `bash /tmp/opencode/u2-live-monitor.sh` (pid 3429807) appends every ~31 s; latest 14:50:05Z: health 200, running 7, **queue 20**, gen_tps 388, `observability_down(prom=000000,grafana=000000,loki=000000)`; **all mamba_* columns empty** |

Cards still with **no preflight at all**: A12 (protected-fixes check — G1 gate), C02–C06 (HiCache/NIXL family — now elevated by the tiered-cache owner decision, see §5).

## 2. Active writers and write locks

- **Engine tree `u2/wip`: clean, no active writer.** A05 executor stopped exactly at the planned C3 boundary ("stop after C3 as requested"); worktree has 0 dirty paths. A05 status.md row is still `running` → truthfully `awaiting_review` per the dispatch gate; C1/C3 independent reviews missing (only C2 has PASS).
- **Notes tree:** orchestrator push flow is live (push-gate entries 14:39/14:41/14:42Z; origin tip `acbfc40` = A06 preflight). Recent agent edits (15:35–15:50) touched `plan.md`, `runbook-orchestrator.md`, `test-release-manifest.schema.md`, `test-releases/TEMPLATE.yaml`, A06/A07 preflights, patch-learning-schema, dispatch-capacity-plan — several are **hot files right now**; do not assign agents to edit them (§6).
- **Monitor writer:** `u2-live-monitor.sh` continuously owns the tsv — no human/agent should write that file.
- ~12 `local/qwen3.8` opencode sessions run in tmux `luni` (primary/secondary, 6 panes each) + the orchestrator (cwd = this notes repo). Per the new dispatch rule (AGENTS.md diff today), the **engine queue (5→20 sustained, 14:40→14:50Z) means no new agent MODEL work may be dispatched**; accepted work drains.

## 3. Notes ready to land (orchestrator, `tools/u2-notes-commit.sh`; pull origin first)

1. `U2-A05-C2-review.md` (new) — review evidence; unblocks nothing until A05 completes, but must not be lost.
2. `U2-A05.md` (content update) — C2 + C3 landing sections over origin's C1-only copy.
3. `U2-A04.md` (content restore) — local final-CPU-candidate version is correct for the ACCEPT row; origin copy is the stale `aeee62eb4d4` "paused" variant.
4. `U2-A07-parallel-preflight.md`, `U2-A09-parallel-preflight.md`, `U2-A11-parallel-preflight.md`, `U2-C01-parallel-preflight.md` (new) — executor-ready inputs.
5. `U2-patch-learning-schema.md`, `U2-local-dispatch-capacity-plan.md`, `U2-grafana-visual-review.md` — verify latest local revisions (15:43–15:49) vs origin (they exist on origin; local mtimes are later → re-land if diffed).
6. status.md sync (orchestrator-only edit): A05 note → "C1–C3 landed @ `0e434486a6d`; C4/C5 outstanding; C2 review PASS; C1/C3 reviews missing"; add preflight-complete markers for A06/A07/A09/A10/A11/C01.
7. Do **not** land `U2-live-monitor-current.tsv` snapshots beyond the current one (regenerated each run; runtime junk belongs to `/srv/llm-cache/speedy/u2-monitor/` per the observability plan).

## 4. Next maximum useful parallel local-only tasks

All CPU/read-only; no engine traffic; disjoint file ownership (W = single-writer exclusive):

| # | Task | Type / writes | Why now |
|---|---|---|---|
| P1 | **Observability stack repair**: restore the missing mounted config worktree and restart prom/grafana/loki; verify :9090/:3000/:3100 answer; populate `mamba_*` columns in the monitor scrape | host services only (W: monitor script + config, NOT engine) | FAIL-CLOSED today; without mamba metrics the new dispatch-cap rule (`mamba_available<=3 && mamba_usage>=0.8`) is unevaluable and the tiered-cache evidence (§5) cannot be retained |
| P2 | **A05 C1 independent review** (read-only, `u2/wip` blobs at `3be2a632e73`) | read-only; new report file `U2-A05-C1-review.md` | gate requires independent review before ACCEPT; only C2 has PASS |
| P3 | **families-u2.tsv re-tag audit** (single writer; W: families-u2.tsv) | fix per C2-review addendum (hc COPY-test re-tags) + confirm the 40 A05 rows against landed C1–C3 | explicitly "overdue — land before C3 enters review" |
| P4 | **A05 C3 independent review** — only AFTER P3 lands (addendum rule) | read-only; new report file `U2-A05-C3-review.md` | second reviewer for the PASS/PASS bundle gate |
| P5 | **A05 C4/C5 preflight** (read-only; new report file) | prep so the A05 executor resumes instantly post-review | C4/C5 are the last A05 blockers on the whole DAG |
| P6 | **A12 preflight** (read-only; new report file) | only G1-gate card without any prep input | G1 needs A08+A11+A12+C01 |
| P7 | **C02–C06 (HiCache/NIXL tiering) preflight** (read-only; new report file each) | now first-class per the tiered reuse-cache owner decision (§5) | the serving goal changed today; nobody has preflighted the tier cards |
| P8 | **Lessons ledger seed** (evidence-quality review priority 1): create `docs/u2/lessons.tsv` + backfill stranded findings (WRONGLY-DROPPED examples, C1 dropped-import lesson, grafana prerequisite failure) | new file only (W: lessons.tsv) | highest value/effort per that review; zero overlap |
| P9 | **GPU-pending aggregation for G1** (priority 3): collect every "GPU-pending" node id from A03–A11 reports into one new checklist file | new file only | feeds G1 suite; avoids per-report archaeology |
| P10 | **`bench-run.sh` idle-guard** implementation (mechanical stop-condition 2 from the throughput audit) | tools code only (W: tools/bench-run.sh) | turns a procedural rule into a gate; cheap |

Not queued deliberately: A05 C4/C5 **implementation** (single engine writer, must wait for C1/C3 review PASS + orchestrator go-ahead); A06 implementation (DAG: needs A05 ACCEPT); anything touching :30000 request traffic (queue 20 > 2 ⇒ new dispatch refused by rule); edits to hot files (`plan.md`, `runbook-orchestrator.md`, `test-release-manifest.schema.md`, `test-releases/TEMPLATE.yaml`, A06/A07 preflight, patch-learning-schema, dispatch-capacity-plan, live tsv).

Parallelism sanity: P1–P2, P5–P10 are mutually disjoint (read-only or new files); P3 is the only shared-file writer and P4 serializes behind it. Local Qwen is free; keep accepted sessions running through normal queueing, but **no new engine model requests** until the live tsv shows `queue <= 2` sustained.

## 5. New AGENTS.md rules binding this queue (owner diffs 2026-12-05, binding)

1. **Dispatch caps:** no new model work while `num_queue_reqs > 2` sustained or `mamba_available <= 3` with `mamba_usage >= 0.8`; every active request must be a distinct non-duplicate task. Today's tsv (queue 5→20, mamba columns empty) ⇒ agent traffic is over the cap AND unverifiable → P1 is the enabling task.
2. **Tiered reuse cache is the serving goal:** device VRAM tier 1, host RAM/HiCache tier 2, SSD/NIXL tier 3; continuation admission strictly deepest-prefix-first (device → host → storage → uncached); **no age-based fairness override**; uncached waits behind reusable-cache work. This promotes C02–C06 (HiCache/NIXL) from backlog to core (P7) and makes cache-hit/TTFT/recompute/Mamba-eviction/tier-ratio evidence a G2-grade requirement for the next test release.
3. Consequence: current T1 control (`071fe46`) has no working hybrid radix + HiCache tier → its queue numbers are pressure evidence, not capacity proof; do not cite them for agent-throughput claims.

## 6. Overlap control and stop conditions

- One shared-tree writer per file; the table in §4 assigns exclusive ownership. Reviews read committed blobs via `git show`/`cat-file`, never the working tree (C2-review precedent: executor landed mid-review).
- Engine landing = commit SHA on the ref (`git rev-parse --short HEAD` + path list), never "kein Push".
- Before any boot/bench: stop all agent traffic, drain to `queue == 0`, take the GPU lock — the PASS/PASS bundle gate still applies. The live monitor (P1-fixed) must gate this mechanically, not by hand.
- Escalation: A05 review deadlock or C4/C5 import-closure surprise → mai-code-2 diagnosis; Opus only for the NEEDS-OPUS DEFER rows (`hc_combine_fused_triton`, `hc_fused_triton`) if they re-enter scope.
