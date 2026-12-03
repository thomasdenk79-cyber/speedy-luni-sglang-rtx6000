# Repo map (state 2026-12-02, after P16 reinstall)

One engine repo, one notes repo. Everything else is archive. Check with
`/srv/luni-repos/luni-base/scripts/repo-durability-check.sh`.

## Live

| Path | Role | Remote |
|---|---|---|
| `/srv/community-repos/speedy-sglang` | **the only engine repo** (SGLang source we run) | `origin` = `thomasdenk79-cyber/sglang`; `upstream` = `sgl-project/sglang`; `donor` = `aiueo52/sglang-rtxpro6000`; `pennyroyal` = `jpezzulli/sglang-rtxpro6000` |
| `/srv/community-repos/speedy-luni-sglang-rtx6000` | notes, bench, patch register, plans (this repo) | `thomasdenk79-cyber/speedy-luni-sglang-rtx6000` |
| `/srv/community-repos/speedy-sm120-engine-refs` | evidence/verdicts of 25.-26.11. (read-only) | branch `archive/engine-refs-20261126` in this notes repo |

## Engine refs in `thomasdenk79-cyber/sglang`

| Ref | Meaning |
|---|---|
| `speedy/main` | start point = `lkg-sm120-f9bf31a` (donor: NVFP4 KV + Cake + SM120 SwiGLU, 347/694/825 tok/s) |
| `archive/donor/flash-next-fast` | donor base, aiueo52 `8edd1fa` |
| `archive/donor/donor-nvfp4-kv` | donor line `c3a7545` (incl. P0.2c native NVFP4 prefill) |
| `archive/donor/luni-donor-lru` | LRU draft map `0248b5a` |
| `archive/donor/donor-a-filetree-20261127` | reconstruction of lost donor A `cd706a13`: `c3a7545` + 21 lines in `nvfp4_dense.py` |
| tags `lkg-sm120-f9bf31a`, `active-p0p2c-e5d63e6` | LKG rollback, P0.2c screen |
| `rc/qwen38-rc5-p1`, `speedy-rc2`, `rc/qwen38-rc*` | older rc line on upstream base (HOLD: reapplies rejected #50156) |
| `donor-nvfp4-kv-p0p1-20261125`, `donor-nvfp4-kv-review-20261125` | review snapshots |

## Lost (never pushed)
- Donor A commit `cd706a13`, A16d/A17/A24/A25 trees, a16 patch series `0004-0006`, Cake package `bdfc1299` build: lived in t15 `/tmp/opencode`.
- Survivors: `speedy-evidence-2026-11-27/patch-work/patches/0001-0003`, `opus-recheck-2/patches/0007-0009`, ledgers `A24-LEDGER.md`, `OWNER-LOG.md`, sidecars `q22-sidecar.json` (1.29 M KV flags).

## Archive only (`~/orapg-lab-backup/srv/community-repos`, do not edit)
| Path | What |
|---|---|
| `sglang-upstream` | old engine fork clone (rc line), 49 `sglang-wt-*` worktrees with lost metadata -> obsolete |
| `qwen38-flashnext-nvfp4-kv` (84 GB) | Lesilva NVFP4 KV fork + 65 dirty files, `qwen38-wt-*` worktrees |
| `hyperburst-rtxpro6000`, `sglang-rtxpro6000`, `sglang-jpezzulli-pennyroyal`, `megaboobs-*` | third-party forks (re-fetch from GitHub instead) |
| `qwen38-hyudryu`, `qwen38-flash-next-hyudryu-v3` | hyudryu vLLM V3 line |
| `speedy-evidence-2026-11-27` (11 GB) | 27.11.-01.12. campaign evidence (A16d..A25, Q15-Q23) |
| `BetterBench` | bench tool, pin `d00ad5e` |
| `vllm-official` | upstream mirror |

## Active worktrees (T004, 2026-12-03)

| Worktree | Branch | Repo | Status |
|---|---|---|---|
| `/srv/community-repos/speedy-wt/A0` | `feat/A0-h4-trims` | `speedy-sglang` | pushed |
| `/srv/community-repos/speedy-wt/A05` | `feat/A0.5-fp4local` | `speedy-sglang` | pushed |
| `/srv/community-repos/speedy-wt/next` | `speedy/next` | `speedy-sglang` | pushed |
| `/srv/community-repos/speedy-wt/recipe-E` | `wip/p16/E` | this repo | active, dirty (kept) |
| `/srv/community-repos/speedy-wt/recipe-T006b` | `wip/p16/T006b` | this repo | active, dirty (kept) |
