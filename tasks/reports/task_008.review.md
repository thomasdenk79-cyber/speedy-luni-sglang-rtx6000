TASK: T008  REVIEW: PASS

P0: none
P1: none
P2: none. Initial worktree cleanup and reason-preservation findings were fixed before final validation; cleanup failure now leaves the ticket hold-rework rather than allowing push.
P3: none

CHECKS:
- python3 -m unittest discover -s tests -v -> 46 passed
- python3 -m unittest -v tests.test_dispatch -> 32 passed
- python3 -m py_compile tools/dispatch.py tests/test_dispatch.py -> passed
- git diff --check -> passed
- python3 tools/dispatch.py run T008 --dry-run -> /srv/community-repos/speedy-wt/tkt-T008 shown
- staged-deletion regression -> passed
- merge-conflict and missing-worktree regressions -> passed
