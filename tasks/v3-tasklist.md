# v3 idiot-proof task list (2026-12-04)

## Common executor rules

- Worktree: `/srv/community-repos/speedy-wt/judge-gates` for notes; engine: `/srv/community-repos/speedy-wt/V3`.
- Do not use `/srv/community-repos/speedy-luni-sglang-rtx6000` as a working tree. The shared dirty tree is out of scope.
- One GPU job at a time. Prefix every launch, smoke or benchmark with `flock -o /srv/llm-cache/speedy/gpu.lock`.
- `normal` is the only production edition. No `super`, `hyper`, `hyperpro`, `hyperloop`, `minigun`, RadixArk or alternate checkpoint unless the task names a separate experimental lane.
- Never set `done`: the physical review/merge/push path must transition it after PASS. Reports use `BLOCKED` or `HOLD-REWORK` on any stop condition.
- Preserve failures and family branches. Never reset, force-push, delete a branch, or turn a speed miss into `DROP`.
- Engine commits carry one `Family: QFN-...` trailer. Diagnostic-only commits are forbidden from `speedy/next`/`speedy/main`.
- Commit identity for task implementation: `Thomas Denk <thomas.denk@siemens.com>` plus `Co-authored-by: mai-code-2 <noreply@github.com>`.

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
- **Physical gate:** `/srv/community-repos/speedy-sglang/.git/hooks/pre-push` byte-equals `scripts/engine-pre-push`; set `SPEEDY_NOTES_REPO=$PWD` when testing it from this worktree.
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
- **Physical gate:** script must fail (nonzero) for: dirty/unpushed SHA; wrong `--expect-sha`; missing assembled FlashInfer tree/manifest; missing rust `.so` or import origin; `MAX_JOBS>2`; less than 12 GiB host RAM headroom; absent held GPU lock; checkpoint source mismatch; edition not `normal`.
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

## V07 - Qualify exact normal first boot

- **Preconditions:** V01-V06 PASS; GPU lock is available; host RAM headroom >=12 GiB; no `speedy-prod` conflict.
- **Commands:**
  ```bash
  export SPEEDY_ENGINE=/srv/community-repos/speedy-wt/V3
  export SPEEDY_EXTRA_ARGS='--quantization modelopt_mixed --moe-runner-backend flashinfer_cutlass --language-model-only'
  export LAB_KV_DTYPE=nvfp4 SPEEDY_EDITION=normal SPEEDY_MAX_JOBS=2
  flock -o /srv/llm-cache/speedy/gpu.lock env SPEEDY_GPU_LOCK_HELD=1 \
    bash -c 'tools/v3-preflight.sh --engine "$SPEEDY_ENGINE" --expect-sha a75b64d10029 && container/run-v3.sh'
  mkdir -p bench/runs/$(date -u +%F)-v3-first-boot
  curl -fsS -m10 http://127.0.0.1:30000/health
  curl -fsS -m10 http://127.0.0.1:30000/v1/models >/dev/null
  flock -o /srv/llm-cache/speedy/gpu.lock \
    tools/v3-quality-gate.sh --mode smoke --requests 20 --container speedy-prod \
      --url http://127.0.0.1:30000 --expect-sha a75b64d10029
  podman logs --tail 500 speedy-prod >bench/runs/$(date -u +%F)-v3-first-boot/server.log
  ```
- **Expected output:** preflight `OK`, launcher prints `speedy-prod <sha12>`, both HTTP checks succeed, log has no traceback/OOM/fallback into a forbidden backend.
- **Physical gate:** exact SHA/image/checkpoint/argv/edition captured before the first request; lock released only after evidence capture.
- **Done criteria:** 20 fixed smoke requests finish 20/20; KV pool count >=1.2 M if the exact baseline budget permits it; otherwise hold as memory blocker without changing flags.
- **Stop/escalate:** preflight fail, OOM, forbidden fallback, wrong edition/checkpoint or any traceback.
- **Reviewer:** engine owner reviewer; no self-review.

## V08 - Reconfirm unit baseline and environment origin

