# v3 idiot-proof task list (2026-12-04)

## Binding execution order (Astra review)

V IDs are stable ticket labels; section numbering is not the dependency graph. Execute in this order and stop before the next milestone on a blocker:

| Order | Tickets | Milestone |
|---:|---|---|
| 1 | V01-V06 | gates, edition/oracles, exact launcher, negative tests |
| 2 | V07, V08 | first explicit NVFP4-target/FP8-draft device-only boot and pinned test baseline |
| 3 | V10, V16, V11, V14 | FP4-Local loader/shard ownership, NVFP4/QSA capacity/correctness, prioritized firing-path fixes |
| 4 | V09, V18, V19 | frozen device-only reference, edition isolation, fixed quality plus actual C12 admission |
| 5 | V12, V13 | CPU format then mixed-format L2 transfer/restore, with disk disabled |
| 6 | V15 | remaining exact speed work only after correctness baseline and path profiling |
| 7 | V17, V20 | three-arm kernel A/B and integrated serialized speed campaign |
| 8 | V21 | file L3 correctness reference |
| 9 | V24 | NIXL POSIX qualification, separate from file |
| 10 | V22, V23 | independent review, protected-ref landing and remote read-back |

The dispatcher cannot safely add these V IDs to `tasks/plan.yaml`: `gen_tasks.py` converts `V01` and existing `T001` to the same `task_001.md`, while dispatcher report paths do the same. Keep this list as the v3 dependency graph until IDs/files are namespaced. Do not manually edit the executable T plan to collide with V tickets.

## Common executor rules

- Worktree: `/srv/community-repos/speedy-wt/judge-gates` for notes; engine: `/srv/community-repos/speedy-wt/V3`.
- Do not use `/srv/community-repos/speedy-luni-sglang-rtx6000` as a working tree. The shared dirty tree is out of scope.
- One GPU job at a time. Hold one `flock -o /srv/llm-cache/speedy/gpu.lock` over launch, readiness, every request, benchmark and evidence capture; do not release it between detached startup and smoke.
- `normal` is the only production edition. No `super`, `hyper`, `hyperpro`, `hyperloop`, `minigun`, RadixArk or alternate checkpoint unless the task names a separate experimental lane.
- Never set `done`: the physical review/merge/push path must transition it after PASS. Reports use `BLOCKED` or `HOLD-REWORK` on any stop condition.
- Preserve failures and family branches. Never reset, force-push, delete a branch, or turn a speed miss into `DROP`.
- Engine commits carry one `Family: QFN-...` trailer. Diagnostic-only commits are forbidden from `speedy/next`/`speedy/main`.
- Commit identity for task implementation: `Thomas Denk <thomas.denk@siemens.com>` plus `Co-authored-by: mai-code-2 <noreply@github.com>`.

## V-PTXAS - NVFP4 GEMV PTX assembler compatibility

- CPU repro and dump: `tools/repro/ptx_e2m1x2_repro.py`. Triton 3.7.1 emits
  `.target sm_120a` and uses the Blackwell assembler knob
  `TRITON_PTXAS_BLACKWELL_PATH`; `TRITON_PTXAS_PATH` alone is not consulted for SM120.
- The image's bundled ptxas 12.8.93 rejects Triton's PTX 9.0 as unsupported, and CUDA
  13.0.88 rejects `cvt.rn.bf16x2.e2m1x2` with `Unexpected instruction types specified for 'cvt'`.
- `tools/fetch-ptxas.sh` pins `nvidia_cuda_nvcc==13.5.37` wheel SHA-256
  `f5c4f7ead5d964fb4af42bbf1e6d3ec3c1e6e9d83b53749f691d387e7fcaa3a7` and
  idempotently extracts `/srv/llm-cache/speedy/toolchain/cuda-13.x/bin/ptxas`.
  With that Blackwell assembler, Triton emits PTX 9.5 and compiles the repro to a cubin.
  Offline matrix: PTX 9.2 is accepted for `sm_120a` and `sm_120f`, but not `sm_120`.
- GPU numeric proof passed with the 13.5.37 Blackwell assembler:
  `MATCH: max_abs_diff=0 bitwise=True`.
- `tools/fetch-cuda-toolchain.sh` assembles the same compiler line 13.5.37 into
  `/srv/llm-cache/speedy/toolchain/cuda-13.5` from SHA-256-pinned NVIDIA wheels:
  `nvidia-cuda-nvcc`, `nvidia-cuda-runtime`, `nvidia-cuda-crt`, `nvidia-nvvm`,
  and the current `nvidia-cuda-cccl` 13.3.5.0.6 headers. It provides the standard
  `bin/nvcc`, `bin/ptxas`, `nvvm/bin/cicc`, `include/`, `lib64/`, and CUDA target
  symlinks needed by nvcc.
