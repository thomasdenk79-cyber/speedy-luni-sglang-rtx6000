# AGENTS.md — speedy-luni-sglang-rtx6000 (shared-tree working rules)

## LUNI bootstrap

Read `~/work/luni-base/AGENTS.md` first for global rules. Continue with
`~/work/luni-knowledge-as-code/AGENTS.md` and
`~/work/luni-knowledge-as-code/docs/agent-start.md` for shared memory and knowledge
navigation. Then return to this file for shared-tree rules.

This fork is worked on by several concurrent agent runs in ONE shared
worktree on ONE branch (`main`). Two consequences are binding for every run.

## Current work (owner update 2026-12-15, binding)

- **Plan of record:** `docs/plan-2026-12-12.md` (direction, milestones M0–M4, donor import ranking, patch
  families, test depth, operating rules, dispatch loop). **Cards and state:** `docs/tasks-2026-12-12.md`.
  Reasons: `docs/reports/audit-2026-12-12.md`. Where the 2026-12-05 section below conflicts, the 2026-12-12
  plan wins.
- **Base: stay on U2.** Upstream SGLang + upstream Triton + upstream FlashInfer, our FP4-Local NVFP4
  checkpoint, our NVFP4 KV. No base switch. Current head `fe535a818ecd`; integration branch `u2/int`.
- **Donors:** upstream itself (SGLang PRs, FlashInfer/Triton releases, vLLM techniques; weekly intake) and
  the forks HyperBurst, Pennyroyal, Quasar/Lesilva. Features come in as `QFN-U2-*` patch families with a
  flag and a stock fallback, ranked by C1/C4 gain per effort. Donor engines are booted only as optional
  reference measurements.
