# T011 - VRAM budget on FP4-Local - reach >= 1.2 M KV with 48 Mamba slots

| Field | Value |
|---|---|
| Phase | P1 |
| Status | work |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | T010 |
| GPU | True |
| Serves | G4, G6, R6, R7 |
| Tests | L2 |

## Goal
Explain every GB of the 77.1 GB loaded weights vs 68 GiB on disk and reach >= 1.2 M NVFP4 KV tokens with 48 Mamba slots. Review 2026-12-03 (docs/concept/reviews/*): 48 slots admit ~9 requests under the slot policy; size Mamba slots for the target concurrency (C8, later C12 with --max-running-requests 12) instead of assuming 48; KV ~972K tokens (~8 GB) is smaller than the Mamba arena (10.4 GiB).

## Prerequisites
- none

## Steps
1. {'From the boot log and torch.cuda.memory_stats after load, attribute memory to': 'expert packed weights, expert block scales (CSF expanded?), dense FP8/BF16, embed/lm_head, MTP (incl. MTP embed table copy 1.18 GB), PLE device parts, workspaces.'}
2. Verify the CSF hypothesis - expanded scales ~7.5 GiB - by reading nvfp4_csf.decode path and measuring.
3. Try in this order, one at a time, record KV tokens and free memory - DISPLAY_RESERVE_GB 4.2 -> 2.0 -> 1.0 (P16 GPU drives no display), SGLANG_MTP_EMBED_TABLE=0, mem fraction sweep 0.92-0.96 with prefill CUDA-graph cap, Mamba 48 vs 32.
4. Write bench/VRAM-BUDGET-FP4LOCAL.md with a table (item, GB, removable?, how).

## Acceptance
- budget table complete
- a config with >= 1.2 M KV and 48 slots or a written gap analysis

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
- Report to `tasks/reports/task_011.md` (format in `tasks/README.md`).