- CPU-only proof inside `speedy-sglang-base:latest` with g++ 13.3 built the low-M MoE
  extension to a 3,243,160-byte `.so`; the compiler emitted `sm_120a` cubins without
  the PTX 9.2 error. `readelf` showed no direct cudart dependency: the extension links
  PyTorch/`c10`, while those existing torch 2.13+cu130 libraries resolve `libcudart.so.13`.
  The GPU unit test exists at `test/srt/layers/test_sm120_lowm_moe.py`; its large tensor
  path and the short route-only GPU check remain pending because another owner session
  now operates the shared production/benchmark GPU.
- `container/run-v3.sh` mounts the complete toolchain read-only when present and sets
  `CUDA_HOME`, `CUDACXX`, `PATH`, and `TRITON_PTXAS_BLACKWELL_PATH`. CUDA_HOME is also
  intentional for FlashInfer/SGLang C++ and Triton-adjacent JIT builds, not only low-M MoE.
  With either `SGLANG_SM120_LOWM_MOE` enabled or `SGLANG_NVFP4_GEMV_PTX` not explicitly
  disabled, startup fails closed if any required toolchain component is absent.

## V01 - Install and prove the engine pre-push hook

- **Preconditions:** `/srv/community-repos/speedy-sglang` exists; hook source is tracked; executor has no engine changes in this task.
- **Commands:**
  ```bash
  install -m 0755 scripts/engine-pre-push /srv/community-repos/speedy-sglang/.git/hooks/pre-push
  cmp scripts/engine-pre-push /srv/community-repos/speedy-sglang/.git/hooks/pre-push
  test -x /srv/community-repos/speedy-sglang/.git/hooks/pre-push
  python3 scripts/family_gate.py check
  ```
- **Expected output:** `cmp` is silent, `test` exits 0, and `family_gate: OK (N families)`.
- **Physical gate:** installed hook byte-equals `scripts/engine-pre-push`; it guards `speedy/next`, `speedy/main`, `speedy/v3` and `speedy/v3-*`. A temp-repo negative push proves invalid revisions/missing trailers fail on v3.
- **Done criteria:** hook present/executable and register valid; evidence records `sha256sum` of source and installed hook.
- **Stop/escalate:** missing common Git directory, different destination hash, or hook syntax failure. Report `BLOCKED`; do not copy by symlink.
- **Reviewer:** cheap independent gate reviewer.

## V02 - Freeze v3 and T1/A05 identities

- **Preconditions:** V01 complete; remote access is available; no engine write or GPU job.
- **Commands:**
  ```bash
  git -C /srv/community-repos/speedy-wt/V3 status --short
  git -C /srv/community-repos/speedy-wt/V3 fetch origin --tags
  git -C /srv/community-repos/speedy-wt/V3 fetch donor flash-next-fast --tags
  git -C /srv/community-repos/speedy-wt/V3 rev-parse HEAD
  git -C /srv/community-repos/speedy-wt/V3 branch --show-current
  git -C /srv/community-repos/speedy-wt/V3 rev-parse donor/flash-next-fast
  git -C /srv/community-repos/speedy-wt/V3 merge-base --is-ancestor 6398fe0a08c HEAD
  git -C /srv/community-repos/speedy-wt/V3 rev-list --count 6398fe0a08c..HEAD
  git -C /srv/community-repos/speedy-wt/V3 ls-remote --exit-code origin refs/heads/speedy/v3
  ```
- **Expected output:** clean status; `HEAD=a75b64d10029...` unless an independently accepted follow-up is documented; branch `speedy/v3`; donor resolves the fetched v3 tip; ancestor command exits 0; count is 32 for the supplied base.
- **Physical gate:** full HEAD and `origin/speedy/v3` must match; donor base must be ancestor.
- **Done criteria:** identity JSON/summary names donor and SGLang base, 32 picks, full SHA and skipped commits.
- **Stop/escalate:** dirty engine, missing donor ref, donor not ancestor, count mismatch, or remote mismatch.
- **Reviewer:** cheap identity reviewer.

## V03 - Implement `tools/v3-preflight.sh`

- **Preconditions:** V02 identity is recorded; no GPU or container launch yet.
- **Commands:**
  ```bash
  test -x tools/v3-preflight.sh
  tools/v3-preflight.sh --help
  SPEEDY_GPU_LOCK_HELD=1 \
    tools/v3-preflight.sh \
      --engine /srv/community-repos/speedy-wt/V3 \
      --expect-sha a75b64d10029
  python3 -m pytest -q test/test_v3_preflight.py
  bash -n tools/v3-preflight.sh
  git diff --check
  ```
- **Expected output:** help documents every flag; final line `v3-preflight: OK`; tests pass; no shell/diff errors.
- **Physical gate:** script must fail for dirty/untracked source, wrong `--expect-sha`, missing assembled FlashInfer/Cake/Rust imports, missing worker startup identity, `MAX_JOBS>2`, insufficient peak headroom, checkpoint/edition mismatch, or absent held GPU lock. Candidate runs may use a pushed candidate ref; requiring the candidate already on `origin/speedy/v3` is circular.
- **Done criteria:** specification becomes executable; negative tests cover every refusal and leave no container running.
- **Stop/escalate:** any check is observational instead of fail-closed; no "warning-only" path is allowed for the listed fields.
- **Reviewer:** cheap tooling reviewer plus one manual shell review.

