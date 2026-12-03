TASK: T008  STATUS: DONE
COMMITS: speedy-luni-sglang-rtx6000 tkt/T008 b86c44e tools/dispatch.py tests/test_dispatch.py tasks/README.md tasks/reports/task_008.md tasks/reports/task_008.review.md
EVIDENCE: tools/dispatch.py; tests/test_dispatch.py; tasks/README.md
CHECKS: python3 -m unittest -v tests.test_dispatch -> 32 tests passed; python3 -m unittest discover -s tests -v -> 46 tests passed; python3 -m py_compile tools/dispatch.py tests/test_dispatch.py -> passed; git diff --check -> passed; python3 tools/dispatch.py run T008 --dry-run -> worktree path /srv/community-repos/speedy-wt/tkt-T008 shown; staged-deletion, merge-conflict, worktree reuse, and missing-worktree tests -> passed
NUMBERS: 32 dispatcher tests; 46 full discovered tests; no benchmark or GPU work; dry-run worktree path verified
OPEN / HYPOTHESIS: none. Ticket execution and review use /srv/community-repos/speedy-wt/tkt-<ID>; status writes stay in the main checkout through its locked helper; DONE merges tkt/<ID> no-ff, handles merge/conflict and worktree cleanup, and excludes foreign staged deletions from ticket commits.
