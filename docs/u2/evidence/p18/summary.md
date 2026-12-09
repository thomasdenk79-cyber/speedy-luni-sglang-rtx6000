# U2 P18/P25 br08 diagnostic evidence

## Identity

- Engine: `eb9965565357c43c81540c9237c3adb7995ffb13`
- Container: `speedy-prod`, port `30000`
- Image: `13a05020f335f5633be2da5b59b53bf73af6f111d4444e2909019ae0e6ebffc8`
- Profile: NVFP4 KV, `DISPLAY_RESERVE_GB=4.2`, `WA_MEM_FRACTION=0.85`
- This is a bounded diagnostic screen. Family state remains `HOLD-REWORK`.

## GPU screen

- Warmup C1/C2/C4/C8: `48/48` at every level; qualified.
- Screen C1/C2/C4/C6/C8: `48/48` at every level; qualified.
- Aggregate decode throughput: C1 246.4, C2 351.1, C4 419.1, C6 517.3, C8 580.8 tok/s.
- No OOM or request errors occurred during either benchmark run.
- The current engine restarted cleanly after host restart and served first inference.

## Exactness and activation

- Teacher-forced exact repeat: 12 prompts, 447 positions, 447/447 top-1, zero log-probability delta: PASS.
- Cross-arm comparison with A4: 425/447 top-1, mean absolute delta 0.0631, p99 0.7573, maximum 1.551: PASS under the v2 gate; this is not same-engine exactness.
- Restarted boot marker parity: zero unwaived failures. `gdn-aot` and `qsa-index-key-ring` retain reviewed waivers.
- Cake probe loaded 4/4 modules. The QSA Cake route remained fail-closed and active.

## Accuracy v2

- `thinking=off`, GSM8K 1319/1319 requested items: 1281 correct (97.119%), no errors.
- MMLU 1000: 865 correct (86.5%), no errors.
- Needles: 3/3 at each of 64K, 128K, and 256K.
- The earlier RC6b run used a different sample size and identity, so `acc_compare.py` correctly refused a paired comparison; no significance claim is made.

## Outstanding P0/P1 evidence

- C1 kernel trace is not yet captured. After the profiling admin-key launcher change, the exact in-container `SGLANG_ADMIN_API_KEY` still receives HTTP 401 at `/start_profile`. The untraced engine remains healthy on `:30000`.
- No G2, family ACCEPT, or `u2/next` promotion is claimed.