- **Preconditions:** V07 exact server identity is stored; engine remains clean.
- **Commands:**
  ```bash
  git -C /srv/community-repos/speedy-wt/V3 status --porcelain
  python3 scripts/family_gate.py check
  mkdir -p bench/runs/$(date -u +%F)-v3-unit
  set -o pipefail
  python3 -m pytest -q /srv/community-repos/speedy-wt/V3/test 2>&1 | tee bench/runs/$(date -u +%F)-v3-unit/unit.log
  grep -E 'passed|failed|error' bench/runs/$(date -u +%F)-v3-unit/unit.log | tail -n 5
  ```
- **Expected output:** 283 pass/9 fail matches the supplied baseline; the previously order-dependent failure passes when run alone; no engine dirtiness.
- **Physical gate:** eight failures match by test ID and signature to A05; a new failure blocks all later tasks.
- **Done criteria:** unit report includes runtime/package origins and exact engine SHA.
- **Stop/escalate:** test count differs unexplained, package import path is outside V3/approved assembly, or new fail appears.
- **Reviewer:** independent unit reviewer.

## V09 - Establish C1-C12 and public-v3 control

- **Preconditions:** V07 server healthy at exact SHA; V08 baseline accepted; GPU lock held for all benchmark invocations.
- **Commands:**
  ```bash
  SHA=$(git -C /srv/community-repos/speedy-wt/V3 rev-parse HEAD)
  flock -o /srv/llm-cache/speedy/gpu.lock \
    tools/bench-run.sh --container speedy-prod --url http://127.0.0.1:30000 \
      --model qwen3.8-flash-next --label v3-normal-control \
      --levels 1,2,4,6,8,10,12 --repeat 3 --cache-state cold --expect-sha "$SHA"
  ```
- **Expected output:** each level has 48/48 per repetition; one `benchmark-identity.json`; `engine_sha=$SHA`; summary rows for all seven levels.
- **Physical gate:** wrapper refuses dirty/mismatched/stale-started engine. `normal` and FP4-Local are present in effective identity.
- **Done criteria:** cold result committed as v3 normal control; C1/C4/C8 compared with 400/694/825 and donor 6398fe0 normal data in the same-table notation.
- **Stop/escalate:** any level incomplete, warm/cold mixed, C10/C12 queue cap mismatch, or identity missing. Never label a partial campaign complete.
- **Reviewer:** performance gate reviewer.

## V10 - Land `F-FP4LOCAL` loader hardening

- **Preconditions:** V09 control; family branch from accepted v3 head; source patches for CSF/PLE/`modelopt_mixed` pinned.
- **Commands:**
  ```bash
  git switch -c feat/QFN-V3-FP4LOCAL-fp4local
  # implement one PR-shaped family commit here
  python3 -m pytest -q test/registered/modelopt test/registered/models
  python3 -m py_compile $(git diff --name-only -- '*.py')
  git diff --check
  git -C /srv/community-repos/speedy-wt/V3 status --short
  ```
- **Expected output:** focused tests pass; empty/valid compile list with no error; diff check silent.
- **Physical gate:** family commit has `Family: QFN-V3-FP4LOCAL`; failure-atomic loader and no duplicate steady-state weights; engine hook applies on landing.
- **Done criteria:** CPU layout/rollback proof, 20/20 live smoke, route counters, paired quality, ABBA; reviewer writes PASS with evidence.
- **Stop/escalate:** alternate checkpoint, retained duplicate population, wrong scale shape, silent loader fallback, or any PLE host-table mismatch.
- **Reviewer:** loader/kernel reviewer, independent from executor.

## V11 - Land `F-NVFP4KV` memory and QSA correctness

- **Preconditions:** V10 accepted; `F-NVFP4KV` design reviewed; source SHAs pinned: `#55385`, `b7df0693ff5`, `8bb2512d895`.
- **Commands:**
  ```bash
  git switch -c feat/QFN-V3-NVFP4KV-qsa-memory
  # port the three dependent fixes as the first family commit stack
  python3 -m pytest -q test/registered/memory test/registered/attention
  git diff --check
  git commit -m 'nvfp4: close v3 KV metadata and graph lifetime gaps' \
    -m 'Family: QFN-V3-NVFP4KV'
  ```