## V04 - Add fixed v3 quality fixtures and gate

- **Preconditions:** V03 passes; fixture language and schema are owner-approved.
- **Commands:**
  ```bash
  test -s bench/quality/v3-prompts.jsonl
  test -s bench/quality/tool-call-schema.json
  sha256sum bench/quality/v3-prompts.jsonl bench/quality/tool-call-schema.json
  tools/v3-quality-gate.sh --self-test
  python3 -m pytest -q test/test_v3_quality_gate.py
  git diff --check
  ```
- **Expected output:** nonempty pinned files; `self-test: OK`; CJK-leak, malformed JSON, 47/48, wrong-SHA and missing-identity negative fixtures are rejected; positive fixture passes.
- **Physical gate:** production invocation must require one expected SHA, valid `benchmark-identity.json`, 48/48 at C1/2/4/6/8/10/12, CJK leak count 0, and all required tool calls schema-valid.
- **Done criteria:** raw prompts/outputs, counts and fixture hashes are retained; no mock path can produce qualified evidence.
- **Stop/escalate:** prompt/schema hash is generated on every run, model output is rewritten, or validation accepts partial levels.
- **Reviewer:** independent quality reviewer.

## V05 - Test existing gate interactions

- **Preconditions:** V01, V03, V04 complete; no live GPU server needed.
- **Commands:**
  ```bash
  python3 scripts/family_gate.py check
  python3 -m pytest -q test/test_dispatch.py test/test_family_gate.py test/test_bench_guards.py
  tools/bench-run.sh --help | grep -- '--expect-sha REV'
  python3 -m py_compile tools/dispatch.py scripts/family_gate.py
  git diff --check
  ```
- **Expected output:** register OK, unit tests pass, help shows required `--expect-sha`, Python and diff checks are silent/pass.
- **Physical gate:** `tools/dispatch.py` keeps `awaiting_review` until review PASS + merge + pushed ref; benchmark wrapper rejects a live run without matching SHA.
- **Done criteria:** negative gate evidence is linked; no test uses a mock result as qualification.
- **Stop/escalate:** any dispatcher test permits `done` early or live benchmark without identity.
- **Reviewer:** cheap gate reviewer.

## V06 - Prove no-GPU first-boot command

- **Preconditions:** V03 passes; exact dependencies/image are present. No container starts in this task.
- **Commands:**
  ```bash
  bash -n container/run-v3.sh
  SPEEDY_ENGINE=/srv/community-repos/speedy-wt/V3 \
  SPEEDY_EDITION=normal SPEEDY_MAX_JOBS=2 \
  tools/v3-preflight.sh --engine /srv/community-repos/speedy-wt/V3 --expect-sha a75b64d10029 --dry-run
  ```
- **Expected output:** `v3-preflight: DRY-RUN OK`, resolved image/checkpoint/SHA, no `podman run` invocation.
- **Physical gate:** dry run emits one exact command line and rejects missing/extra edition flags before container creation.
- **Done criteria:** command lists `MAX_JOBS=2`, FP4-Local checkpoint, NVFP4 KV and normal edition; reviewer signs dry-run identity.
- **Stop/escalate:** dry run changes state, starts a container, or omits effective env/argv.
- **Reviewer:** cheap launch reviewer.

## V07 - Qualify exact normal first boot (device-only)

- **Preconditions:** V01-V06 PASS; candidate port 30001 is unused; exact engine/image/dependency identity is pinned. The 1.2 M device floor is not required to attempt the boot.
- **Commands:**
  ```bash
  mkdir -p bench/runs/$(date -u +%F)-v3-first-boot
  flock -o /srv/llm-cache/speedy/gpu.lock env \
    SPEEDY_ENGINE=/srv/community-repos/speedy-wt/V3 SPEEDY_EXPECT_SHA=a75b64d10029 \
    SPEEDY_NAME=speedy-v3-candidate SPEEDY_PORT=30001 SPEEDY_EDITION=normal \
    SPEEDY_MAX_JOBS=2 SPEEDY_HICACHE_GB=0 \
    LAB_KV_DTYPE=nvfp4 LAB_DRAFT_KV_DTYPE=fp8_e4m3 \
    bash -c '
      tools/v3-preflight.sh --engine "$SPEEDY_ENGINE" --expect-sha "$SPEEDY_EXPECT_SHA" \
        --hicache-host-gib 0 --hicache-file-gib 0 && \
      container/run-v3.sh && \
      curl -fsS --retry 60 --retry-delay 2 -m10 http://127.0.0.1:30001/health && \
      curl -fsS -m10 http://127.0.0.1:30001/v1/models >/dev/null && \
      tools/v3-quality-gate.sh --mode smoke --requests 20 \
        --container speedy-v3-candidate --url http://127.0.0.1:30001 \
        --expect-sha "$SPEEDY_EXPECT_SHA" && \
      podman logs --tail 1000 speedy-v3-candidate \
        >bench/runs/'"$(date -u +%F)"'-v3-first-boot/server.log
    '
  ```
