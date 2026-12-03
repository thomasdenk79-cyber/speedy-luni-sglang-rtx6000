TASK: T028  STATUS: BLOCKED
COMMITS: <repo> <branch> <pending> <docs/concept/profile-t1-p16.md, tasks/reports/task_028.md, bench/runs/2026-12-03-task-028/*>; no T028 commit yet; peer A05 fix 316d3a7db1bb python/sglang/srt/models/qwen4_exp.py
EVIDENCE: bench/runs/2026-12-03-task-028/current-container.log; bench/runs/2026-12-03-task-028/runtime-state.txt; bench/runs/2026-12-03-task-028/podman-events.log; bench/runs/2026-12-03-task-028/engine-log.txt; bench/runs/2026-12-03-task-028/nvidia-smi.txt; docs/concept/profile-t1-p16.md; A05 python/sglang/srt/speculative/eagle_worker_v2.py:493-516; A05 serve-fast.sh:268-272
CHECKS: `podman logs speedy-prod` -> three startup attempts inspected; PLE meta-device path fixed by peer, later draft-head guard failed
CHECKS: `curl http://127.0.0.1:30000/health` -> not established during the controlled T028 window
CHECKS: B1/B4/B8/B12 50-step profiles -> NOT RUN
CHECKS: 8K prefill profile -> NOT RUN
CHECKS: kernel table coverage >=95% -> NOT MET; no valid trace
CHECKS: TOP-10 brakes with measured ms/step -> NOT MET
CHECKS: `python3 -m py_compile .t028-profile-driver.py` -> PASS before temporary driver was removed unused
CHECKS: `git diff --check -- docs/concept/profile-t1-p16.md tasks/reports/task_028.md` -> pending
NUMBERS: none valid for P16 T028; Q20 22.26 ms/step (host 15.69, sync 4.69, MoE 7.90) is retained only as an incomparable historical prior; `bench/DONOR-NVFP4-PROFILE.md` is c1/c4 at engine f9bf31a and 40 scheduler steps, not current P16 evidence
OPEN / HYPOTHESIS: PLE pinning now advances, but `SGLANG_RND_DRAFT_CTX_VOCAB=256` reaches an FP4-Local target-LM-head layout rejected by the CUDA-FP8 EAGLE guard. Retry in a coordinated GPU window with the same reviewed A05 identity, assert max-running 12 and decode graphs 1..12, then test `SGLANG_RND_DRAFT_CTX_VOCAB=0` and capture B1 first. If that fails, fix `eagle_worker_v2.py:init_lm_head()` compatibility. The `wa` run inspected here was max-running 8 / graph BS 1..8, so it cannot satisfy B12. No real tickets were dispatched. No further restart was attempted because another peer process owns the unstable `speedy-prod` lifecycle.