- **Expected output:** targeted tests pass; one family stack commit/trailer; no dequant-full-pool call in the tested metadata route.
- **Physical gate:** no full value read for `get_v_head_dim`; graph/page-table capacity tests at allocated rows; eager/captured/reused-slot parity.
- **Done criteria:** byte ledger and startup allocation trace exist; original effective memory profile boots; KV >=1.2 M; quality/ABBA pass.
- **Stop/escalate:** any scratch lifetime/OOB, NaN, full-pool dequant, capacity below floor, or launch-flag workaround proposed as a fix.
- **Reviewer:** memory/QSA reviewer.

## V12 - Define and test NVFP4 HiCache record format on CPU

- **Preconditions:** V11 accepted; `5ca80542911` refusal path identified; no GPU required.
- **Commands:**
  ```bash
  git switch -c feat/QFN-V3-HICACHE-NVFP4-NIXL-format
  python3 -m pytest -q test/registered/hicache/test_nvfp4_record.py
  python3 -m pytest -q test/registered/hicache/test_mamba_loadback.py
  python3 -m pytest -q test/registered/hicache/test_short_or_corrupt_record.py
  git diff --check
  ```
- **Expected output:** round-trip, boundary, sidecar, checksum, truncation, short-write and slot-epoch tests pass.
- **Physical gate:** K/V/scales/QSA/recurrent/spec/PLE metadata commit atomically; unknown version/checksum is rejected and cold recomputes.
- **Done criteria:** record layout, quotas and durability state machine are in code/docs; format fixtures have pinned hashes.
- **Stop/escalate:** record omits one required sidecar/state owner or publishes a partial manifest.
- **Reviewer:** storage/state reviewer.

## V13 - Implement 10 GiB host + 200 GiB NIXL/file L3

- **Preconditions:** V12 CPU format PASS; NIXL/file backend available; GPU and disk quotas reserved.
- **Commands:**
  ```bash
  export SPEEDY_HICACHE_HOST_GB=10 SPEEDY_HICACHE_FILE_GB=200
  python3 -m pytest -q test/registered/hicache
  flock -o /srv/llm-cache/speedy/gpu.lock \
    tools/v3-preflight.sh --engine /srv/community-repos/speedy-wt/V3 --expect-sha "$ENGINE_SHA" \
      --hicache-host-gib 10 --hicache-file-gib 200
  ```
- **Expected output:** quota tests pass; preflight prints exactly 10 GiB host and 200 GiB file limits.
- **Physical gate:** runtime exposes reserve/publish/durable-ack phases, quota counters and rejected-load metrics; no cache hit before durable ack/validation.
- **Done criteria:** fault-injected GPU eviction/reload at 3 boundaries matches cold greedy output; metrics prove capacity/latency and restart scan.
- **Stop/escalate:** partial publish, >10 GiB RSS reservation, >200 GiB usage, false hit, stale Mamba/GDN slot or load-back/admission mismatch.
- **Reviewer:** HiCache reviewer plus state-correctness reviewer.

## V14 - Port `F-UPSTREAM-FIXES` P1 stack

- **Preconditions:** V11 core NVFP4 stable; exact source SHAs recorded; one large dependency stack branch exists.
- **Commands:**
  ```bash
  git switch -c feat/QFN-V3-UPSTREAM-FIXES-p1
  # apply FI #10149, loader shard #47377f1de5d, and applicable QSA/GDN fixes
  python3 -m pytest -q test/registered/moe test/registered/attention test/registered/loader
  python3 -m py_compile $(git diff --name-only -- '*.py')
  git diff --check
  git log --format='%h%n%B%n---' -n 8
  ```
- **Expected output:** targeted tests pass; every engine commit has family trailer and pinned source reference; no diagnostic subject.
- **Physical gate:** #10149 stride oracle covers unswizzled/non-aligned hidden shapes; GDN/QSA correctness tests exercise the actual route.
- **Done criteria:** 20/20 smoke, paired quality, C1-C12 ABBA, no new unit failure, reviewer PASS.
- **Stop/escalate:** clean cherry-pick is insufficient due to v3 layout conflict, route does not fire, source fix is open/rebased without pin, or result changes normal output.
- **Reviewer:** two reviewers for overlapping QSA/GDN/MoE files.

## V15 - Port P2/P3 exact prefill, verify and startup fixes