- **Expected output:** one lock covers launch through evidence; launcher prints candidate settings and exits; 20/20 succeeds; log records NVFP4 target, FP8 draft, Cake, no HiCache and no traceback/OOM.
- **Physical gate:** `container/run-v3.sh` refuses dirty/wrong identity, MAX_JOBS>2, existing candidate name and nonzero NVFP4 HiCache without explicit proof override; full worker identity is captured before requests and after smoke.
- **Done criteria:** 20 fixed requests finish 20/20. Record actual admitted requests and device KV; a lower capacity/OOM becomes a blocker for V11 repair, not a launch-flag workaround.
- **Stop/escalate:** preflight fail, compatibility error, OOM, forbidden fallback, wrong edition/checkpoint, lock released before evidence, or any traceback.
- **Reviewer:** engine owner reviewer; no self-review.

## V08 - Reconfirm the pinned unit manifest and environment origin

- **Preconditions:** V07 exact worker identity is stored; owner-approved unit manifest, interpreter and import roots are pinned; engine remains clean.
- **Commands:**
  ```bash
  test -s bench/tests/v3-unit-manifest.txt
  git -C /srv/community-repos/speedy-wt/V3 status --porcelain
  python3 scripts/family_gate.py check
  mkdir -p bench/runs/$(date -u +%F)-v3-unit
  set -o pipefail
  /opt/speedy/venv/bin/python -m pytest -q \
    $(sed -e '/^[[:space:]]*#/d' -e '/^[[:space:]]*$/d' bench/tests/v3-unit-manifest.txt) \
    2>&1 | tee bench/runs/$(date -u +%F)-v3-unit/unit.log
  /opt/speedy/venv/bin/python -m pytest -q <known-order-dependent-test-id> \
    >bench/runs/$(date -u +%F)-v3-unit/isolated.log
  ```
- **Expected output:** manifest reports the 283/9 owner baseline with exactly 8 known failure IDs/signatures; the ninth order-dependent ID passes isolated; package origins and exact SHA are logged.
- **Physical gate:** test manifest/interpreter/import roots are immutable; a whole-tree host pytest run is never treated as evidence. Any new or changed failure blocks.
- **Done criteria:** raw IDs/signatures, isolated result, runtime/package origins and SHA are attached.
- **Stop/escalate:** manifest or `<known-order-dependent-test-id>` is unresolved, count/signature differs, or package origin is outside V3/the assembled FI tree.
- **Reviewer:** independent unit reviewer.

## V09 - Freeze the device-only reference at C1-C12

- **Preconditions:** V10, V11 and prioritized V14 fixes PASS; V08 baseline is accepted; server is an exact 12-seat preset (or documented 16-seat preset) with graph/adaptive/Mamba slots sufficient for observed concurrency.
- **Commands:**
  ```bash
  SHA=$(git -C /srv/community-repos/speedy-wt/V3 rev-parse HEAD)
  flock -o /srv/llm-cache/speedy/gpu.lock \
    tools/bench-run.sh --container speedy-v3-candidate --url http://127.0.0.1:30001 \
      --model qwen3.8-flash-next --label v3-normal-device-control \
      --levels 1,2,4,6,8,10,12 --repeat 3 --cache-state cold --expect-sha "$SHA"
  ```
- **Expected output:** every one of the seven loads is 48/48 in every repeat (1,008 requests total); C12 records 12 simultaneous admitted requests and no queue/retraction/graph miss; identity matches `$SHA` before and after.
- **Physical gate:** wrapper rejects dirty/untracked, mismatched, foreign URL, stale-start, hash-drift, mock or partial evidence. `normal`, FP4-Local, NVFP4 target and FP8 draft are in effective worker identity.
- **Done criteria:** this becomes the frozen v3 device-only exactness reference; T1 on matching assets is a separate whole-stack yardstick, and donor `6398fe0` FP8-KV normal is context only.
- **Stop/escalate:** any repeat below 48/48, C12 queueing on an 8-slot server, mixed cold/warm state, donor checkpoint mismatch, or identity ambiguity.
- **Reviewer:** performance gate reviewer.

## V10 - Land `F-FP4LOCAL` loader hardening

- **Preconditions:** V07/V08 PASS; family branch from the accepted boot head; owner-pinned test manifest and source patches for CSF/PLE/`modelopt_mixed` exist.
- **Commands:**
  ```bash
  test -s bench/tests/v3-fp4local-tests.txt
  git switch -c feat/QFN-V3-FP4LOCAL-fp4local
  # implement one PR-shaped family commit here
  /opt/speedy/venv/bin/python -m pytest -q \
    $(sed -e '/^[[:space:]]*#/d' -e '/^[[:space:]]*$/d' bench/tests/v3-fp4local-tests.txt)
  CHANGED=$(git diff --name-only -- '*.py'); test -z "$CHANGED" || /opt/speedy/venv/bin/python -m py_compile $CHANGED
  git diff --check
  git -C /srv/community-repos/speedy-wt/V3 status --short
  ```
