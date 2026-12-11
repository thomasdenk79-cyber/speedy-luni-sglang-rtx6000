# U2 donor checkpoint and readiness hardening

## Identity

- Donor SHA: `31d982ca5e5252ea49348dabae8688f663aa30fb`
- Model revision: `7b719225242aacd3dbd3f9407468c2ee9a9d2594`
- Model directory: `/srv/llm-models/Qwen3.8-Flash-Next-NVFP4-7b719225`
- Approved manifest SHA-256: `114a76dd33f6f5ba1f7422df0ec31c3a1b6b1e0acb577a63e8d9193030b441e8`
- Locked requirements SHA-256: `383b913503e90574242dfa347b66c226a75fec6e1186a6e46aed29a7ee107f96`

## Result

A full offline verification hashed all 419 final model files and validated each Hugging Face metadata ETag. Regular Git files use a 40-hex Git blob OID; LFS/Xet files use a 64-hex SHA-256. The verified set is 135,253,622,894 bytes and produced the approved canonical manifest above. The 419-file run completed in roughly four minutes and wrote `checkpoint-manifest-verified.json` under `/srv/llm-cache/speedy/hb-donor/`.

The earlier download left 40 stale internal `.incomplete` Xet range files. They were not final checkpoint objects; after the full final-file/manifest pass, those cache-only fragments were deleted, reclaiming 52 GiB. No checkpoint file, metadata file, or symlink changed. The model root contains no broken symlinks.

## Tooling decision

- `hb-donor-checkpoint.py` verifies the exact revision, metadata count, top-level file set, broken symlinks, Git/LFS checksum semantics, and the pinned canonical manifest SHA-256 before launch.
- Stale `.incomplete` cache chunks are ignored only after every final file passes the full gate.
- The launcher records the canonical manifest in each donor run directory.
- The build script pins the requirements lock before dependency resolution.
- Donor readiness now requires expected model `flash-next`, non-empty C1/C4 text, positive prompt tokens, and 1–8 completion tokens.

## Gates

- 22 focused unit/shell tests PASS.
- `py_compile`, `bash -n`, and `git diff --check` PASS.
- Independent local review found three file-identity/size P2 races; all were fixed and independently re-reviewed PASS.
- Full live 419-file checkpoint verification PASS.

## Decision

Checkpoint provenance: **ACCEPT for donor A/B control**. Speed/performance acceptance remains blocked until the controlled donor launch and A/B/B/A suite complete.