- **First priority on every restart:** [Speedy recovery](docs/tasks-2026-12-12.md#restore-speedy-first).
  Restore Qwen3.8 Flash-Next on the RTX PRO 6000, validate the route and keep it available for users.
  Read the current tasks from origin/main before dispatch. Preserve active sessions and the HP Swift service.
  Use the last verified exact manifest. Check the actual host state before assuming an engine or rollback file exists.
- **Cost:** HP Qwen4 implements first, configured low-cost MAI Code 2 / Flash as fallback. One independent
  inexpensive diff check before landing. Consolidate architecture decisions into one review at most every
  12 hours per repo, including milestones. See [operating rules](docs/plan-2026-12-12.md#operating-rules).
- **HP recovery:** apply [R2 build and transfer order](docs/reports/speedy-hp-review-2026-12-15.md) before acting. Preserve host evidence. Keep Hy4 and DeepSeek NVFP4 paused. Speedy first, then ERNIE STQ, then DeepSeek STQ. No competing inference service on the 6000.
  These owner instructions supersede all earlier staffing, idle-fill and review triggers below.
- **No longer in force:** dual PASS/PASS review before every boot, quiet rule outside timed benches,
  "no restore of old engines", ABBA for routine bundles, a report per card.
- **Still in force:** port 30000 only, one engine, GPU lock, exact default, one feature per commit, push the
  same day, `tools/u2-notes-commit.sh`, the four engine quality gates below.

## Previous cycle (owner decision 2026-12-05; superseded by the 2026-12-12 plan where they conflict)

- **Only engine dev stream:** `u2/next` in `/srv/community-repos/speedy-sglang`
  (worktree `/srv/community-repos/speedy-wt/U2`): a clean family stack on upstream/main
  `2b71d22` (2026-12-05). Order: ours (FP4-Local, NVFP4-KV) → HyperBurst → Pennyroyal → speed
  → lossy opt-ins → HiCache/NIXL.
- **Lab, not production:** there is no production. Every engine (tests, benches, daily use) runs on
  **port 30000**, one at a time (single GPU; container name `speedy-prod` is historical). Always run/test the
  **newest** U2 candidate; no restore of old engines — a boot failure is fixed promptly and booted
  again. T1/A05 `071fe46` is only the G2 measurement control. Never use other ports.
- **Plan and tasks:** `docs/u2/plan.md` (rules), `docs/u2/tasks.md` (executor cards and the model
  for each card), `docs/u2/status.md` (card state), `docs/u2/runbook-orchestrator.md` (main-session
  loop, GPU procedure, escalation). Reports go in `docs/u2/reports/`.
- **Operating cycle:** orchestrator = the main OpenCode session on **MAI Code 2** (`mai-code-2`),
  reasoning **`medium`** by default; use `high` only for a failed card/boot root-cause diagnosis, never
  `xhigh/max` for routine orchestration. MAI executes the deterministic task lifecycle. Two zero-cost agent engines are
  available and must be used actively: the :30000 `local/qwen3.8` endpoint and the always-on HP Basalt endpoint
  `hp/qwen4-35b` at `http://hp.local:8080/v1` (`Qwen4-35B-A3B`, 262144 context). Flash is delegated, not the orchestrator.
  Boot the newest candidate → finish the complete smoke/benchmark/accuracy measurement batch with **no agent traffic** →
  commit all measurement evidence → while the measured engine stays idle, keep useful work continuously active rather than
  leaving a free local model idle. Default handoff: `local/qwen3.8` implements on the candidate, then `hp/qwen4-35b`
  tests/reviews the immutable result; reverse only when Qwen4 has a stronger bounded SWE fit and keep one shared-tree
  writer. Read-only reviews, dependency-safe preflights, CPU tests, and non-overlapping later-card planning may run in
  parallel; stop all agent traffic before the next boot/test cycle, then boot the newest candidate.

  The current Basalt launch is `--max-running 1` and has one engine slot, so the HTTP frontend can queue requests but the
  model cannot execute two concurrently. It is not a guarantee of two active slots. Use at most one HP request until a
  measured launch profile proves otherwise; two carefully bounded HP sessions are allowed only if live `/metrics` shows
  no queue/stall, enough host RAM/KV, and the current request remains cache-friendly. Never send 40k+ context merely because
  256k is advertised: the first 42,614-token review stalled for 60 seconds when 0.5 GiB RAM plus 7.3 GiB SSD expert reads
  replaced resident experts under HP memory pressure. During qualification, give HP small/medium immutable test-review
  prompts. Before every HP dispatch run `tools/hp-basalt-gate.py`; only PASS may start a request. Watch `live.queued`,
  finish/error/disconnect, RAM, D-state disk waits, and restart count. If it stalls, stop HP agent dispatch, let the
  accepted request drain/reload, harden the launch or reduce prompt scope, and keep A-card progress on
  `local/qwen3.8`; do not pile retries onto Basalt.

  Local Qwen has first execution priority and HP Qwen is the zero-cost tester/reviewer. Do not idle `local/qwen3.8` while a
  ready implementation gate exists, and do not use paid/cloud models while sensible work remains on either local endpoint.
  The orchestrator continuously converts measured/CPU-accepted work into the next implementation, review, or test job, with
  only brief model-idle gaps for landing and immutable-head review. Dispatch by critical path and dependencies, not by
  maximizing agent count:
  **P0** blocks the current release/boot/measurement or a live correctness defect, **P1** is required for the next DAG card,
  **P2** improves later throughput/evidence, and **P3** is optional planning. Prefer one P0/P1 writer plus its independent
  reviewer; only fill genuinely free capacity with non-overlapping P2 work. A target of 3–4 active model requests is sensible
  only when each has a distinct dependency-free task and live cache/prefill/queue evidence is healthy; never add work merely to
  reach a concurrency target. The orchestrator may interrupt, suspend, or deprioritize
  accepted work when it duplicates another task, loses dependency ordering, or consumes prefill/decode capacity needed by the
  critical path. Resource-empty-but-plan-full is not utilization; useful completion rate and cache-hit-preserving throughput win.
  Keep accepted critical-path local-agent work running through ordinary queueing: the queue
  is useful capacity evidence, not a reason to stop sessions. Stop or throttle work only for a documented hang, repeated
  503/retraction/OOM signal, a real benchmark/boot quiet window, or pressure that threatens correctness; use live metrics and
  an adaptive dispatch policy rather than a fixed-concurrency guess. Do not dispatch new model work while the live engine has
  sustained `num_queue_reqs > 2`, or `mamba_available_tokens <= 3` with `mamba_usage >= 0.8`; let accepted work drain instead
  of piling on duplicate requests. On the current control engine, an agent queue is not capacity proof: without a working
  hybrid radix + HiCache/NIXL tier and cache-aware admission, excess concurrency causes avoidable prefills and can spend more
  time recomputing than generating. Treat performance claims for local-agent parallelism as qualified only after the newest
  fork preserves KV+Mamba prefixes, proves device/host/storage hit selection, and demonstrates lower recompute/TTFT without
  throughput loss. The dispatch cap must follow the engine's actual admission/Mamba residency, not a static "16 agents"
  assumption, and every active request must have a distinct non-duplicate task. Treat separately available KV and Mamba capacity: for
  this hybrid model, low Mamba headroom with ample KV can be the radix-cache/parallelism bottleneck, and the resulting
  eviction/prefill compute/cache-hit evidence must be retained for the next test release. The active serving goal is a
  tiered reuse cache, not FIFO-only admission: device VRAM is cache tier 1, host RAM/HiCache tier 2, SSD/NIXL tier 3,
  uncached data last. Completed/wait-complete sessions leave their usable KV+Mamba prefix resident as evictable radix
  state where possible; waiting continuations are admitted strictly by deepest reusable cached prefix with ordering
  **device-hit first → host-hit → storage-hit → uncached**. Cached requests are not displaced by uncached FIFO arrivals:
  uncached requests wait until no cache-hit request can use the available admission capacity. Already admitted active
  requests remain active. There is deliberately no age-based fairness override that evicts useful cache state or admits an
  uncached request ahead of reusable cache work; such an override reduces throughput and penalizes cache-resident sessions.
  Scheduling, exactness, cache-hit/TTFT, recompute, Mamba eviction and cache-tier service ratios must be measured together.
  Engine down →
  mai-code-2 fixes.
  Opus on demand only for a hard unresolved
  architecture/conflict, Astra only for release candidates.
- **Test releases and evidence:** work uses classic incremental delivery plus patch-level proof.
  Every commit first passes its CPU/unit/import/static gates. New or critical numerics/kernels get
  their own exactness and microbenchmark evidence per relevant shape/stride before integration;
  keep the stock/reference fallback testable. Batch multiple accepted commits/families into a
  labelled GPU **test release/bundle** to amortize each reboot, while retaining per-commit,
  per-family, and per-kernel attribution in the manifest and evidence. Every bundle record must
  capture hypothesis, source hunk/commit, shape/dtype/profile, baseline/current metrics,
  uncertainty/confidence, exactness, failure mode, decision, next proof, and reviewer. Before
  every GPU test-release switch, independently review the same immutable bundle twice: once by
  the MAI orchestrator and once by `local/qwen3.8`. Switch/boot only on **PASS/PASS**; otherwise
  HOLD-REWORK. After PASS/PASS, stop all agent traffic, acquire the GPU lock, stop the old
  engine, boot only the newest candidate, run the complete planned smoke/kernel/bundle/accuracy
  suite, and then resume maximal parallel local-agent work. On regression, isolate by family or
  runtime flag first and bisect only if needed; never drop a patch solely for slow/OOM behavior.
- **Commits:** one patch or feature per commit, pushed right away as a backup. Notes-repo
  landings go through `tools/u2-notes-commit.sh`. Never keep plans or code only in `/tmp`.
- **Cost:** with no benchmark/measurement quiet window, `local/qwen3.8` and `hp/qwen4-35b` are free and
  take priority. Use Qwen3.8 for high-throughput implementation and Qwen4-35B for bounded SWE test/review work on
  immutable results; keep HP below its proven request/context/resource ceiling. The live engines are also soak tests.
  Escalate to cloud only when no useful local work can proceed or a documented trigger applies: mai-code-2-flash, then
  mai-code-2, then Opus 5.5. Astra or Fable only for architecture or destructive special cases.
- **Deprecated, read-only (do not continue):** T1 line (`t1/*`), donor v3 base (`speedy/v3`,
  `plan-v3`, `concept-v3-detail`, `v3-tasklist`), T2/upstream-nightly plan
  (`docs/architecture-2026-12.md`, `docs/agent-taskpack-2026-12.md`, plan.yaml T030–T056),
  U1 branches (`u1/*`; reference merge `u1/merge-20261205`), F0x worktrees. Their code is
  frozen as `freeze-20261205/*` tags and may be used only as a source for ports.


## Forward architecture: shared Qwen4 line (owner direction 2026-12-05)

This is a forward compatibility/design requirement, **not** a new active workstream or a change to the U2 critical path. Finish and qualify the current Flash-Next fork first. Keep HP Basalt operational as the independent serving baseline; do not interrupt it or open a second engine development stream without a subsequent owner decision.

- Target both Qwen3.8 Flash-Next (Qwen4 experimental architecture, RTX PRO 6000 Blackwell 96 GiB eGPU) and Qwen4-35B-A3B (RTX PRO 4000 Laptop Blackwell 16 GiB, HP ZBook). Prefer a common SGLang/Speedy engine with model/hardware profiles rather than duplicated forks. For new U2 design decisions and kernel ports, separate generic SM120 primitives from model adapters; derive dimensions, expert count/top-k, layer pattern, PLE layout, quantization/scale ABI, QSA/GDN state and draft configuration from actual model/checkpoint metadata. Keep shape-specialized fast paths and reference fallbacks; do not weaken the 6000 path to achieve genericity. Record portability blockers for a later card instead of expanding current card scope.
- Treat PLE lookup offload, expert-weight tiering and KV/GDN prefix-state tiering as three different traffic classes. Keep sparse PLE in pinned RAM where supported; measure bytes/lookup, latency and overlap. Never silently prune routed experts, silently requantize, or exchange model correctness for residency. For expert tiering use workload traces, model-specific hot sets, bounded staging, exact routing, byte budgets, hit/miss and reuse-distance statistics per layer and prefill/decode/verify phase; model resident expert bytes, actual H2D bytes per emitted token (including speculative verification, evictions and duplicate fetches), transfer latency/overlap and p95/p99 stalls. Cold storage is not a viable synchronous decode tier; treat SSD as backing for resident RAM or prefix cache, not a steady-state weight-streaming path.
- Different interconnect profiles are mandatory: internal 4000 PCIe link (measure actual negotiated generation/width, pinned H2D/D2H and host DRAM bandwidth; do not assume x16), and 6000 eGPU TB4 / potential TB5 (measure actual enclosure/link throughput; prioritize all-resident decode, only consider genuinely cold expert offload if the measured traffic budget and tail latency allow it). Use effective bandwidth, not nominal link rates. Model serial and ideally overlapped transfer limits. Include concurrent PLE, CPU work, VM/Looking Glass shared-memory/display traffic and cache I/O in pressure tests; benchmark HP with VM off first, then controlled VM/display on comparisons.
- Preserve and generalize SM120 NVFP4 MoE/SwiGLU, W4A16/W8A16 GEMV, QSA/GDN prefill/decode, PLE gather/prefetch, NVFP4 KV, adaptive MTP/draft vocabulary and HiCache where numerically/layout compatible. Requalify by shape, checkpoint and hardware. Expert-tier donor code is a candidate, not proven on 35B; remove model-specific fixed dimensions only when the future card is authorized. Re-profile hot sets and speculative acceptance; compare native MTP and supported alternative draft strategies without changing outputs beyond existing accuracy gates.
- Future HP objective: **150 generated tok/s C1** (aspirational, not measured), versus current owner-reported Basalt ~50–60 tok/s; also report C2/C4 aggregate and per-stream rates, time-to-correct-task, cold and cached-extension prefill, real context, TTFT and tail latency. Derive a bandwidth/compute roofline from actual active weight bytes per forward, speculative acceptance and expert traffic; do not extrapolate linearly from marketing bandwidth or compare different models/prompts as equal. C1 is the primary target; C4 only when cache/host headroom and useful task throughput justify it. Basalt is the control; no new performance claim without identical-workload HP measurements.
- Prefer separate inference endpoints and agent-level routing over cross-host/GPU TP or remote speculative drafting by default. Keep the 6000 for large-model throughput, 4000 for smaller independent execution/review, Ada for auxiliary services if useful. Remote draft/TP is a later measured experiment only if synchronization/transport costs are justified. Separate model cache namespaces/checkpoint identities; share tools, knowledge and task orchestration, not incompatible KV or recurrent state.
- During current U2 work: note Qwen4-35B compatibility implications in relevant design/review records when cheap to do so, but preserve all current gates, owner priorities, one engine dev stream and GPU operating rules. No new implementation, checkpoint conversion, HP restart or GPU experiment is authorized by this section alone.


## Push is team state, not run state

A peer's `git push` publishes the commits of ALL runs sharing this tree,
including yours. A report that says "landed locally, no push" is wrong here —
it cannot tell your work from a peer's transport. Reports MUST state the
landing as the commit that sits on the ref (`git rev-parse --short HEAD`
plus the path list of the commit), never as "kein Push".

## Mechanical gate before every push

`scripts/pushguard` (pre-push hook) protects the core refs (`main`, `dev`)
and LKG tags: direct pushes need the owner's blessing in the environment,
force-pushes and ref deletions are always refused, every decision is
appended to `log/push-gate.jsonl`:

```bash
LUNI_PUSH_GATE=1 \
LUNI_PUSH_REASON="Betreiber-Auftrag $(date -u '+%Y-%m-%d %H:%M'): <purpose>" \
  git push origin main
```

Hooks live in `.git/hooks` and do NOT survive a fresh clone. Re-arm after
any clone with the documented installer:

```bash
/srv/luni-repos/luni-ai-operator/scripts/pushguard-hook install \
  --repo /srv/community-repos/speedy-luni-sglang-rtx6000
/srv/luni-repos/luni-ai-operator/scripts/pushguard-hook status \
  --repo /srv/community-repos/speedy-luni-sglang-rtx6000
```

## Engine quality gates (judge 2026-12-04, binding)

Introduced after the U1 review (`docs/reviews-2026-12-04/`): mislabelled benchmarks,
unreviewed `done`, diagnostic commits and premature drops. All are fail-closed:

| Gate | Where | Refuses |
|---|---|---|
| Review before `done` | `tools/dispatch.py` | `done` (which unblocks dependents) before independent review PASS + merge + push; state is `awaiting_review` meanwhile; `reviewer: none` is upgraded to `cheap` |
| Benchmark identity | `tools/bench-run.sh --expect-sha REV` | live runs whose engine mount HEAD differs, is dirty, or was committed after the container started |
| Family register | `scripts/family_gate.py check`, `patches/families.yaml` | `DROP` unless reason `correctness`/`concept` + judge + evidence; `HOLD-REWORK` without hypothesis + next_proof; `ACCEPT` without identity matching the family head |
| Engine landing | `speedy-sglang/.git/hooks/pre-push` (copy of `scripts/engine-pre-push`) | pushes to `speedy/next`/`speedy/main` with commits lacking `Family: QFN-...` of an ACCEPT family, diagnostic commits, or `git diff --check` errors |

Rules that go with them:
- A slow, neutral or OOM result is never a reason to drop a concept: record `HOLD-REWORK`
  with the missing piece (bug, dependency, fallback that took over) and the cheapest proof.
- Launch-flag tuning (`mem-fraction`, reserves, disabling a kernel) is not a fix; the root
  cause goes into a family entry (example: `QFN-R01-MEMACCT`).
- Never commit a shared-tree file without diffing it against `origin/main` first: the
  shared checkout may hold stale copies (2026-12-04: `tools/dispatch.py` predated `2522f11`).

## Provenance of a landing

Because a peer's push can publish your work before you push yourself, the
attribution must not live in the reflog. Every run records each landing —
commit SHA + explicit path list — in
`/srv/luni-repos/luni-ai-operator/log/actions.log` (via `bin/alog`) and in
its task report. That record survives whatever a peer pushes.

## Shared-tree etiquette

- Commit only your own explicit paths: derive a private index with
  `/srv/luni-repos/luni-ai-operator/scripts/repo_index.sh \
  /srv/community-repos/speedy-luni-sglang-rtx6000 <task-slug>` and
  `git add -- <paths>`; never `git add -A`, never a bare commit.
- Dirty files of other runs stay untouched; a `git checkout`/`clean` in this
  tree is a destructive act against live work (incident 2026-11-22).
- `git` in scripts always wrapped as `env -u GIT_INDEX_FILE git ...` unless
  you deliberately point at your private index.
