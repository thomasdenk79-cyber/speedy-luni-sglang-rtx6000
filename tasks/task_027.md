# T027 - Attention decode with FP4/FP8 MMA on SM120 - research

| Field | Value |
|---|---|
| Phase | P6 |
| Status | todo |
| Model | github-copilot/mai-code-2 |
| Reviewer | opus |
| Depends | T028 |
| GPU | no |
| Serves | R6, G1 |
| Tests | L0 |

## Goal
Review 2026-12-03 (docs/concept/reviews/*): low priority (Cake ~1 % of GPU time; structural obstacles - V block scales on wrong axis for PV, FP8 P underflow). Decide whether QK^T and PV in the QSA decode (Cake) can use SM120 block-scaled FP4 or FP8 MMA instead of dequant-to-BF16 HMMA, with accuracy and speed estimate.

## Prerequisites
- none

## Steps
1. Read the Cake decode sources (SGLANG_QSA_CAKE_PATH package, FlashInfer 0.7.4 cake files) and /srv/community-repos/speedy-sm120-engine-refs/kernel-status.md (SASS HMMA BF16).
2. Survey FP4/FP8 attention kernels - FlashInfer xqa/trtllm-gen/sm120 fmha, TensorRT-LLM XQA FP8/FP4 KV, SageAttention-style quantized attention, CUTLASS SM120 examples.
3. Estimate bytes and MMA throughput for B=1..12, 2048 selected tokens, 24 q / 2 kv heads, d=256; compare to measured decode attention time (T028).
4. Propose numerics (Q per-head FP8/NVFP4, P FP8, FP32 accumulate) and an accuracy test plan.

## Acceptance
- go/no-go with numbers
- kernel design outline if go

## Outputs
- none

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
- Report to `tasks/reports/task_027.md` (format in `tasks/README.md`).
