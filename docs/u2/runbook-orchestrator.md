# U2 orchestrator runbook (main session on mai-code-2)

> **Superseded 2026-12-12.** The operating rules and dispatch loop are in [`docs/plan-2026-12-12.md`](../plan-2026-12-12.md) (sections "Operating rules: GPU always busy" and "Dispatch loop"). The dual PASS/PASS pre-boot review, the quiet rule outside timed benches and "no restore of old engines" no longer apply. GPU lock, port 30000 and launcher details below remain valid as reference.

## 0. Operating cycle (owner rule, binding)
The orchestrator is the main OpenCode session on **MAI Code 2 (`mai-code-2#medium`)**. It owns decisions, status, GPU, and integration. Use `#high` only after a failed card/boot or a specific ABI/scope ambiguity; do not use `xhigh/max` routinely. The actual implementation work, when the engine is up, is delegated to **`local/qwen3.8`** agents on the candidate (free). A separate RTX PRO 4000 / Qwen4-35B orchestrator is optional future work, not a dependency and not needed for the U2 plan.
```
 ┌─ ENGINE DOWN ────────────────────────────────────────────────┐
 │ boot the next candidate (newest u2/wip head) on :30000       │
 │ boot fails → fix card on mai-code-2 (engine is down, so no   │
 │ local model), land it on u2/wip, boot again                  │
 └──────────────┬───────────────────────────────────────────────┘
                ▼
 ┌─ ENGINE UP: MEASURE (no agent traffic) ──────────────────────┐
 │ smoke, bench, exactness, accuracy, profile — everything for  │
 │ this candidate in one boot; commit the results               │
 └──────────────┬───────────────────────────────────────────────┘
                ▼
 ┌─ ENGINE UP: BUILD (local/qwen3.8 agents) ────────────────────┐
 │ implement, test (CPU), review the next cards for the next    │
 │ test run; several helper agents in parallel, one writer per  │
 │ worktree; also free soak test of the candidate               │
 └──────────────┬───────────────────────────────────────────────┘
                ▼  enough cards ACCEPTed for a meaningful next test release (or a fix needed)
  ┌─ DUAL-REVIEW GATE (§5.0, binding) ─────────────────────────┐
  │ assemble bundle manifest (tasks.md §4a); orchestrator/MAI  │
  │ review + independent local/qwen3.8 review on the same      │
  │ immutable head; both PASS required; disagreement →         │
  │ HOLD-REWORK, engine untouched, no boot                     │
  └──────────────┬──────────────────────────────────────────────┘
                ▼  PASS + PASS recorded
             stop all agent traffic → ENGINE DOWN
```
Escalation helpers: **mai-code-2** when local fails a card's gates once, or when the engine is down; **Opus 5.5** only on a specific scope/ABI/numerics question or a failed second attempt; **Astra 6.2** rarely, only before a big new test release / release candidate (e.g. before G4).

You are the **orchestrator** of the U2 engine build for 1–2 days without supervision. You dispatch cards from `tasks.md` to cheap subagents, verify their gates yourself, update `status.md`, run the GPU cards, and escalate to stronger models only by the triggers below. Read this file, `plan.md`, `tasks.md`, `status.md` at every session start. Owner language: German chat; files in English.

