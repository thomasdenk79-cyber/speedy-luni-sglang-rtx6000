# T031 - Upstream nightly stock boot with FP4-Local

| Field | Value |
|---|---|
| Phase | P3 |
| Status | todo |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | none |
| Depends | T030 |
| GPU | True |
| Serves | R1, R5 |
| Tests | L2 |

## Goal
Unmodified upstream nightly serves FP4-Local (NVFP4 KV if supported, else FP8 KV) with MTP; numbers recorded as "upstream stock".

## Prerequisites
- none

## Steps
1. Use upstream's documented Qwen3.8 Flash-Next command for RTX PRO 6000 (cookbook/presets) adapted to port 8001.
2. Record which of our needs are missing (NVFP4 KV, CSF, PLE NVFP4, language-model-only...).

## Acceptance
- boots or exact missing-feature list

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
- Report to `tasks/reports/task_031.md` (format in `tasks/README.md`).