- **Expected output:** focused tests pass; empty/valid compile list with no error; diff check silent.
- **Physical gate:** family commit has `Family: QFN-V3-FP4LOCAL`; failure-atomic loader and no duplicate steady-state weights; engine hook applies on landing.
- **Done criteria:** CPU layout/rollback proof, 20/20 live smoke, route counters, paired quality, ABBA; reviewer writes PASS with evidence.
- **Stop/escalate:** alternate checkpoint, retained duplicate population, wrong scale shape, silent loader fallback, or any PLE host-table mismatch.
- **Reviewer:** loader/kernel reviewer, independent from executor.

## V11 - Land `F-NVFP4KV` memory and QSA correctness

- **Preconditions:** V10/V16 accepted; `F-NVFP4KV` design reviewed; pinned source SHAs and an owner-approved QSA/memory test manifest exist.
- **Commands:**
  ```bash
  test -s bench/tests/v3-nvfp4kv-tests.txt
  git switch -c feat/QFN-V3-NVFP4KV-qsa-memory
  # port #55385, b7df0693ff5 and 8bb2512d895 once in this family
  /opt/speedy/venv/bin/python -m pytest -q \
    $(sed -e '/^[[:space:]]*#/d' -e '/^[[:space:]]*$/d' bench/tests/v3-nvfp4kv-tests.txt)
  git diff --check
  git commit -m 'nvfp4: close v3 KV metadata and graph lifetime gaps' \
    -m 'Family: QFN-V3-NVFP4KV'
  ```
- **Expected output:** targeted tests pass; one family stack commit/trailer; no dequant-full-pool call in the tested metadata route.
- **Physical gate:** no full value read for `get_v_head_dim`; graph/page-table capacity tests at allocated rows; eager/captured/reused-slot parity.
- **Done criteria:** byte ledger and startup allocation trace exist; the original effective profile boots or records a concrete allocator blocker to continue repairing; 1.2 M is required before V09 LKG, not before fixing the demonstrated boot defect.
- **Stop/escalate:** scratch lifetime/OOB, NaN, full-pool dequant, or a proposed launch-flag/memory-reserve workaround in place of the ownership fix.
- **Reviewer:** memory/QSA reviewer.

## V12 - Define and test mixed-format L2 record bytes on CPU

- **Preconditions:** V11 and frozen V09 device-only LKG exist; `5ca80542911` refusal path and owner-approved HiCache test manifest are pinned; no disk backend/GPU required.
- **Commands:**
  ```bash
  test -s bench/tests/v3-l2-tests.txt
  git switch -c feat/QFN-V3-HICACHE-NVFP4-L2-format
  /opt/speedy/venv/bin/python -m pytest -q \
    $(sed -e '/^[[:space:]]*#/d' -e '/^[[:space:]]*$/d' bench/tests/v3-l2-tests.txt)
  git diff --check
  ```
- **Expected output:** target NVFP4 + scales, independent FP8 draft, QSA, Mamba/GDN, PLE short-conv/n-gram and MTP fixtures round-trip; corrupt/truncated/unknown-layout cases fail.
- **Physical gate:** no homogeneous-row assumption; typed byte strides/layer mapping; pending keys+MRoPE are slot state; no dequantizing getter. Unknown/missing state is a miss.
- **Done criteria:** format fixtures have pinned hashes; exact byte/state oracles and 10 GiB peak ledger are defined before GPU tests.
- **Stop/escalate:** one omitted sidecar/state, generic scale swizzle, pending ring serialized per token, or partial publish.
- **Reviewer:** storage/state reviewer.

## V13 - Qualify 10 GiB mixed-format L2 before disk

- **Preconditions:** V12 CPU proof PASS; V09 exact device-only reference available; file/NIXL variables are zero/unset; GPU quota reserved.
- **Commands:**
  ```bash
  export SPEEDY_HICACHE_GB=0
  /opt/speedy/venv/bin/python -m pytest -q \
    $(sed -e '/^[[:space:]]*#/d' -e '/^[[:space:]]*$/d' bench/tests/v3-l2-tests.txt)
  flock -o /srv/llm-cache/speedy/gpu.lock \
    tools/v3-l2-proof.sh --container speedy-v3-l2 --expect-sha "$ENGINE_SHA" \
      --host-gib 10 --disk-gib 0 --boundaries 3
  ```
- **Expected output:** three eviction/reload boundaries match bytes/state/logits/acceptance/greedy continuation across partial accept, COW, cancel and slot reuse; disk calls are zero.
- **Physical gate:** actual 10 GiB reservation, page-up and staging ledger stay bounded; pending state is empty/rebuilt or carried to a safe boundary; load failure never enters scheduler admission.
- **Done criteria:** 10 GiB cap plus PSS/cgroup peak/usable groups and latency counters approved; exact device+L2 rollback milestone exists.
- **Stop/escalate:** output/state mismatch, >10 GiB tier plus uncharged staging, any disk access, false hit, stale recurrent/PLE slot, or load-back/admission mismatch.
- **Reviewer:** HiCache reviewer plus state-correctness reviewer.

## V14 - Port `F-UPSTREAM-FIXES` P1 stack

