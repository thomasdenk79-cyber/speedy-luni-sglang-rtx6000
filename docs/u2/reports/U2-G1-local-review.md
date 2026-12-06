# U2-G1 independent local review

- Reviewer: `local/qwen3.8`, read-only.
- Bundle: `BLN-0001`.
- Engine SHA: `2beead092a5182412b9d8734eb4c8fd90dde512d`.
- Content hash: `353a83c500d340d8b78f70334d748664bfa4668ec17b03bc4dcf5e8c65cde6c6`.
- Verdict: **PASS** for the G1 boot switch; no GPU or port action was taken.

## Verification

- Exact 107-member ancestry, in order, with no duplicate members; independently recomputed content hash matches.
- Every member path list matches `git diff-tree`; every Family trailer is known and matches. Waived metadata consists only of the 25 named missing `Source:` items and 19 nonstandard subjects; one no-op A04 commit is explicitly waived.
- Accepted prerequisite cards and head ancestry verified.
- A12 protected QSA fixes verified; A10 single fraction and exact profile verified.
- CPU reruns: 32+40 passed, plus 2 and 17 subtests respectively; changed-Python `compileall` pass.
- T2 rows and logs verified for PLE, HC, GDN, QSA, causal-conv and VT/VTOEA full SM120 links.
- Candidate detached worktree is clean. The dirty shared worktree is not the boot mount.

## Findings

- P1, before measured/PASS-DEPLOY (not a boot blocker): first-stack file overlap is pervasive because six historical commits import large REF trees. Add an explicit owner waiver/flag-attribution line before terminal acceptance; ≤12 and disjoint-flag enforcement resumes at BLN-0002.
- P2: A10 has two justified launcher-test adaptations under a COPY-labelled commit; record deviations explicitly. Add `bundles-u2.yaml` before leaving draft. Pin T2 attribution to introducing commit in successor evidence. Aggregate `test_server_args.py` aggregate rerun hung and was terminated; committed A12 gates compensate it.
- P3: image identity is pinned by local ID; RepoDigest naming difference is non-blocking. Family-register HOLD-REWORK versus card-level ACCEPT should be reconciled in the schema.

The G1 boot gate passes. The P1/P2 terminal conditions must be closed before `BLN-0001` becomes measured/PASS-DEPLOY.

## Post-Opus launcher delta

After the Opus identity finding, `c674acd` made real boots require an exact full
`SPEEDY_EXPECT_SHA`; `--print` remains exempt. A fresh local review returned PASS:
the 4/4 launcher tests cover missing, short and wrong SHAs, static checks pass,
and the engine worktree remains clean. `launch.env` now records full SHA, path and
full image ID. This strengthens rather than changes the reviewed candidate.
