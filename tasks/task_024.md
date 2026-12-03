# T024 - Apply review fixes to the NVFP4 data-path audit

| Field | Value |
|---|---|
| Phase | P2 |
| Status | work |
| Model | github-copilot/mai-code-2-flash (reasoning: max) |
| Reviewer | cheap |
| Depends | T020 |
| GPU | no |
| Serves | R6, R7, W1 |
| Tests | L0 |

## Goal
docs/concept/nvfp4-datapath-donor.md is corrected per the mai-code-2 review (verdict accept-with-fixes, 7/10) and distinguishes active default paths from optional ones.

## Prerequisites
- none

## Steps
1. Add a column active-by-default yes/no (flag that enables it) to every row.
2. Fix R12 - NVFP4 PLE gathers directly from host pointers; _stage_rows() (qwen4_exp.py ~1547-1584) only serves file-backed non-NVFP4 tables; remove the staged copy/H2D/.cpu() sync claim for NVFP4.
3. Fix L1 - loader.py:1543 is CSF decode; expert H2D copy is done by layer loaders, clone only with SGLANG_MOE_COPY_WEIGHT_VIEWS_BEFORE_H2D.
4. Fix L3 - decoded scales 7.03 GiB are the scale population; alias_or_bind_derived_param (utils/common.py:74-106) may write back in place; separate persistent vs transient memory.
5. Fix L10 - hyperconnection BF16->FP8 is optional flags (hyperconnection.py:274-282,394-418), not default.
6. Fix R8 - add SM120 MoE wrapper routing copies (.to(int32).contiguous(), .float().contiguous()) and BF16 [tokens*topk,hidden] workspace (sm120_nvfp4_moe.py:74-91).
7. Fix R9 - W8A16 GEMV computes FP8 x BF16 with FP32 accumulate, no BF16 weight materialization (w8a16_gemv.py:684-708).
8. Add missed items - unaligned safetensor view clones (layer.py:106-126,626-803); bulk loader pinned host + device staging (moe_bulk_loader.py:569-608); qwen loader fusion/TP redistribution copies (qwen4_exp.py:2989,3184-3231); HC FP8 fallback dequant (hyperconnection.py:414-442,582-592); GDN state gathers/copies (gdn_backend.py:702-709, kernels/gdn_flashinfer.py:489-512); W8A16 scale contiguous().float() per call (w8a16_gemv.py:702-704); FP8 dense transpose/requant (fp8.py:912-990); dense NVFP4 packing BF16 working tensor (nvfp4_dense.py:323-365).
9. Update removal ideas with the review assessment (CSF direct decode needs kernel/layout support; NVFP4 embed/lm_head large-M prefill still falls back; native NVFP4 prefill is significant new kernel work).

## Acceptance
- every review point addressed or rebutted with file:line evidence
- active/optional column filled

## Outputs
- docs/concept/nvfp4-datapath-donor.md

## Escalation
3 genuinely different attempts -> reviewer (cheap) -> opus -> astra/fable (alternating); never drop (W2)

## Common rules
- Read first: `/srv/luni-repos/luni-base/AGENTS.md`, `docs/concept/concept.md` (sections 1, 3, 7, 8).
- Commit identity: `-c user.name="Thomas Denk" -c user.email="thomas.denk@siemens.com"`,
  trailer `Co-authored-by: <your model>`. Push the same day. No `git add -A`, no force push.
- ONE server, always on 127.0.0.1:30000 (container `speedy-prod`, sgtop watches it). Use it for measurements and
  profiling (`/start_profile`). Restart ONLY if the ticket really needs different server flags (each restart = 6-7 min
  outage for the owner's sgtop). If a ticket needs other flags: restart it on port 30000 with `container/run.sh`, and
  at the end restore production with `bench/profiles/prod.env`. Never leave the GPU without a server on 30000.
- GPU lock: a dispatcher GPU ticket already holds it - do NOT call flock on /srv/llm-cache/speedy/gpu.lock
  yourself (deadlock). Outside the dispatcher use `flock -o /srv/llm-cache/speedy/gpu.lock <cmd>`.
- Benchmarks: NEVER measure artificial bottlenecks - use `bench/profiles/dev-bench.env` (max-running 12, graphs 1..12,
  enough Mamba slots, KV for the prompts); runs with slot waits, retractions, evictions or graph misses are invalid
  (`/srv/luni-repos/luni-base/docs/benchmarks.md#ground-rule-no-artificial-bottlenecks`).
- Never edit `~/orapg-lab-backup/**`. Secrets from `~/.config/workstation-setup/credentials.env`, never printed.
- Report to `tasks/reports/task_024.md` (format in `tasks/README.md`).