- **Preconditions:** V11 core NVFP4 stable; exact source SHAs and pinned firing-path test manifest recorded; shard filtering remains V16, speed-only ports remain V15.
- **Commands:**
  ```bash
  test -s bench/tests/v3-upstream-p1-tests.txt
  git switch -c feat/QFN-V3-UPSTREAM-FIXES-p1
  # apply FI #10149/#10113 plus justified 75d24d/f028528 and approved 9461ed only
  /opt/speedy/venv/bin/python -m pytest -q \
    $(sed -e '/^[[:space:]]*#/d' -e '/^[[:space:]]*$/d' bench/tests/v3-upstream-p1-tests.txt)
  CHANGED=$(git diff --name-only -- '*.py'); test -z "$CHANGED" || /opt/speedy/venv/bin/python -m py_compile $CHANGED
  git diff --check
  git log --format='%h%n%B%n---' -n 8
  ```
- **Expected output:** targeted tests pass; every engine commit has family trailer and pinned source reference; no diagnostic subject.
- **Physical gate:** #10149 stride oracle covers unswizzled/non-aligned hidden shapes; GDN/QSA correctness tests exercise the actual route.
- **Done criteria:** 20/20 smoke, paired quality, C1-C12 ABBA, no new unit failure, reviewer PASS.
- **Stop/escalate:** clean cherry-pick is insufficient due to v3 layout conflict, route does not fire, source fix is open/rebased without pin, or result changes normal output.
- **Reviewer:** two reviewers for overlapping QSA/GDN/MoE files.

## V15 - Port P2/P3 exact prefill, verify and startup fixes

- **Preconditions:** V09 device-only reference and V13 L2 PASS; profile proves a residual path for each deferred speed port; pinned test manifest exists.
- **Commands:**
  ```bash
  test -s bench/tests/v3-upstream-p2-tests.txt
  git switch -c feat/QFN-V3-UPSTREAM-FIXES-p2
  # only profile-justified sync/verify/prefill/prewarm ports
  /opt/speedy/venv/bin/python -m pytest -q \
    $(sed -e '/^[[:space:]]*#/d' -e '/^[[:space:]]*$/d' bench/tests/v3-upstream-p2-tests.txt)
  git diff --check
  ```
- **Expected output:** all targeted tests pass; code paths contain counters for prefill/read/verify routes.
- **Physical gate:** exact prefill/verify behavior passes; no host sync is removed if a state-ordering contract is broken; startup replay does not load unintended JIT work.
- **Done criteria:** same-image ABBA plus cold/warm startup peak RAM/VRAM and first-request latency; no correctness/quality loss.
- **Stop/escalate:** output change, stale JIT key, overlap race, startup OOM or >2 JIT jobs.
- **Reviewer:** performance reviewer plus QSA/spec reviewer.

## V16 - Qualify MTP shard-only load; isolate optional H4

- **Preconditions:** V07/V08 PASS; actual indexed shard set, existing `1594cd59914`, MTP index plan and `47377f1de5d` are pinned; H4 is not normal.
- **Commands:**
  ```bash
  test -s bench/tests/v3-mtp-tests.txt
  git switch -c feat/QFN-V3-H4-MTP-shard-load
  # compare existing shard selection before porting; keep shipped draft head in normal
  /opt/speedy/venv/bin/python -m pytest -q \
    $(sed -e '/^[[:space:]]*#/d' -e '/^[[:space:]]*$/d' bench/tests/v3-mtp-tests.txt)
  ```
- **Expected output:** selected-shard test proves missing/extra shard handling; normal uses shipped draft head only.
- **Physical gate:** header/key filter runs before allocation; normal and H4 evidence are separate edition/cache keys.
- **Done criteria:** startup/RAM improves or is neutral with exact outputs; normal acceptance not regressed; H4 results remain experimental.
- **Stop/escalate:** missing draft key, accidental H4 normal enablement, graph buffer mismatch or changed output reported as exact.
- **Reviewer:** MTP loader reviewer.

## V17 - Three-arm A/B for retained own kernels

- **Preconditions:** V09/V13/V15 PASS; pinned retained-kernel inventory includes four held SM120 commits plus dense prefill and other candidates; `SGLANG_SM120_LOWM_MOE` control is available only as an independent arm.
- **Commands:**
  ```bash
  test -s bench/tests/v3-own-kernel-tests.txt
  git switch -c feat/QFN-V3-OWN-KERNELS-ab
  /opt/speedy/venv/bin/python -m pytest -q \
    $(sed -e '/^[[:space:]]*#/d' -e '/^[[:space:]]*$/d' bench/tests/v3-own-kernel-tests.txt)
  # Three arms: normal CUTLASS, donor low-M alone, own runner.
  # Sweep M=1,8,16,32,512,513,8192 with expected route counters.
  ```
