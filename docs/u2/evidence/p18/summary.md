# U2 P18/P25 br08 diagnostic evidence

## Identity

- GPU screen engine: `eb9965565357c43c81540c9237c3adb7995ffb13`
- Auth/profile engine: `f8cee107843893b376c3d34fe6596ef124c95f53` (P26 admin-auth/launcher provenance delta on the screened tree)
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

## Profiling and kernel gate

- Auth recovery landed at engine `f8cee1078438`. Missing and wrong bearer keys return 401; the correct in-container `SGLANG_ADMIN_API_KEY` reaches `/start_profile` and starts profiling successfully.
- Two C1 traces captured exactly 60 steps with `record_shapes=1`. `kernel_mha` and `_qsa_fused_kv_prepare` are absent; `kernel_cake_qsa_nvfp4` is active at 720 calls in both traces.
- `_qsa_decode_attn_kernel` ran 304 calls in run 1 and 293 in run 2. Run 2 busy time was 928.4 ms versus 940.2 ms for the A05 reference, and trace span was 732.1 ms versus 737.7 ms.
- The strict A05 inventory comparison still fails because the P18/RC6b upstream architecture adds reviewed-but-unmapped kernel work and replaces two A05 tactics. The stable repeat also reports a 5.1 ms slower per-family aggregate for the MXFP8 quantizer. No waiver or replacement mapping has been fabricated; the independent audit rejected the draft-select-to-integer-multiply rule, and it was removed in favor of the actual fused verify-commit output semantics. Candidate commit `9f98e8ca0bd` adds an 8-warp K=640 specialization; isolated 24-case exactness and four-stream microbenchmark evidence is recorded in `mxfp8-k640-review.txt`, but a newest-candidate boot/profile is still required.
- The retained `kernel-parity-rc6b-f8cee107.txt` diagnostic comparison reports only removal of the defective `kernel_mha` (225 calls, 4.3 ms in RC6b) and a 2.7 ms quantizer variance at the tool's thresholds. Because RC6b and P18 execution identities differ, this is diagnostic only, not qualification.
- The first f8cee107 cold-SHA boot outlived the 2400-second launcher timeout while FlashInfer MoE NVCC JIT compilation continued; its retained `f8cee107-result.env` therefore records `boot=0`. `f8cee107-launch.env`, the live container inspect, the matching mounted engine path, health, and server-info evidence bind the later-ready container to full SHA `f8cee107843893b376c3d34fe6596ef124c95f53`. The two profile traces were captured from that same container. `run-u2.sh` now allows 3600 seconds for cold-cache builds. No old engine was restored.

## Decision

- Family state remains `HOLD-REWORK`.
- No G2, family ACCEPT, or `u2/next` promotion is claimed. Resolve the strict matched-reference inventory contract and quantify the stable MXFP8 quantizer variance before acceptance.
