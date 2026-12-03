TASK: T020  STATUS: PARTIAL
COMMITS: speedy-luni-sglang-rtx6000 main d351f91 docs/concept/nvfp4-datapath-donor.md tasks/reports/task_020.md (local; push needs owner gate)
EVIDENCE: docs/concept/nvfp4-datapath-donor.md
CHECKS: static audit of /srv/community-repos/speedy-wt/A05 @611b671feb3 (feat/A0.5-fp4local); checkpoint sizes from safetensors headers of /srv/llm-models/Qwen3.8-Flash-Next-FP4-Local -> table of 21 load + 15 runtime conversions
NUMBERS: CSF scales 3.69 GiB -> 7.03 GiB decoded; MTP fc_embed_table 1.18 GiB; BF16 embed+lm_head 2.36 GiB; PLE pinned 26.82 GiB; ckpt 95.1 GiB. Q20 total 22.26 ms/step (only existing profile)
OPEN / HYPOTHESIS: no per-conversion us/step (no GPU used, L0); needs a profile run. Review by opus still required. Backend used at T1 startup (cutlass vs CuteDSL) not verified from a log, so L4/L5 sizes are conditional.
