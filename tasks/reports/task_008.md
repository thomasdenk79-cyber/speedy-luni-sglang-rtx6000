TASK: T008  STATUS: DONE
COMMITS: speedy-luni-sglang-rtx6000 tkt/T008 2522f11 30e8123 tools/dispatch.py tests/test_dispatch.py tasks/README.md tasks/reports/task_008.md tasks/reports/task_008.review.md
EVIDENCE: tools/dispatch.py; tests/test_dispatch.py; tasks/README.md
CHECKS: python3 -m unittest discover -s tests -v -> 39 tests passed; python3 -m unittest -v tests.test_dispatch -> 25 tests passed; python3 -m py_compile tools/dispatch.py tests/test_dispatch.py -> passed; git diff --check -> passed; python3 tools/dispatch.py run T008 --dry-run -> /srv/community-repos/speedy-wt/tkt-T008 shown
NUMBERS: 39 full tests; 25 dispatcher tests; no benchmark or GPU work; staged-deletion regression passed
OPEN / HYPOTHESIS: none. Ticket execution and review use /srv/community-repos/speedy-wt/tkt-<ID>; status writes stay in the main checkout through its locked helper; DONE merges tkt/<ID> with --no-ff, handles merge conflicts and worktree cleanup, and excludes foreign staged deletions from ticket commits.
