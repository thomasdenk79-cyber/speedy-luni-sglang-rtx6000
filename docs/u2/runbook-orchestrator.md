# U2 orchestrator runbook (main session on mai-code-2)

You are the **orchestrator** of the U2 engine build for 1–2 days without supervision. You dispatch cards from `tasks.md` to cheap subagents, verify their gates yourself, update `status.md`, run the GPU cards, and escalate to stronger models only by the triggers below. Read this file, `plan.md`, `tasks.md`, `status.md` at every session start. Owner language: German chat; files in English.

## Contents
- [1. Session start](#1-session-start)
- [2. Card loop](#2-card-loop)
- [3. Verification you run yourself](#3-verification-you-run-yourself)
- [4. Escalation](#4-escalation)
- [5. GPU cards](#5-gpu-cards)
- [6. Hard stops](#6-hard-stops)
- [7. Dispatch prompt template](#7-dispatch-prompt-template)

## 1. Session start
```bash
cd /srv/community-repos/speedy-luni-sglang-rtx6000 && git fetch -q origin
git show origin/main:docs/u2/status.md            # current card states (origin is truth, not the shared worktree)
git -C /srv/community-repos/speedy-wt/U2 status -sb  # must be u2/next, clean or only the running card's files
git -C /srv/community-repos/speedy-sglang fetch -q origin && git -C /srv/community-repos/speedy-sglang log --oneline -5 origin/u2/next
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:30000/health   # prod must be 200 unless a G card is running
podman ps --format '{{.Names}} {{.Status}}'
```
If prod is not 200 and no G card is running: restore prod first (§5.4), then continue.

## 2. Card loop
1. Take the first `todo` card in `status.md` whose "Needs" (tasks.md) are all `ACCEPT`.
2. Set it `running` (commit status.md, §2.6).
3. Dispatch **one** subagent with the model from tasks.md §0a and the template §7. Run independent CPU-only cards in parallel only if their path sets do not overlap (A01 alone; A03–A09 strictly sequential — same worktree!; B and C cards sequential). Never two agents writing to the U2 worktree at the same time.
4. When the agent returns: run §3 yourself. Do not trust the report alone.
5. Decide: all gates pass → `ACCEPT`. Gate fails with a clear fix → re-dispatch same model once with the failure output (`REWORK`). Second failure → escalate one model step (§4).
6. Commit the report + status: `tools/u2-notes-commit.sh "docs(u2): <card> <state>" docs/u2/status.md docs/u2/reports/U2-<card>.md`.
7. Next card. After each phase (A done, B+C done) dispatch one cheap independent review (mai-code-2-flash, prompt: "review commits <range> on u2/next against tasks.md cards; list violations") before the G card.

## 3. Verification you run yourself
```bash
W=/srv/community-repos/speedy-wt/U2; REF=0bacb363cf5
git -C $W status --short                                  # must be empty after a card
git -C $W log --oneline origin/u2/next -3                 # pushed?
git -C $W diff --check 2b71d22d6a0 HEAD | head            # empty
python3 -m compileall -q $W/python/sglang                 # no output
# Method R cards: family paths must equal REF
cut -f2,3 /srv/community-repos/speedy-luni-sglang-rtx6000/docs/u2/families-u2.tsv | awk -v f=F1-LOADER '$2==f{print $1}' \
  | xargs git -C $W diff --stat $REF --        # empty = pass (replace F1-LOADER by the card's family)
# cherry-pick cards: provenance present
git -C $W log -1 --format=%B | grep -q 'cherry picked from commit' && echo OK
```
CPU tests: rerun the card's pytest command from the report (tasks.md rule 6). Failures that the report marks "GPU-pending" are allowed only if they really need CUDA (`torch.cuda` / `@pytest.mark.gpu`).

## 4. Escalation
Escalate one step at a time; write the reason into `status.md` Note.
| Trigger | Escalate to |
|---|---|
| mai-code-2-flash fails a card twice | mai-code-2 |
| mai-code-2 fails twice; cherry-pick conflict >30 lines; A02 has >20 UNSURE paths; loader/numerics semantics unclear | `github-copilot/claude-opus-5.5` (subagent, give it the card + both failure reports) |
| G1 boot fails twice after mai-code-2 fix attempts; G2 result inside ±2 % or exactness diff; any OOM root cause | `claude-opus-5.5` |
| Opus says architecture must change; destructive/irreversible step (branch deletion, prod switch strategy) | stop, ask owner; `gpt-6.2-astra` only if owner agrees |
Never escalate "to be safe". Never use Astra/Fable for routine gates.

## 5. GPU cards
Single GPU: a G card **stops prod**. Announce in chat before, restore after, always.
### 5.1 Lock + stop prod
```bash
exec 9>/srv/llm-cache/speedy/gpu.lock; flock -n 9 || { echo "GPU busy"; exit 1; }
podman stop -t 60 speedy-prod
```
### 5.2 Start U2 (port 30001)
```bash
cd /srv/community-repos/speedy-luni-sglang-rtx6000
SPEEDY_ENGINE=/srv/community-repos/speedy-wt/U2 SPEEDY_NAME=speedy-u2 SPEEDY_PORT=30001 \
SPEEDY_IMAGE=localhost/speedy-nightly-base:47c790c8 \
SPEEDY_EXTRA_ENV="-e WA_MEM_FRACTION=0.85" container/run-fast.sh     # after C01: container/run-u2.sh
t0=$(date +%s); until curl -sf localhost:30001/health >/dev/null; do sleep 10; \
  podman ps --filter name=speedy-u2 --format '{{.Status}}' | grep -q Up || break; [ $(( $(date +%s)-t0 )) -gt 2400 ] && break; done
echo boot_s=$(( $(date +%s)-t0 ))
podman logs speedy-u2 > /srv/llm-cache/speedy/u2-logs/server-$(date +%Y%m%d-%H%M).log 2>&1
```
If the image tag does not exist: `podman images | grep -E 'speedy-(nightly|sglang)-base'`, pick the nightly base, note it.
Boot failure: save the log, stop `speedy-u2`, restore prod (§5.4), then dispatch a fix card (mai-code-2) with the last 200 log lines. Never debug with prod down.
### 5.3 Measure (all tests in one boot)
```bash
REV=$(git -C /srv/community-repos/speedy-wt/U2 rev-parse HEAD)
tools/bench-run.sh --url http://127.0.0.1:30001 --model qwen3.8-flash-next --container speedy-u2 \
  --expect-sha $REV --levels 1,2,4,6,8 --cache-state warm --label u2-<card>-<arm>-r<N>
```
Labels must **not** contain a date (bench-run adds it). G2 ABBA: order T1, U2, U2, T1 (T1 = A05 with `PRUNE_TAU=0 GDN_QKVZ_NVFP4=0 HC_MIX2_FP8=0 WA_MEM_FRACTION=0.85` via `SPEEDY_EXTRA_ENV`, name `speedy-t1ref`, port 30001). Accept: median U2 ≥ median T1 −1 % at every level, 48/48 everywhere, no exactness diff beyond E1. Commit the run dirs: `tools/u2-notes-commit.sh "bench(u2): <card>" bench/runs/<dirs>` (check `wrapper.env` has no secrets).
### 5.4 Restore prod (always)
```bash
podman rm -f speedy-u2 speedy-t1ref 2>/dev/null
container/run-fast.sh            # defaults = prod: A05, port 30000, speedy-prod
until curl -sf localhost:30000/health >/dev/null; do sleep 10; done; echo prod OK
flock -u 9
```

## 6. Hard stops
- Never edit `luni-base`, `workstation-setup`, frozen tags, branches other than `u2/next` and notes `main`.
- Never force-push, rebase, reset --hard, clean, `git add -A` in any shared tree.
- Never leave prod down after a G card; never switch prod to U2 (G4 needs owner).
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
