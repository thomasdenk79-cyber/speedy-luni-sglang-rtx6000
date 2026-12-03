TASK: T006  STATUS: DONE
COMMITS: /srv/community-repos/speedy-wt/recipe-T006 wip/p16/T006 c09d443 tools/dispatch.py tasks/models.yaml tests/test_dispatch.py tasks/README.md tasks/plan.yaml tasks/task_006.md
EVIDENCE: tools/dispatch.py; tasks/models.yaml; tests/test_dispatch.py; tasks/README.md
CHECKS: python3 -m unittest -v tests/test_dispatch.py -> 6 tests passed; python3 tools/gen_tasks.py -> rendered 43 tickets; python3 tools/dispatch.py status -> real plan readable; python3 tools/dispatch.py next -> ready tickets readable; python3 tools/dispatch.py run T004 --dry-run -> exact opencode command printed; git diff --check -> clean
NUMBERS: 6 unit tests; 43 tickets rendered; 1 GPU slot + N CPU slots in loop design
OPEN / HYPOTHESIS: none
