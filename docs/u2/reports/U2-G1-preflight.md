# U2-G1 preflight

- Date: 2026-12-06.
- Bundle: `BLN-0001`, candidate `2beead092a5`, image `13a05020f335`.
- Current `speedy-prod` is the A05 measurement/control engine on `/srv/community-repos/speedy-wt/A05`; it remains up and :30000 is HTTP 200 during T2/preflight work.
- The peer-dirty `speedy-wt/U2` checkout is not a boot candidate. G1 uses detached clean worktree `/srv/llm-cache/speedy/u2/worktree-2beead092a5`; generated FlashInfer trees and ignored Rust extensions are present there.

## T2 device evidence

The pinned image ran these GPU-visible, no-server microtests under `/srv/llm-cache/speedy/gpu.lock`:

- PLE fusion: 4/4 exact for token counts 1/16/64/256; measured 29.1–36.6 us combined two fused calls.
- HC mix: 10/10 exact/support cases, BF16+FP16, rows 1/4/7/16; measured 38.4–42.9 us.
- GDN RecoverSSM: 4/4 suite PASS for B1–4, accepted lengths, boundary, long continuation/replay and graph capture.
- QSA NVFP4: 15/15 PASS; FP8/BF16 attention rel 0.04798, swapped-fold rel 0.4975; gather microbench 18.7–19.6 us.
- causal conv1d: 28/28 bitwise JIT=AOT cases, forward and update paths.
- FlashInfer SM120: VT and VTOEA full fused-MoE modules both linked and loaded as 0.7.5.post1 on SM120; routes remain default-off.

Raw logs are `bench/runs/u2-t2-2beead092a5/`; row attribution is `docs/u2/kernel-tests.tsv`.

The GDN test `test_gdn_wy_t16_strided.py` is not in the clean stack because its donor patch is absent; no claim is made for it. The bundled GDN RecoverSSM suite is the valid in-tree G1 oracle. C03 owns the deferred GDN WY AOT cache item.

## Waivers

The owner approved a first-stack exception for `BLN-0001`:

- The immutable stack has 107 members from `2b71d22d6a0` through `2beead092a5`; booting historical slices would violate the newest-candidate/no-restore rule. The ≤12 rule applies again from `BLN-0002`.
- Nineteen accepted historical subjects are nonstandard and 25 accepted historical commits omit `Source:`. Rewriting is forbidden. Exact SHAs are named in `BLN-0001.yaml`; Family trailers, accepted-card reports, ancestry, scoped diffs and `git diff --check` remain mandatory.
- One already-accepted A04 evidence commit is a no-op (`593789f05d5`). It is retained as `NO-OP` with no history rewrite; this waiver does not affect the candidate tree.

## Remaining before switch

1. MAI and independent `local/qwen3.8` review the same content hash `353a83c500d340d8b78f70334d748664bfa4668ec17b03bc4dcf5e8c65cde6c6`.
2. Set both reviews PASS, switch `BLN-0001` to `cleared`, record quiet state, stop A05, and boot newest candidate only.
3. Require health 200, `boot.tsv`, first inference, and 20/20 smoke JSONL including long-prefill and prefix reuse.
4. Commit every run artifact, update BLN-0001 to measured/decision, then G1 ACCEPT only with complete evidence.

No port 30000 stop/boot occurred in this preflight.