- **Preconditions:** V14 accepted; NVFP4/QSA/GDN route counters operational.
- **Commands:**
  ```bash
  git switch -c feat/QFN-V3-UPSTREAM-FIXES-p2
  # port: ddc097ae751, 4593b484412, fa7f8c755c2,
  #       49b9657aba9, aae809debbf, then only proven startup fixes
  python3 -m pytest -q test/registered/attention test/registered/speculative test/registered/startup
  git diff --check
  ```
- **Expected output:** all targeted tests pass; code paths contain counters for prefill/read/verify routes.
- **Physical gate:** exact prefill/verify behavior passes; no host sync is removed if a state-ordering contract is broken; startup replay does not load unintended JIT work.
- **Done criteria:** same-image ABBA plus cold/warm startup peak RAM/VRAM and first-request latency; no correctness/quality loss.
- **Stop/escalate:** output change, stale JIT key, overlap race, startup OOM or >2 JIT jobs.
- **Reviewer:** performance reviewer plus QSA/spec reviewer.

## V16 - Qualify MTP shard-only load and optional H4

- **Preconditions:** V14 accepted; MTP tests and shipped draft head known; H4 is not in normal path.
- **Commands:**
  ```bash
  git switch -c feat/QFN-V3-H4-MTP-shard-load
  python3 -m pytest -q test/registered/speculative test/registered/model_loader
  # normal: shard-only fix with shipped FP4-Local draft head
  # H4: separate launch/evidence, never normal
  ```
- **Expected output:** selected-shard test proves missing/extra shard handling; normal uses shipped draft head only.
- **Physical gate:** header/key filter runs before allocation; normal and H4 evidence are separate edition/cache keys.
- **Done criteria:** startup/RAM improves or is neutral with exact outputs; normal acceptance not regressed; H4 results remain experimental.
- **Stop/escalate:** missing draft key, accidental H4 normal enablement, graph buffer mismatch or changed output reported as exact.
- **Reviewer:** MTP loader reviewer.

## V17 - A/B retained own kernels against v3 equivalent

- **Preconditions:** V11/V14 accepted; candidate contains exactly the four held SM120 commits or reconstructed equivalent; v3 `SGLANG_SM120_LOWM_MOE` control available.
- **Commands:**
  ```bash
  git switch -c feat/QFN-V3-OWN-KERNELS-sm120-ab
  python3 -m pytest -q test/registered/moe test/registered/kernels
  # Run candidate microbench at M=1,8,16,32,512,513,8192 with route counters.
  ```
- **Expected output:** numeric/lifetime tests pass; candidate and reference route counts are recorded for every M/balanced-skewed-masked case.
- **Physical gate:** a result with any generic fallback, identity mismatch or 0 candidate invocations is HOLD-REWORK, never ACCEPT.
- **Done criteria:** same-image control/candidate/candidate/control has exact outputs and a useful C1/C4/C8/C12 result; otherwise family stays HOLD-REWORK with hypothesis/next proof.
- **Stop/escalate:** NaN/Inf, bad routing/finalize scale, OOB/workspace race, >512 failure, or no route proof.
- **Reviewer:** two kernel reviewers; one checks correctness, one performance identity.

## V18 - Isolate and verify editions

- **Preconditions:** V09 normal control; edition manifest implementation exists.
- **Commands:**
  ```bash
  tools/v3-preflight.sh --engine /srv/community-repos/speedy-wt/V3 \
    --expect-sha "$ENGINE_SHA" --edition normal --dry-run
  python3 -m pytest -q test/test_editions.py
  grep -R -nE 'PRUNE_TAU|d4_rht|H22|ThinkingCap|MXFP4|hyperloop|minigun' bench/runs/$(date -u +%F)-v3-normal-control || true
  ```
- **Expected output:** normal dry run passes; edition tests pass; grep finds no experimental feature in normal benchmark identity.
- **Physical gate:** normal allowlist rejects every output/capacity-changing feature and uses a distinct cache/evidence key.
- **Done criteria:** other editions have explicit separate manifests and cannot satisfy normal ACCEPT evidence.
- **Stop/escalate:** any experimental flag is active or omitted variables are inferred as an edition.
- **Reviewer:** configuration reviewer.

## V19 - Run paired quality and CJK/tool-call gate