- **Expected output:** numeric/lifetime tests pass; each arm records expected routes by shape, including unsupported/domain-zero counts, for balanced/skewed/masked cases.
- **Physical gate:** generic fallback or 0 expected-route invocations invalidates only that arm; identity mismatch invalidates the campaign. Donor low-M is alone, off in normal, and never stacked by assumption.
- **Done criteria:** same-image ABBA gives exact component/end-task parity and useful C1/C4/C8/C12 result; non-winners remain OFF/HOLD-REWORK with hypothesis/next proof.
- **Stop/escalate:** NaN/Inf, bad routing/finalize scale, OOB/workspace race, >512 failure, or no route proof.
- **Reviewer:** two kernel reviewers; one checks correctness, one performance identity.

## V18 - Isolate and verify editions

- **Preconditions:** V09 normal control; edition manifest implementation exists.
- **Commands:**
  ```bash
  tools/v3-preflight.sh --engine /srv/community-repos/speedy-wt/V3 \
    --expect-sha "$ENGINE_SHA" --edition normal --dry-run
  python3 -m pytest -q test/test_editions.py
  grep -R -nE 'PRUNE_TAU|d4_rht|H22|ThinkingCap|MXFP4|hyperloop|minigun' \
    bench/runs/$(date -u +%F)-v3-normal-device-control || true
  ```
- **Expected output:** normal dry run passes; edition tests pass; grep finds no experimental feature in normal benchmark identity.
- **Physical gate:** normal allowlist rejects every output/capacity-changing feature and uses a distinct cache/evidence key.
- **Done criteria:** other editions have explicit separate manifests and cannot satisfy normal ACCEPT evidence.
- **Stop/escalate:** any experimental flag is active or omitted variables are inferred as an edition.
- **Reviewer:** configuration reviewer.

## V19 - Run paired quality, CJK and tool-call gates

- **Preconditions:** V09 frozen control and V18 edition proof pass; worker startup identity is available before accuracy traffic.
- **Commands:**
  ```bash
  SHA=$(git -C /srv/community-repos/speedy-wt/V3 rev-parse HEAD)
  flock -o /srv/llm-cache/speedy/gpu.lock bash -c '
    tools/acc-run.sh --container speedy-v3-candidate --url http://127.0.0.1:30001 \
      --model qwen3.8-flash-next --label v3-rc-accuracy \
      --checkpoint /srv/llm-models/Qwen3.8-Flash-Next-FP4-Local \
      --gsm8k-n 250 --mmlu-n 250 && \
    tools/v3-quality-gate.sh --container speedy-v3-candidate --expect-sha '"$SHA"' \
      --url http://127.0.0.1:30001 \
      --bench-root bench/runs/'"$(date -u +%F)"'-v3-normal-device-control \
      --accuracy-root bench/runs/'"$(date -u +%F)"'-v3-rc-accuracy
  '
  ```
- **Expected output:** paired per-item 250+250 results, CJK forbidden-prompt count 0, all required tool name/args/schema valid, NIAH/long-prefill/mixed-load gates pass, and V09 has 48/48 in every repeat; final `v3-quality-gate: OK`.
- **Physical gate:** worker/endpoint identity is checked before and after; engine SHA, not notes SHA, binds accuracy. Wrong/foreign URL, hash drift, mock, partial level, malformed tool call or CJK leak exits nonzero.
- **Done criteria:** raw fixed prompts/outputs, paired item IDs/errors, speed linkage and thresholds are retained; independent reviewer approves exactness.
- **Stop/escalate:** any quality failure. No post-processing, prompt weakening or tolerance change in the same task.
- **Reviewer:** quality reviewer independent from accuracy executor.

## V20 - Prove speed, startup and capacity

- **Preconditions:** V09/V13/V15/V17/V19 PASS; no known blocker; exact normal candidate, same-image parent, and actual 12/16-seat concurrency preset are pinned.
- **Commands:**
  ```bash
  SHA=$(git -C /srv/community-repos/speedy-wt/V3 rev-parse HEAD)
  flock -o /srv/llm-cache/speedy/gpu.lock \
    tools/bench-run.sh --container speedy-v3-candidate --url http://127.0.0.1:30001 \
      --model qwen3.8-flash-next --label v3-rc-speed \
      --levels 1,2,4,6,8,10,12 --repeat 3 --cache-state cold --expect-sha "$SHA"
  ```
- **Expected output:** 48/48 for all seven loads in every repeat, observed C12 admission and no queueing; report includes cold/warm, startup, predicted/allocated device RAM/VRAM, route counters and same-day A/A plus parent ABBA.
- **Physical gate:** C1/C4/C8 >=98% of corresponding same-day matching-asset T1, target 400/694/825; device KV >=1,200,000; donor-v3 numbers remain separate context.
- **Done criteria:** one metric miss creates HOLD-REWORK with a profile/root-cause hypothesis; all metrics and identity approved by reviewer.
- **Stop/escalate:** below 98%, queueing masquerading as C10/C12, OOM, fallback, missing route, or host free memory below safe headroom.
- **Reviewer:** performance reviewer plus architecture judge.

## V21 - Qualify file L3 as the durable correctness reference

