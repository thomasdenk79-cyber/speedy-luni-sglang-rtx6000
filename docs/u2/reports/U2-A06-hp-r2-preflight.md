# U2-A06 R2 HP preflight review

- Reviewer: `hp/qwen4-35b`, bounded direct OpenAI API.
- Reviewed future R2 input from REF `0bacb363cf5`; no source edit or GPU use.

## Result

- **Disproved prior R1:** `init_cuda_graphs` is `@_in_model_scope`, so
  `maybe_capture_gdn_recovery_graphs()` inherits model scope. No new wrapper is needed.
- **Disproved prior R2:** `DecodeCudaGraphRunner.capture_bs` is the shared request-bucket source
  from which target-verify token buckets are derived. The same runner covers decode, target_verify,
  and draft_decode, so passing `capture_bs` is not decode-only.
- **Ordering verified:** `capture_cuda_graphs()` runs and finalizes the target/verify graph setup
  before the recovery-graph call. The call has the final backend and captured stash addresses.
- **Carry to executor test:** verify the recovery backend's `capture_recovery_graphs(capture_bs)`
  expects request batch buckets, confirm draft workers remain intentionally skipped, and add a
  CPU mock test if practical. Do not change the REF ordering without reproducer evidence.

Verdict: **PASS for R2 porting with the bucket-contract carry above.**
