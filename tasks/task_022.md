# T022 - VRAM and host-RAM budget model

| Field | Value |
|---|---|
| Phase | P2 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | none |
| Depends | T011, T020 |
| GPU | no |
| Serves | R7, G4, G5, G6 |
| Tests | L0 |

## Goal
A small script computes VRAM/RAM budget from checkpoint headers + config + launch flags and predicts KV tokens; validated against T011 measurements within 2 %.

## Prerequisites
- none

## Steps
1. tools/budget.py reading safetensors headers
2. config.json
3. flags; docs/concept/budget.md

## Acceptance
- prediction within 2 % of measured KV tokens

## Outputs
- none

## Escalation
3 genuinely different attempts -> reviewer (cheap) -> opus -> astra/fable (alternating); never drop (W2)

## Common rules
- Read first: `/srv/luni-repos/luni-base/AGENTS.md`, `docs/concept/concept.md` (sections 1, 3, 7, 8).
- Commit identity: `-c user.name="Thomas Denk" -c user.email="thomas.denk@siemens.com"`,
  trailer `Co-authored-by: <your model>`. Push the same day. No `git add -A`, no force push.
- GPU only under `flock /srv/llm-cache/speedy/gpu.lock`; stop `speedy-8001` before taking the lock.
- Never edit `~/orapg-lab-backup/**`. Secrets from `~/.config/workstation-setup/credentials.env`, never printed.
- Report to `tasks/reports/task_022.md` (format in `tasks/README.md`).
