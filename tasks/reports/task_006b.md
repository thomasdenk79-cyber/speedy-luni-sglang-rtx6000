TASK: T006b  STATUS: DONE
COMMITS: /srv/community-repos/speedy-wt/recipe-T006b wip/p16/T006b a06a3e5 tools/dispatch.py tests/test_dispatch.py tasks/README.md
EVIDENCE: tools/dispatch.py; tests/test_dispatch.py; tasks/README.md
CHECKS: python3 -m unittest -v tests/test_dispatch.py -> 6 tests passed; python3 -m py_compile tools/dispatch.py tests/test_dispatch.py -> passed; python3 tools/dispatch.py status -> passed; python3 tools/dispatch.py next -> passed; python3 tools/dispatch.py run T004 --dry-run -> passed; git diff --check -> clean
NUMBERS: 6 unit tests; continuous CPU slots=--max-parallel; GPU slots=1; idle sleep=60 s
OPEN / HYPOTHESIS: none
