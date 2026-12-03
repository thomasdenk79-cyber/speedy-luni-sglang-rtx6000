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

`status` shows ticket states; `next` selects todo tickets whose dependencies are done. `run` can print an exact command with `--dry-run`; real runs write JSONL to `tasks/logs/<ID>-<n>.jsonl`, update `tasks/plan.yaml`, and re-render task markdown. GPU tickets are executed under `flock /srv/llm-cache/speedy/gpu.lock`.

`loop --max-parallel N` continuously re-reads `plan.yaml`, refills CPU and GPU slots as tickets finish, and sleeps 60 seconds when nothing is ready. It keeps at most N CPU tickets and one GPU ticket running. Add `--once` for a bounded test run. Loop and `run` share the same reviewer, PARTIAL retry, and escalation behavior. Escalation advances through `tasks/models.yaml`; the automatic chain stops at the cheap reviewer, after which a ticket remains `blocked` for judge review.

### Provider/network resilience

A run is infrastructure-only when the JSONL log or process exit reports provider/network
failure and that run writes no task report. Such failures leave the ticket `todo`, keep
its escalation index unchanged, and schedule the same model with backoffs `1, 2, 5,
10, 20` minutes. After two hours of infrastructure failures, the dispatcher sets a
whole-loop pause and appends the event to `tasks/logs/dispatcher.jsonl`.

Only a report with `STATUS BLOCKED`, `STATUS PARTIAL`, or `STATUS HOLD-REWORK` is a
task failure. `PARTIAL` keeps the existing same-model retry once; `BLOCKED` advances
escalation; a final `HOLD-REWORK` is not dropped.

After a DONE ticket and any configured review, the dispatcher fetches `origin`, pushes
`main` only when it is ahead and fast-forwardable, and uses the LUNI push gate with
`dispatcher <TICKET> <UTC timestamp>` as the reason. If local and origin/main diverge,
it runs one `git pull --rebase origin main` and then retries once; it never force-pushes.

## Report format (`tasks/reports/task_NNN.md`)
```
TASK: T0NN  STATUS: DONE | BLOCKED | PARTIAL | HOLD-REWORK
COMMITS: <repo> <branch> <sha> <paths>
EVIDENCE: <paths>
CHECKS: <command> -> <result>
NUMBERS: <metrics with benchmark identity>
OPEN / HYPOTHESIS: <what is left; for HOLD-REWORK: what is probably missing>
```