- **Preconditions:** candidate RC server healthy; V07 smoke and V09 identity policy pass.
- **Commands:**
  ```bash
  SHA=$(git -C /srv/community-repos/speedy-wt/V3 rev-parse HEAD)
  flock -o /srv/llm-cache/speedy/gpu.lock \
    tools/acc-run.sh --container speedy-prod --url http://127.0.0.1:30000 \
      --model qwen3.8-flash-next --label v3-rc-accuracy \
      --checkpoint /srv/llm-models/Qwen3.8-Flash-Next-FP4-Local \
      --gsm8k-n 250 --mmlu-n 250
  tools/v3-quality-gate.sh --container speedy-prod --expect-sha "$SHA" \
    --url http://127.0.0.1:30000 --bench-root bench/runs/$(date -u +%F)-v3-rc-accuracy
  ```
- **Expected output:** paired 250+250 scores, CJK leak count 0, all tool JSON schema-valid, completion 48/48 at every benchmark level, final `v3-quality-gate: OK`.
- **Physical gate:** wrong SHA, partial level, mock result, malformed JSON or one CJK leak exits nonzero.
- **Done criteria:** raw fixed prompts/outputs and accuracy identity are retained; independent reviewer approves exactness.
- **Stop/escalate:** any quality failure. No post-processing, prompt weakening or tolerance change in the same task.
- **Reviewer:** quality reviewer independent from accuracy executor.

## V20 - Prove speed, startup and capacity

- **Preconditions:** V11/V14/V15 and V19 PASS; no known blocker; exact normal server.
- **Commands:**
  ```bash
  SHA=$(git -C /srv/community-repos/speedy-wt/V3 rev-parse HEAD)
  flock -o /srv/llm-cache/speedy/gpu.lock \
    tools/bench-run.sh --container speedy-prod --url http://127.0.0.1:30000 \
      --model qwen3.8-flash-next --label v3-rc-speed \
      --levels 1,2,4,6,8,10,12 --repeat 3 --cache-state cold --expect-sha "$SHA"
  ```
- **Expected output:** 48/48 at every level; report includes cold/warm, cold startup, peak RAM/VRAM, KV token count, route counters and same-day T1/control comparison.
- **Physical gate:** C1/C4/C8 >=98% of corresponding measured same-day T1, target 400/694/825; KV >=1,200,000.
- **Done criteria:** one metric miss creates HOLD-REWORK with a profile/root-cause hypothesis; all metrics and identity approved by reviewer.
- **Stop/escalate:** below 98%, queueing masquerading as C10/C12, OOM, fallback, missing route, or host free memory below safe headroom.
- **Reviewer:** performance reviewer plus architecture judge.

## V21 - Prove HiCache capacity and restart

- **Preconditions:** V13 and V20 PASS; exact normal engine; 200 GiB free quota and host 10 GiB cap configured.
- **Commands:**
  ```bash
  SHA=$(git -C /srv/community-repos/speedy-wt/V3 rev-parse HEAD)
  flock -o /srv/llm-cache/speedy/gpu.lock \
    tools/v3-hicache-proof.sh --container speedy-prod --expect-sha "$SHA" \
      --host-gib 10 --file-gib 200 --pressure-minutes 120 --restart-count 1
  ```
- **Expected output:** eviction/hit/miss counters advance, durable records are acknowledged, restart reload succeeds, cold-vs-hit continuation is identical, final `hicache-proof: OK`.
- **Physical gate:** quotas are hard; host RSS cap 10 GiB for the tier; no false hit/partial record; disk never exceeds 200 GiB.
- **Done criteria:** 2-hour pressure evidence, quota metrics, durable-record checksums and post-restart equivalence are independently approved.
- **Stop/escalate:** output difference, interrupted durable write, corrupt/truncated record admitted, over-quota, or restart miss treated as hit.
- **Reviewer:** HiCache/state reviewer.

## V22 - Independent RC review and merge

- **Preconditions:** V01-V21 relevant tasks PASS; every landed family is `ACCEPT` only with matching evidence SHA; working tree clean.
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
- **Physical gate:** `tools/dispatch.py` state remains `awaiting_review` until PASS report exists, merge succeeds and remote ref is verified.
- **Done criteria:** reviewer reports `TASK: <Vnn> REVIEW: PASS` with paths/evidence, then integration fast-forwards through approved process.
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
