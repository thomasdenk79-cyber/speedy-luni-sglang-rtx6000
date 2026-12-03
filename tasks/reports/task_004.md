TASK: T004  STATUS: PARTIAL
COMMITS: speedy-luni-sglang-rtx6000 main df2ce7a docs/repo-map.md (active worktree list)
EVIDENCE: speedy-sglang pushes: feat/A0-donor-refresh, feat/A0-h4-trims, luni-donor-lru (new origin branches, upstream set); archive/active-p0p2c-e5d63e6 (branch for the unpushed tag commits); all tags pushed.
CHECKS: (re-run 2026-12-03) repo-durability-check.sh -> findings=4: flashinfer UNPUSHED (not a speedy repo), DIRTY speedy-luni-sglang-rtx6000 (6 files, peers' live work), DIRTY recipe-E (1 file), DIRTY recipe-T006b (2 files, pycache untracked). Branches of both worktrees are pushed.
CHECKS: repo-durability-check.sh /srv/community-repos -> findings 20 before; speedy-sglang, A0, A05 and next UNPUSHED/NO-UPSTREAM findings are gone.
NUMBERS: none
OPEN / HYPOTHESIS: Remaining speedy findings.
- DIRTY speedy-luni-sglang-rtx6000 (4 files): other runs' live work in the shared tree (plan.yaml, task_003/004/020.md, container/run.sh). I did not touch them.
- DIRTY speedy-wt/recipe-E (1 file) and recipe-T006b (2 files): active worktrees, so I did not remove them or commit their dirty files.
- SHALLOW speedy-luni-sglang-rtx6000, speedy-sglang, speedy-sm120-engine-refs: shallow clones. I did not unshallow them.
Acceptance (no findings) is therefore not met. The owner or the owning runs should commit or discard the dirty files and decide whether to unshallow.
Side effect: `git push --tags` also pushed the upstream release tags (v0.5.x, v1.0.0 and others) to origin thomasdenk79-cyber/sglang.
