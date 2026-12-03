# Tickets (task_NNN.md)

Single source: [`plan.yaml`](plan.yaml). Generated files: `task_NNN.md` via
`python3 tools/gen_tasks.py` (never edit generated files by hand; edit `plan.yaml`, regenerate).
Concept and rules: [`docs/concept/concept.md`](../docs/concept/concept.md).

## Ticket schema (`plan.yaml`)
| Field | Meaning |
|---|---|
| `id` | `T001`... (file `task_001.md`) |
| `title`, `phase` | short title; phase P0-P9 (concept section 4) |
| `status` | `todo` / `work` / `done` / `hold-rework` / `blocked` |
| `model` | executor model id (default `github-copilot/mai-code-2-flash`, reasoning max) |
| `reviewer` | `none` / `cheap` (Sonnet, Terra or Sol) / `opus` / `astra-fable` |
| `depends` | ticket ids that must be `done` |
| `prereq` | facts that must hold before start (files, services, GPU free) |
| `req` | requirement ids served (R1-R14, G1-G9) |
| `goal` | one-paragraph outcome |
| `steps` | exact steps; executor follows them literally |
| `accept` | checkable acceptance criteria |
| `tests` | test levels L0-L6 (concept section 7) |
| `gpu` | `yes` if the GPU lock is needed |
| `escalate` | what to do when stuck (default: 3 different attempts -> reviewer -> opus -> astra/fable) |
| `outputs` | branches, files, evidence paths |

## Lifecycle
1. Dispatcher picks the lowest `todo` ticket whose `depends` are `done` and whose `prereq` hold.
2. Executor sets `status: work`, does the steps, commits, pushes, writes `tasks/reports/task_NNN.md`.
3. Reviewer (if set) writes `tasks/reports/task_NNN.review.md`; judge sets `done`/`hold-rework`.
4. Never delete a ticket; superseded tickets get `status: hold-rework` with a note (concept W2).

## Dispatcher

```bash
python3 tools/dispatch.py status
python3 tools/dispatch.py next
python3 tools/dispatch.py run T004 --dry-run
python3 tools/dispatch.py run T004 --escalation-index 1
python3 tools/dispatch.py loop --max-parallel 2
```

`status` shows ticket states; `next` selects todo tickets whose dependencies are done. `run` can print an exact command with `--dry-run`; real runs create or reuse `/srv/community-repos/speedy-wt/tkt-<ID>` on branch `tkt/<ID>`, write JSONL to the main checkout's `tasks/logs/<ID>-<n>.jsonl`, update `tasks/plan.yaml` in the main checkout through the locked helper, and re-render task markdown. GPU tickets are executed under `flock /srv/llm-cache/speedy/gpu.lock`.

`loop --max-parallel N` continuously re-reads `plan.yaml`, refills CPU and GPU slots as tickets finish, and sleeps 60 seconds when nothing is ready. It keeps at most N CPU tickets and one GPU ticket running. Add `--once` for a bounded test run. Loop and `run` share the same reviewer, PARTIAL retry, and escalation behavior. Escalation advances through `tasks/models.yaml`; the automatic chain stops at the cheap reviewer, after which a ticket remains `blocked` for judge review.

### Infra retry and task failure

An attempt is INFRA only when the JSON log or exit evidence contains HTTP 429/5xx, `ENOTFOUND`/`eNotFound`, `ECONNRESET`, `ETIMEDOUT`, `fetch failed`, or a connection-reset/network timeout marker and no task report is written by that run. INFRA leaves the ticket `todo`, clears it for the same model, and schedules the retry at 1, 2, 5, 10, then 20 minutes. The loop-wide `_infra_state.paused` flag is set and logged after two hours of INFRA failures; `ready_tasks()` and `loop` do not dispatch again while paused.

Only a report written by the run with `STATUS: BLOCKED`, `STATUS: PARTIAL`, or `STATUS: HOLD-REWORK` is a task outcome. PARTIAL keeps the existing same-model one retry; BLOCKED/HOLD-REWORK follow the existing task escalation and judge rules. A missing or unchanged report never advances `_escalation_index`.

### DONE auto-push

After `STATUS: DONE` and an optional reviewer PASS, the dispatcher fetches `origin` and merges the ticket branch `tkt/<ID>` into the main checkout with `--no-ff`. Ticket execution and review run only in `/srv/community-repos/speedy-wt/tkt-<ID>`; status and report paths in the main checkout are not used as ticket workspace. A merge conflict leaves the ticket branch intact and sets `status: hold-rework` with `note: merge-conflict`. If merge and review succeed, the dispatcher verifies that `main` is ahead and fast-forwardable, and pushes `main` with `LUNI_PUSH_GATE=1` and `LUNI_PUSH_REASON="dispatcher <ID> <UTC timestamp>"`. If `main` diverged, it runs `git pull --rebase origin main` once and retries the push once; it never force-pushes or retries rebase recursively. A clean ticket worktree is removed after merge.

### Per-ticket worktrees

Before each ticket run, `tools/dispatch.py` creates or reuses `/srv/community-repos/speedy-wt/tkt-<ID>` on branch `tkt/<ID>`. `opencode` starts in that directory, and the prompt forbids `tasks/plan.yaml` edits and `git add -A`. Status changes continue to use the main checkout's locked `tasks/.plan.lock` helper. The isolated branch prevents an existing foreign staged deletion or unstaged edit in `main` from entering the ticket commit.

## Report format (`tasks/reports/task_NNN.md`)
```
TASK: T0NN  STATUS: DONE | BLOCKED | PARTIAL | HOLD-REWORK
COMMITS: <repo> <branch> <sha> <paths>
EVIDENCE: <paths>
CHECKS: <command> -> <result>
NUMBERS: <metrics with benchmark identity>
OPEN / HYPOTHESIS: <what is left; for HOLD-REWORK: what is probably missing>
```
