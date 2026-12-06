# U2-G1 architecture/release review (BLN-0001)

- Reviewer: Opus 5.5 subagent, read-only on engine/GPU (no :30000 action).
- Candidate: `2beead092a5182412b9d8734eb4c8fd90dde512d`; content hash `353a83c5…c6c6`.
- Inputs: runbook §5.0, `docs/u2/test-releases/BLN-0001.yaml`, MAI + local reviews, T2 runs
  `bench/runs/u2-t2-2beead092a5/`, `container/run-u2.sh`. HP review: not available.
- Verdict: **PASS for the G1 boot**, conditional on the launcher identity fix below;
  **HOLD** for terminal `measured`/ACCEPT until P1-2..P1-4 are closed.

## Verified
- Range `2b71d22d6a0..2beead092a5` = 107 commits; net diff 278 files, **0 deletions**, no mode changes.
- Immutable worktree `/srv/llm-cache/speedy/u2/worktree-2beead092a5` clean at the candidate SHA.
- Each truncation/restore pair (below) nets to exactly the intended hunks
  (`804167bfd30^..2100fd76f06` = 6 files; `1b0b05c3d02^..52c6066cf15` = 4 files;
  `fb5bc7f5855^..491de760626` = 5 files). `mtp_entry.py` = REF blob `883ad6a6c98`, landed by `aad561cb66a`.

## Findings
- **P1-1 (boot identity, fixed here).** `run-u2.sh` defaulted to `speedy-wt/U2` (peer-dirty; the
  dirty guard refuses it) and never compared the mounted HEAD to the manifest SHA. Fix: the boot path
  now requires `SPEEDY_EXPECT_SHA=<full 40-hex>` equal to the engine HEAD before any cache/run dir or
  `podman run`; `launch.env` records `full_sha`, `engine` and full image ID. `--print` is unchanged.
  G1 command:
  `SPEEDY_ENGINE=/srv/llm-cache/speedy/u2/worktree-2beead092a5 SPEEDY_EXPECT_SHA=2beead092a5182412b9d8734eb4c8fd90dde512d flock -o /srv/llm-cache/speedy/gpu.lock container/run-u2.sh`
- **P1-2 (attribution/bisect, not waived).** Three private-index truncation pairs delete and restore
  ~13.4k files (~4.45M lines). Neither review names them; the local review calls them "REF tree imports".
  The manifest therefore lists ~13k unrelated paths under QFN-U2-MODEL/A05 and A06 cards, and every
  tree in these windows is unbootable:
  | Truncating commit | Restoring commit | Commits to `git bisect skip` |
  |---|---|---|
  | `804167bfd30` (A05 dense-FP8) | `2100fd76f06` | `804167bfd30` |
  | `1b0b05c3d02` (A06 gdn_mtp_cache_mode) | `52c6066cf15` | `1b0b05c3d02` |
  | `fb5bc7f5855` (A06 R5 mtp_entry, adds nothing) | `491de760626` | `fb5bc7f5855 aad561cb66a e03f4ccecd8 a34e41b0155` |
  Required before terminal ACCEPT: an owner waiver `G1-TRUNCATION` naming the six commits, manifest
  path lists for them reduced to the net intended hunks (pair diff), and the skip list in the
  regression-isolation procedure. No history rewrite.
- **P1-3 (file-overlap waiver).** Matches the local review P1: §5.0 item 1 "no shared file unless
  disjoint flags" is not waived; `G1-FIRST-STACK` only waives ≤12 members.
- **P1-4 (T2 attribution).** `gdn_recover_ssm` and `causal_conv1d` rows say QFN-U2-RUNTIME, but the
  introducing commit `5451e6fd778` is QFN-U2-MODEL. The `causal_conv1d` gate `test_causal_conv1d.py`
  is ambiguous (three files of that name exist); the introduced test is
  `test/registered/kernels/ops/mamba/test_causal_conv1d_chain_parallel.py`. The PLE/HC correctness
  runs used `1073e515ac6`; valid only because `1073e515ac6..2beead092a5` touches one QSA test file,
  so record that. QFN-U2-QSA-KV hypothesis is truncated ("closes packed-KV metadata and").
  The overlay baseline says `0.7.5.post1`; the MAI review says strict `0.7.5.5`; reconcile.
- **P2.** `run-u2.sh` writes untracked FlashInfer overlay trees into the "immutable" worktree
  (hidden by `info/exclude`); their content is not hashed in the manifest. Record a tree hash of
  `flashinfer-vt*/` in the G1 run evidence.
- **P2.** `traffic_quiet.agent_sessions_stopped: false`, boot fingerprint PENDING: correct for draft,
  must be filled before decision.
- OOM/exactness: no new risk found at CPU level; single fraction source and exact-profile env verified
  by `--print` contract test. OOM proof remains a G1 boot item (inspect `OOMKilled`, boot.tsv KV alloc).

## Tests
- `python3 -m unittest tests.test_run_u2` → 4/4 OK (2 new: missing SHA and short/wrong SHA refuse
  before any `podman run`).