- **Preconditions:** V13 L2 and V20 PASS; exact normal engine; 200 GiB backend footprint reserve; NIXL disabled.
- **Commands:**
  ```bash
  SHA=$(git -C /srv/community-repos/speedy-wt/V3 rev-parse HEAD)
  flock -o /srv/llm-cache/speedy/gpu.lock \
    tools/v3-hicache-file-proof.sh --container speedy-v3-file --expect-sha "$SHA" \
      --host-gib 10 --file-gib 200 --pressure-minutes 120 --restart-count 1
  ```
- **Expected output:** grouped records publish manifest last, flush+file/directory fsync before ACK, durable restart hit and cold recompute parity; final `hicache-file-proof: OK`.
- **Physical gate:** 200 GiB footprint/usable payload are separate; hard tests for ENOSPC, duplicate writer, eviction while read and kill before/after commit pass with no false hit.
- **Done criteria:** 2-hour pressure, checksums, quota, orphan cleanup, host/GPU-cold reads and restart equivalence are independently approved.
- **Stop/escalate:** output difference, interrupted/undurable write, corrupt/partial record admitted, over-quota, or restart miss treated as hit.
- **Reviewer:** file-backend/storage reviewer.

## V24 - Qualify NIXL POSIX separately

- **Preconditions:** V21 file reference PASS; NIXL POSIX volume, registration/4 KiB O_DIRECT geometry and 200 GiB quota are explicit; file backend can be selected as control only.
- **Commands:**
  ```bash
  SHA=$(git -C /srv/community-repos/speedy-wt/V3 rev-parse HEAD)
  flock -o /srv/llm-cache/speedy/gpu.lock \
    tools/v3-hicache-nixl-proof.sh --container speedy-v3-nixl --expect-sha "$SHA" \
      --host-gib 10 --file-gib 200 --pressure-minutes 120 --restart-count 1
  ```
- **Expected output:** NIXL registered-pointer/alignment checks pass; timeout/late-DMA/short-transfer cases fail closed; durable NIXL restart hit matches cold recompute; final `hicache-nixl-proof: OK`.
- **Physical gate:** polling `DONE` is insufficient: timeout and durability barrier are required. File PASS cannot satisfy this task; quota includes registered/bounce buffers.
- **Done criteria:** separate NIXL payload/latency/footprint counters, cancellation/duplicate-write tests and GPU+host-cold restart proof pass.
- **Stop/escalate:** timeout, late DMA after cancel, unregistered/misaligned pointer, O_DIRECT fallback without charged bounce, false hit, over-quota or recompute mismatch.
- **Reviewer:** NIXL/state reviewer independent from V21 reviewer.

## V22 - Independent RC review and merge

- **Preconditions:** V01-V21 and V24 relevant tasks PASS; every landed family is `ACCEPT` only with matching measured full SHA/raw artifact hashes; engine and notes worktrees are clean.
- **Commands:**
  ```bash
  git status --short --branch
  git log --format='%H%n%B%n---' origin/speedy/v3..speedy/v3
  python3 /srv/community-repos/speedy-wt/judge-gates/scripts/family_gate.py check
  python3 /srv/community-repos/speedy-wt/judge-gates/scripts/family_gate.py land \
    --engine /srv/community-repos/speedy-wt/V3 origin/speedy/v3 HEAD
  git diff origin/speedy/v3..HEAD --check
  ```
- **Expected output:** clean branch; every commit has accepted family trailer; both family checks and diff check pass.
- **Physical gate:** notes state remains `awaiting_review` until PASS exists and the **engine** candidate/integration ref plus exact tested SHA are read back remotely. A notes `main` push or “already current” result is insufficient.
- **Done criteria:** reviewer reports `TASK: <Vnn> REVIEW: PASS` with full engine SHA, raw artifact hashes and correct remote ref; dependents unblock only after engine read-back.
- **Stop/escalate:** diagnostic commit, non-ACCEPT family, missing evidence/SHA, review missing/fail, merge conflict or non-fast-forward.
- **Reviewer:** independent RC judge plus cheap cross-check.

## V23 - Push only the protected v3 branch and verify landing

- **Preconditions:** V22 PASS; origin ref fetched; local accepted SHA known; pre-push hook installed.
- **Commands:**
  ```bash
  git fetch origin --prune
  git merge-base --is-ancestor origin/speedy/v3 HEAD
  SPEEDY_NOTES_REPO=/srv/community-repos/speedy-wt/judge-gates \
    git push origin HEAD:refs/heads/speedy/v3
  git fetch origin --prune
  test "$(git rev-parse HEAD)" = "$(git rev-parse origin/speedy/v3)"
  git rev-parse --short=12 HEAD
  git status --short
  ```
- **Expected output:** push succeeds; equality test exits 0; final command prints the 12-char accepted SHA and clean status.
- **Physical gate:** engine hook accepts only ACCEPT families; command pushes `speedy/v3` only, never main; remote/local equality is mandatory.
- **Done criteria:** task report records full SHA and exact changed paths; only then dispatcher sets `done`; rollback SHA is included in release note.
- **Stop/escalate:** hook rejection, remote divergence, wrong ref, dirty tree, force required, or verification mismatch. Never force-push.
- **Reviewer:** landing/remote reviewer.