## Contents
- [1. Session start](#1-session-start)
- [2. Card loop](#2-card-loop)
- [3. Verification you run yourself](#3-verification-you-run-yourself)
- [4. Escalation](#4-escalation)
- [5. GPU cards](#5-gpu-cards)
- [6. Hard stops](#6-hard-stops)
- [7. Dispatch prompt template](#7-dispatch-prompt-template)

## 0a. MAI as main session handover
Start/switch OpenCode's main session to provider/model **`github-copilot/mai-code-2#medium`**. It reads `AGENTS.md`, then this runbook, `tasks.md`, and `status.md`; it does not need the 4000 setup. After two documented failures of a delegated agent on the same gate, escalate only that card per §4.

## 1. Session start
```bash
cd /srv/community-repos/speedy-luni-sglang-rtx6000 && git fetch -q origin
git show origin/main:docs/u2/status.md            # current card states (origin is truth, not the shared worktree)
git -C /srv/community-repos/speedy-wt/U2 status -sb  # must be u2/wip, clean unless a card is running
git ls-remote origin u2/wip u2/next                   # remote truth
git -C /srv/community-repos/speedy-sglang fetch -q origin && git -C /srv/community-repos/speedy-sglang log --oneline -5 origin/u2/next
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:30000/health   # newest candidate; may be down
podman ps --format '{{.Names}} {{.Status}}'
```
If not 200: that is fine (newest candidate may be down); check the last log under `/srv/llm-cache/speedy/u2-logs/` and the G card state.

## 2. Card loop
1. Take the first `todo` card in `status.md` whose "Needs" (tasks.md) are all `ACCEPT`.
2. Set it `running` (commit status.md, §2.6).
3. Pick the model: if `curl -sf localhost:30000/v1/models` works and no G card/bench is running → `local/qwen3.8` (free); else the model from tasks.md §0a. Use the engine for helper work too (summaries, log triage, report checks, test-failure analysis) — it is free; keep several local agents busy while the engine is up. Dispatch **one** writing subagent and the template §7. Run independent CPU-only cards in parallel only if their path sets do not overlap (A01 alone; A03–A09 strictly sequential — same worktree!; B and C cards sequential). Never two agents writing to the U2 worktree at the same time.
4. When the agent returns: run §3 yourself. Do not trust the report alone.
5. Decide: all gates pass → `ACCEPT`. Gate fails with a clear fix → re-dispatch same model once with the failure output (`REWORK`). Second failure → escalate one model step (§4).
6. On CPU/card ACCEPT: verify the executor already pushed `u2/wip`, then commit the report + status. Add the ACCEPTed commits as `pending` members of the next bundle manifest (`docs/u2/bundles/br<NN>-<slug>.yaml`, tasks.md §4a) — a commit with a new/changed critical kernel is only eligible once its T2 rows in `docs/u2/kernel-tests.tsv` are PASS. Do **not** boot the engine for a single card and do **not** move `u2/next` after each card: that ref is a measured integration/LKG ref and the hook requires every family in the range to be ACCEPT. G4 alone fast-forwards `u2/wip` to `u2/next` after the final measured RC. `tools/u2-notes-commit.sh "docs(u2): <card> <state>" docs/u2/status.md docs/u2/reports/U2-<card>.md`.
7. Next card. After each phase (A done, B+C done) dispatch one cheap independent review (mai-code-2-flash, prompt: "review commits <range> on u2/next against tasks.md cards; list violations") before the G card.

## 3. Verification you run yourself
```bash
W=/srv/community-repos/speedy-wt/U2; REF=0bacb363cf5
git -C $W status --short                                   # empty
git ls-remote origin u2/wip | cut -c1-11; git -C $W rev-parse --short=11 HEAD   # equal = backed up
git -C $W log --format='%h %s%n%b' <card start>..HEAD | grep -E '^[0-9a-f]{11} U2-|Family: QFN-U2-|Source:'
git -C $W diff --check <card start> HEAD                   # empty
# COPY rows of this card must equal REF (nonempty list, exit code counts):
awk -F'\t' -v u=<CARD> '$NF!="" && $0 ~ "\tCOPY\t" && $0 ~ "\t"u"\t" {print $2}' docs/u2/families-u2.tsv > /tmp/opencode/copy.lst
test -s /tmp/opencode/copy.lst && xargs -a /tmp/opencode/copy.lst git -C $W diff --exit-code $REF -- && echo COPY-OK
```
(Column positions: use the header of `families-u2.tsv`; adapt the awk if A02 ordered columns differently.)
CPU tests: rerun the report's exact pytest command (tasks.md rule 7) yourself; collect count > 0, no import errors, not all skipped.

## 4. Escalation
Escalate one step at a time; write the reason into `status.md` Note.
| Trigger | Escalate to |
|---|---|
| mai-code-2-flash fails a card twice | mai-code-2 |
| mai-code-2 fails twice; a **specific** scope/ABI/numerics question; A02 sign-off; A08 card design | `github-copilot/claude-opus-5.5` (subagent; give it the card + failure reports; ask one concrete question) |
| G1 boot fails twice after mai-code-2 fix attempts; G2 result inside ±2 % or exactness diff; any OOM root cause | `claude-opus-5.5` |
| Opus says architecture must change; destructive/irreversible step (branch deletion) | stop, ask owner; `gpt-6.2-astra` only if owner agrees |
Never escalate "to be safe". Never use Astra/Fable for routine gates.

## 5. GPU cards
**Lab, no production.** Every engine runs on **port 30000**, container name `speedy-prod` (historical name), one at a time. Never use another port.
### 5.0 Dual-review gate before every GPU test-release switch (binding)
No `podman stop`, no boot of a new candidate/RC on :30000, and no bench window may start until **two independent reviews** of the planned immutable test release (bundle manifest + head SHA) both returned **PASS**:
1. **Orchestrator/MAI review** — `mai-code-2` reasoning, a session/subagent that is **not** the implementer of the bundle members.
2. **`local/qwen3.8` review** — a separate read-only local agent session on the same manifest + worktree head; dispatch via §7 template plus this checklist; it may not write anywhere.
Identical checklist for both reviewers (verdict needs evidence, not opinion):
| # | Item | Check |
|---|---|---|
| 1 | Manifest | `docs/u2/bundles/br<NN>-*.yaml` exists; member list == actual commits `git log --oneline base..head`; families/flags/order match `families-u2.tsv`; ≤ 12 members; no two members share a file unless separated by disjoint family flags |
| 2 | Commit identity | every member: subject `U2-<card>:`, trailer `Family: QFN-U2-*` of a known family, `Source:` lines; no diagnostic commits; `git diff --check base..head` empty |
| 3 | Prior cards | every "Needs" card of every member is `ACCEPT` (independent review done) in `status.md`; no member still `awaiting_review` |
| 4 | Diff/COPY | COPY rows byte-identical to REF (`git diff --exit-code 0bacb363cf5 -- <path>` for each); no unowned PORT hunks left from the A02 map |
| 5 | CPU tests (T1) | reviewer reruns each member's exact pytest command: collected count > 0, not all skipped, no import errors; reruns `compileall`/ruff F821 on changed files |
| 6 | Kernel microtests (T2) | every new/changed critical kernel in the bundle has a PASS row per commit in `docs/u2/kernel-tests.tsv`: oracle exactness (max_abs/max_rel ≤ tol), full shape/stride grid, µs+CV microbench, fallback-hit flag |
| 7 | Protected fixes | A12 pair present: `arg_groups/kv_cache_hook.py` QSA exemption, `model_executor/pool_configurator.py` QSA NVFP4 sizing (tasks.md §2) |
| 8 | Labels/env | planned labels follow the plan.md convention (`u2-<kind><seq>-<subject>-<arm>-<detail>-r<N>`, no date in label); exact-profile env explicit and identical across arms; single `--mem-fraction-static` source |
| 9 | Bench plan | manifest `test_matrix` matches §5.3 (levels, arms, order, repeats, accuracy suites); planned labels enumerated in the manifest |
| 10 | Rollback | manifest/plan contains **no** restore/reboot of an older engine — failures are fix-forward only; the only control arm allowed is the designated G2 A05 measurement control |
| 11 | Quiet + monitoring | all agent dispatch stopped for the window; `gpu.lock` free; `nvidia-smi` idle; log dir writable; disk space for run dirs; `/health` probe and server-log capture planned |
Outcomes:
- **PASS + PASS** → record `review.orchestrator` and `review.local` (reviewer, reviewed head SHA, findings) in the manifest and append to `docs/u2/release-log.tsv`; then stop **all** agent traffic, acquire `gpu.lock` (§5.1), stop the old engine, boot the **newest** RC, run the **full planned matrix** in one boot.
- **Any non-PASS or disagreement** → HOLD: the current engine stays as is, no boot; REWORK the bundle forward on `u2/wip`, re-run both reviews. Two consecutive disagreements on the same item → escalate that item to `mai-code-2#high` (§4).
- Both reviews are read-only and independent; neither may edit the bundle range. A reviewer who implemented a member must not review that bundle.

### 5.1 Lock, stop whatever runs
No "known-good restore": we always test the **newest** U2 head. Whatever runs on :30000 is just the last candidate.
```bash
exec 9>/srv/llm-cache/speedy/gpu.lock; flock -n 9 || { echo "GPU busy"; exit 1; }
podman stop -t 60 speedy-prod 2>/dev/null; podman rm -f speedy-prod 2>/dev/null; nvidia-smi --query-gpu=memory.used --format=csv
```
### 5.2 Start the engine under test (port 30000)
```bash
cd /srv/community-repos/speedy-luni-sglang-rtx6000; mkdir -p /srv/llm-cache/speedy/u2-logs
SPEEDY_ENGINE=/srv/llm-cache/speedy/u2/worktree-2beead092a5 \
SPEEDY_EXPECT_SHA=2beead092a5182412b9d8734eb4c8fd90dde512d \
  container/run-u2.sh          # exact reviewed G1; a real boot refuses a missing/wrong SHA
# For later bundles, derive both values from the immutable cleared manifest/worktree.
t0=$(date +%s); until curl -sf localhost:30000/health >/dev/null; do sleep 10; \
  podman ps --filter name=speedy-prod --format '{{.Status}}' | grep -q Up || break; [ $(( $(date +%s)-t0 )) -gt 2400 ] && break; done
echo boot_s=$(( $(date +%s)-t0 ))
podman logs speedy-prod > /srv/llm-cache/speedy/u2-logs/server-$(date +%Y%m%d-%H%M).log 2>&1
```
If image `13a05020f335` is missing: stop, tell the owner (no other image).
Boot failure: save the log, dispatch a fix card right away (mai-code-2, last 200 log lines + `podman inspect` state), land the fix on `u2/wip`, boot again. GPU stays idle meanwhile — no fallback engine.
### 5.3 Measure (all tests in one boot)
```bash
REV=$(git -C /srv/community-repos/speedy-wt/U2 rev-parse HEAD)
tools/bench-run.sh --url http://127.0.0.1:30000 --model qwen3.8-flash-next --container speedy-prod \
  --expect-sha $REV --levels 1,2,4,6,8 --cache-state warm --label u2-br<NN>-<slug>-B-c<N>-r<N>
```
Labels must **not** contain a date (bench-run adds it) and must follow the plan.md §label-convention form `u2-<kind><seq>-<subject>-<arm>-<detail>-r<N>`. T4 gates (G2/G3/G4 RCs) use the `rc` kind. G2: order **A B B A A B B A**, each letter its own boot (A = A05, B = U2); A arm = `SPEEDY_ENGINE=/srv/community-repos/speedy-wt/A05 container/run-fast.sh` with `SPEEDY_EXTRA_ENV` carrying the canonical exact env above. Exact profile on both arms via canonical env (`SGLANG_MOE_PRUNE_SINGLETON_TAU=0 SGLANG_MOE_PRUNE_IN_PROLOGUE=0 SGLANG_GDN_QKVZ_NVFP4=0 SGLANG_HC_MIX2_FP8=0`), verified in each server log. Accept per tasks.md G2 (ratio ≥ 0.99 with lower CI ≥ 0.99, 48/48 per level, accuracy ≤4 fewer per suite); otherwise inconclusive → repeat, or escalate to Opus. Commit run dirs: `tools/u2-notes-commit.sh "bench(u2): <card>" bench/runs/<dirs>` (check `wrapper.env` has no secrets).
### 5.4 End of window
Leave the newest working U2 candidate running on :30000 (or nothing, if it does not boot yet), `flock -u 9`. The A05 arm of G2 is a measurement control, not a fallback.

### 5.5 Engine is up → use it
After every successful boot, **finish every planned measurement first** (smoke, C1–C8 bench, exactness, accuracy, profile). Only when the measurement phase is fully committed do local agents use the running candidate; concurrent agent traffic during a benchmark is forbidden. Between commits, the running candidate is the cheapest worker: dispatch the next CPU cards and helper/review tasks on `local/qwen3.8`. Stop local agent traffic before any measurement starts and record that the engine was idle.

### 5.6 T2 kernel microtest window (GPU, no engine boot)
Kernel microtests (plan.md §T2) run as pytest **with the GPU visible inside the image container** — no server, no port 30000, engine stopped or verified idle; same `gpu.lock` and no-agent-traffic discipline as §5.1. Executors write the tests; only the orchestrator opens the window:
```bash
exec 9>/srv/llm-cache/speedy/gpu.lock; flock -n 9 || { echo "GPU busy"; exit 1; }
podman stop -t 60 speedy-prod 2>/dev/null   # only if an engine is up and the window needs the GPU
podman run --rm --gpus all --network none \
  -v /srv/community-repos/speedy-wt/U2:/opt/sglang:ro -w /opt/sglang \
  -e PYTHONPATH=/opt/sglang/python $IMG \
  python -m pytest -q -p no:cacheprovider <kernel test node ids>
```
Every kernel×commit gets one row in `docs/u2/kernel-tests.tsv` (schema in tasks.md §4a): oracle exactness metrics, shape/stride grid, µs/CV microbench, fallback-hit, label `u2-mt<NN>-<kernel>-<exact|bench>-<shape-tag>-r<N>`, log under `/srv/llm-cache/speedy/u2-logs/`. A commit without PASS rows for its kernels is not bundle-eligible.

## 6. Hard stops
- Never edit `luni-base`, `workstation-setup`, or frozen tags. Engine writers use only `u2/wip`; the orchestrator fast-forwards `u2/next` after ACCEPT. Notes writers use `tools/u2-notes-commit.sh` to land on `main`.
- Never force-push, rebase, reset --hard, clean, `git add -A` in any shared tree.
- No fallback/restore of old engines; boot failures are fixed and retried promptly. G4 (LKG tag) needs the owner.
- **No test-release switch (stop/boot/bench) without both §5.0 reviews PASS and recorded** (orchestrator/MAI + `local/qwen3.8`, same immutable head, reviewer + SHA + findings in manifest and `release-log.tsv`). Disagreement → HOLD-REWORK, no boot.
- **No aggregate-only evidence:** every test row carries the plan.md §T5 identity fields (commit, card, family, kernel slug, label, evidence dir, learning); a row without them is FAIL and blocks `ACCEPT`.
- **Stop criteria are binding** (plan.md §Stop criteria): bundle > 12 members or file overlap without disjoint family flags → split; same gate failed twice by the same agent → escalate; kernel fails T2 twice → commit HOLD-REWORK; ABBA inconclusive twice → escalate, no RC boot; reviewed RC boot fails 3× → stop and ask the owner.
- Never delete or disable a family because of OOM/slowness → `HOLD-REWORK` with cause.
- Plans/reports never in `/tmp`; everything lands via `tools/u2-notes-commit.sh` or `git push origin u2/next`.
- Unsure about anything destructive → ask the owner.

## 7. Dispatch prompt template
```
You execute card U2-<ID> of /srv/community-repos/speedy-luni-sglang-rtx6000/docs/u2/tasks.md.
Read sections 0, 1, 2 and your card in that file first; follow them literally.
Worktree /srv/community-repos/speedy-wt/U2, branch u2/next. No GPU, no containers except the
CPU pytest command in rule 6. Write your report to docs/u2/reports/U2-<ID>.md (template §5), do not commit it.
If anything is unclear, write it under "Open questions" and stop - do not guess.
<only on rework:> Previous attempt failed: <gate output>. Fix only that.
```
