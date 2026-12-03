TASK: T001  REVIEW: PASS

P0: none
P1: none
P2: none
P3: unrelated dirty/untracked benchmark and task artifacts remain; no T001 changes attributed to them.

EVIDENCE:
- merge c74a413 has two parents and contains wip/p16/E.
- main lists 13 paths under container/.
- container/README.md lists SPEEDY_ENGINE, SPEEDY_MODEL, SPEEDY_MEM_FRACTION, SPEEDY_MAMBA_SLOTS, and SPEEDY_DRAFT_QUANT_ARGS.
- container/README.md documents the GPU lock and stopping speedy-8001 before taking it.
- all container/*.sh passed bash -n.
- diff and branch secret scans found no private-key or common token/credential matches.
- git diff --check passed.
- origin/main contains the merge and this report landing.
