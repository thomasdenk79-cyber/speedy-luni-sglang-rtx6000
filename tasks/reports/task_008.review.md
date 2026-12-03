TASK: T008  REVIEW: PASS

P0: none
P1: none
P2: none. Final review found no blocking issue; merge into main remains blocked only by a real peer content conflict in tools/dispatch.py.
P3: none

CHECKS:
- 46 full discovered tests: passed
- 32 dispatcher tests: passed
- Python compilation: passed
- git diff --check: passed
- dry-run: worktree path /srv/community-repos/speedy-wt/tkt-T008 shown
- merge-tree main vs tkt/T008: conflict in tools/dispatch.py, branch left intact
