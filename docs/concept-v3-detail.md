# HyperBurst v3 family concept

This document expands `docs/plan-v3-2026-12.md`. Engine paths are relative to `/srv/community-repos/speedy-wt/V3`; notes/evidence paths are relative to this repository. No family is complete without a QFN register state, family trailer, review, merged ref and pushed remote identity.

## Common contracts

| Contract | Required implementation |
|---|---|
| Exact normal | edition `normal` may not enable `super`/`hyper` math changes or `hyperpro`/`hyperloop`/`minigun` state |
| Exactness reference | A05/T1 on matching FP4-Local assets is the yardstick; freeze the first qualified v3 device-only release as the normal reference. Donor `normal` uses FP8 KV on another checkpoint and is context only |
| Three parity classes | require component byte parity where bytes are defined, bounded numerical parity with thresholds fixed before A/B, and end-task non-inferiority with a frozen prompt/acceptance definition |
| No false fallback verdict | BF16 activations and valid FP8 draft/scratch are not automatically fallback. Count the intended route; unsupported/generic fallback invalidates only the candidate-domain claim |
| Packed ownership | K/V, scales, QSA index, PLE and recurrent/spec state each have one declared owner/lifetime |
| Fail closed | unknown layout/version/backend, incomplete sidecars, stale SHA, dirty engine, or over-quota tier rejects startup/load |
| Identity | evidence records full engine SHA, branch, clean state, image digest, checkpoint, edition, argv/env, overlay manifest and container start time |
| Review | `tools/dispatch.py` cannot mark `done` before review PASS, merge and pushed remote-ref verification |

## F-V3-BASE

**Scope:** freeze HyperBurst v3 base and the accepted 32 T1/A05 commits at `a75b64d10029`; make build and launch reproducible.

**Files/modules touched**
- `serve-fast.sh`, `serve-fast.d/`, edition selection and server argument wiring;
- `tools/assemble_flashinfer.py`, `flashinfer-overlays/{vt,vtoea}/`, `MANIFEST.json`;
- Rust extension build/install targets and cache keys;
- notes: `container/run-v3.sh`, `tools/v3-preflight.sh`, evidence identity code.

**Design**
- Resolve `HEAD` and require it to equal the expected complete 40-char SHA.
- Assemble FlashInfer overlays into a SHA-keyed directory from pinned `0.6.17` inputs; no in-place partial overwrite.
- Build the rust extension before launch and record its `.so` path, hash and import origin.
- Use `MAX_JOBS=2`, a SHA-keyed cache, UUID GPU selection and the normal edition allowlist.
- Put preflight before `mkdir`/`podman` side effects: validate clean full SHA, expected SHA, model, edition, jobs, host/NVFP4 HiCache guard, existing container name and resolved arguments. Launch candidates under `SPEEDY_NAME`/port without removing production.
- One UUID lock spans launch, readiness, qualification and evidence. A detached launcher cannot claim to own the lock after it returns.

**Invariants**
- donor commit `6398fe0a08c` is ancestor of `a75b64d10029`;
- imported SGLang/FlashInfer modules resolve under the assembled tree or approved pinned package;
- engine is clean, committed, fetched and represented by `origin/speedy/v3`;
- a container cannot start if preflight or cache key identity differs.

**Tests/evidence**
- `git fsck`, clean/status, `merge-base --is-ancestor`, module-origin checks;
- overlay assembly replay gives the same manifest/directory hash;
- 283/9 unit baseline with the same 8 failures as A05 and the ninth passing alone;
- cold/warm start identity, 20/20 smoke, and 48/48 C1-C12 completion.

**Exactness class:** exact infrastructure; must not alter `normal` outputs.

**Rollback:** stop candidate container; use last accepted v3 SHA with same image/checkpoint. Retain broken image/cache under its full key.

## F-FP4LOCAL

**Scope:** maintain the NVIDIA FP4-Local QAD loader, `modelopt_mixed`, CSF scales, PLE pin/table and language-model-only route.

**Files/modules touched**
- `python/sglang/srt/model_loader/` and model-specific Qwen loader;
- `python/sglang/srt/layers/quantization/` (`modelopt_mixed`, FP4 scale readers);
- PLE host-table allocation/pinning and `nvfp4_dense` paths;
- `serve-fast.sh` argument assembly and checkpoint `.source` validation.

**Design**
- Select loaders by registered quantization rather than filename fallback.
- Keep CSF/NVFP4 scale metadata associated with the exact packed tensor and shard rank.
- Pin only the intended PLE tensors. Refuse shard/table mismatches before CUDA allocation.
- Require `--language-model-only`; draft/target paths must not silently select a different checkpoint.
- Before porting `47377f1de5d`, compare existing `1594cd59914`, the MTP index plan and the actual indexed shards. Keep H4 head replacement as a separate experiment, not loader-family scope.

**Invariants**
- no model-wide BF16 or FP8 duplicate weights remain resident after successful load;
- loader conversion is failure-atomic: publish replacement only after all outputs validate;
- every scale group count and packed shape matches model config and tensor-rank partition;
- wrong checkpoint `.source` or missing QAD sidecar fails the launch.

**Tests/evidence**
- loader state-dict/TP shape tests, failed-mid-conversion rollback, PLE pin accounting;
- numeric oracle on representative FP4 blocks and 20 fixed prompts;
- RSS/VRAM before/after each layer and post-load; route/fallback counters;
- paired GSM8K/MMLU and CJK/tool-call quality gate.

**Exactness class:** exact. Requantization used only if proven checkpoint-equivalent by the owner-approved oracle.

**Rollback:** restore prior loader commit and cached immutable weights; never repair with a different checkpoint.

## F-NVFP4KV

**Scope:** remove startup/pool defects and preserve QSA NVFP4 K/V, scale and index layouts through eager, graph, prefill, decode, verify, reject and slot reuse.

**Files/modules touched**
- `python/sglang/srt/mem_cache/` pool configurator, memory pool and runtime resize;
- QSA attention/indexer decode and verify metadata;
- NVFP4 KV quantization, Cake decode, graph capture and pending-ring code;
- `python/sglang/srt/server_args.py` and memory diagnostics.

**Design**
- SGLang `#55385`: read V-head metadata without reading/dequantizing the full value pool. The known v3 method calls a value accessor for shape; on this recipe it may raise on a plain read rather than allocate 38 GiB, so the oracle is compatibility with the read-free metadata API.
- `#53163`/`b7df0693ff5`: own graph scratch for its full capture lifetime.
- Pennyroyal `8bb2512d895`: size graph page-table and packed scratch from allocated row capacity.
- Port these three once in `F-NVFP4KV`; do not split duplicate copies into FP4LOCAL or upstream-speed families.
- Build a single shape/byte ledger for token data, scales, compressed index, QSA pending ring, draft/Mamba aliases, graph workspaces and request state. Sum overlapping lifetimes; take max only for proven sequential reuse.

**Invariants**
- no full KV dequantization for metadata;
- packed K, V, scale and QSA index capacities address exactly the same token range;
- graph capture never holds freed or shorter scratch/page tables;
- reject, prefix-boundary, adaptive width and reused-slot state matches eager execution;
- capacity claims derive from allocated bytes, not a launch flag.

**Tests/evidence**
- layout/stride unit tests including non-aligned token rows and scale blocks;
- startup allocation trace before weights, after pools, after capture/autotune and after first 8K prefill;
- eager/captured numeric and state equivalence at D=16;
- no OOM at original effective `0.91`-style memory profile with >=1.2 M KV.

**Exactness class:** exact; metadata/correctness repairs may fix previously wrong output/state.

**Rollback:** disable only the failing fix family, restore the previous pool/layout, and do not reinterpret the run after changing `mem_fraction` or reserves.

## F-HICACHE-NVFP4-NIXL

**Scope:** implement mixed-format L2 first, then qualify file and NIXL POSIX independently. This closes the refusal introduced by `5ca80542911`; disk success never substitutes for a byte-exact L2 proof.

**Files/modules touched**
- `pool_host/mha.py`, `HostPoolGroup`, `QSACompressedPoolHost`, `MambaPoolHost` and scheduler admission;
- NVFP4 target K/V and scale sidecars; independent FP8 draft KV/index geometry;
- QSA compressed keys, pending ring and MRoPE request-slot state;
- GDN temporal/conv state, registered PLE short-conv/n-gram slot tensors and MTP/spec state;
- `hicache_storage.py` file adapter and `hicache_nixl.py` transfer/wait path, restart scanner and metrics;
- `ple_state_pool.py`, cancellation/fencing, quota and notes launcher/volume contract.

**Design**
Use a versioned typed record. Never copy a page through a dequantizing getter.

| Component | Required bytes/metadata |
|---|---|
| target K/V | packed E2M1 payload, real byte stride, token range, layer ID |
| target scales | token-linear E4M3 scale bytes (one/16) and calibrated per-model-layer global scale; no generic FP4 byte swizzle |
| QSA | compressed key/index, head layout; full pages at ratio 4 |
| pending | uncompressed pending keys and MRoPE for request slot, 20 ring rows at D=16; not a per-token disk pool |
| draft | FP8 K/V and compressed keys or a deterministic rebuild contract before first verify |
| recurrent/PLE | Mamba/GDN temporal+conv, PLE short-conv/n-gram slots and fresh slot epoch; static table remains process-wide |
| speculative | live MTP/accept/verify state required for continuation, or explicit safe rebuild boundary |
| commit record | prefix key, checkpoint/PLE/scales/tokenizer/draft/layout/page/engine/edition IDs, checksums, lengths, durable state |

L2 proof sequence:
1. Start at committed, page/compression-aligned prefix boundaries with matching recurrent checkpoint and an empty pending ring; otherwise carry the live suffix or recompute to the safe boundary.
2. Use typed anchors/sidecars with actual strides and layer mapping. `pool_host/mha.py`'s homogeneous logical-row model is insufficient for mixed target/draft formats.
3. Fence D2H/H2D, verify accept/reject and cancellation; publish into a fresh slot epoch only after all components validate. Free reservations on failure.
4. Compare bytes, per-step state/logits, acceptance and greedy continuation at partial acceptance, eviction, concurrent COW, cancel and slot reuse.

Durable L3 sequence:
1. Qualify `HiCacheFile` first: private temp write, payload flush, manifest last, file `fsync`, directory `fsync`, then durable ACK. Add whole-group publish semantics; current per-file LRU/replace is not a group commit.
2. Qualify NIXL POSIX separately: 4 KiB O_DIRECT alignment, registered pointers, bounded bounce paths, timeout/late-DMA handling and a durability barrier. Polling `DONE` alone is insufficient.
3. Key records by prefix chain and all asset/layout compatibility fields. Reserve staging, manifests, directory blocks and concurrent writes inside the 200 GiB footprint quota.
4. Reconcile orphan generations after kill/restart. Stale, corrupt or incomplete components are misses and recompute cold; they never reach scheduler admission.

**Peak ledger**
- 10 GiB host flag plus `GB×1e9` rounding, CLI page-up behavior, launcher reserve, pin rounding and transfer/staging copies are charged separately.
- Packed PLE already contributes about 26.82 GiB; 10 GiB L2 commits about 36.8 GiB before Python/engine/weights in flight/JIT/page cache/OS.
- Report PSS, cgroup peak/events, available RAM, pinned bytes and swap. Round down to complete typed groups and useful checkpoint slots.

**Invariants**
- byte-identical packed payload/sidecars where serialization is defined; state/logit bounds are frozen before transfer tests;
- target NVFP4 and draft FP8 geometry remain independent;
- K/V, scales, QSA, recurrent, PLE and required spec state restore as one epoch;
- no scheduler admission after rejected/incomplete load-back; `7faafd6fcc4` rollback and `7652dec4522` wakeup are HiCache acceptance dependencies;
- a hit has the same acceptance and greedy continuation as cold recompute;
- host and disk quotas include metadata/staging; file PASS is not NIXL PASS;
- device-only mode remains a successful fallback milestone.

**Tests/evidence**
- CPU round-trip/fault tests for aligned/non-aligned mixed formats, token-linear scales, corrupt/truncated/trailing records;
- file faults: ENOSPC, duplicate writer, eviction while read, kill before/after manifest/dir fsync, orphan recovery;
- NIXL faults: timeout, late DMA, short transfer, cancellation and registered-pointer/alignment proof;
- GPU L2 eviction/reload first, at 3 boundaries including partial accept, reused slot and COW; no disk enabled for this milestone;
- file then NIXL campaigns with 10 GiB RSS cap, 200 GiB footprint/usable payload, hit/miss/latency and restart proof;
- 2-hour pressure/restart and cold-recompute equivalence with GPU and host cold on a disk-read arm.

**Exactness class:** exact state restoration at L2; durable file and NIXL are separate exact-backend qualifications.

**Rollback:** disable the failed tier, retain records by format/backend version, and resume from the last lower milestone: device-only after L2 failure, device-only+L2 after file/NIXL failure.

## F-UPSTREAM-FIXES

**Scope:** port the ranked donor-v3 gaps as a dependency-ordered family stack, not an indiscriminate rebase.

**Files/modules touched**
- same QSA, NVFP4 pool, GDN, MTP, loader, FlashInfer overlay and scheduler paths named above;
- `flashinfer-overlays/` for FI `#10149`, QSA/GDN and MoE changes;
- regression/unit files adjacent to every port.

**Design/order**
1. keep `#55385`, `b7df0693ff5` / `#53163`, and `8bb2512d895` in `F-NVFP4KV`; keep shard filtering in FP4LOCAL/H4-MTP after existing-shard comparison;
2. prioritize FI `#10149` scale stride and `#10113` cross-sequence GDN NaN on both firing overlay variants, plus `75d24d4133a` clone tests and `f0285287b57` tracked dtype;
3. allow `9461ed19030` only with an approved corrected reference because checkpoint numerics change;
4. treat FI `#10402` as an ABI/numeric alternative to Cake, not a prerequisite;
5. defer grouped verify, sync removal, prewarm and MoE speed ports until profiling proves the route on a correct baseline.

**Invariants**
- every commit retains source SHA/PR in message or patch card;
- each sub-fix has a direct failing test or route counter before landing;
- conflicts are manually reconciled with v3 layout, not blindly accepted;
- output-changing sampling/correctness behavior is explicitly classified and not included in `normal` by default.

**Tests/evidence**
- upstream tests plus donor/v3 adapted tests;
- per-fix CPU/unit proof, 20-request smoke, family-level C1-C12 ABBA;
- no new failure among the 9 known baseline unit failures;
- source claim and local result stored separately.

**Exactness class:** mixed by patch: exact/correctness/sampling-fix. Normal edition only enables explicitly exact fixes.

**Rollback:** revert the offending landed family commit in reverse dependency order; preserve the source branch for HOLD-REWORK.

## F-OWN-KERNELS

**Scope:** A/B all retained own kernels, chiefly the four skipped SM120 SwiGLU MoE commits, against v3's `SGLANG_SM120_LOWM_MOE`.

**Files/modules touched**
- SM120 NVFP4 MoE runner, fused SwiGLU/CUTLASS code, shape/tactic tables and tests;
- `flashinfer_cutlass` route selection and route/fallback telemetry;
- PLE/dense/GEMV/QSA kernels only when v3 lacks an equivalent and the route is proven.

**Design**
- Build one clean family branch from the qualified device-only `speedy/v3` LKG.
- Use three arms: normal CUTLASS, donor `SGLANG_SM120_LOWM_MOE` toggled alone (off in normal and bounded to its supported low-M domain), then own runner.
- Compare identical shapes with expected route counters and component/state numeric oracles. Keep large-M native dense prefill and every other retained kernel in the inventory, not only the four MoE commits.
- Sweep `M=1,8,16,32,512,513,8192`; balanced/skewed/masked experts; activation-quantized and reference paths; alpha/beta/limit, routed scale, tails, workspace and capture.
- Reject a kernel only on correctness or concept. A slow, neutral, OOM or non-firing result remains OFF/HOLD-REWORK with the missing dependency/fallback.

**Invariants**
- `swiglu_alpha/beta/limit`, routing scale and finalize behavior match reference;
- workspace capacity is predeclared and replay-safe;
- actual candidate route fires; generic/v3 fallback count is zero in candidate evidence;
- no raw speed verdict at an identity-mismatched SHA.

**Tests/evidence**
- kernel numeric tests and pointer/lifetime tests;
- M sweep microbench, C1/C4/C8/C12 ABBA, 48/48, no NaN/Inf;
- same-image control/candidate/candidate/control;
- accept only if exactness and measured Pareto value are proven.

**Exactness class:** exact/deterministic relative to v3 normal.

**Rollback:** keep v3 built-in low-M MoE; set family flags off. Commit stays on retained branch and register entry remains HOLD-REWORK.

## F-H4-MTP

**Scope:** load only MTP shards selected by checkpoint header (`47377f1de5d`) and evaluate optional H4 head separately from the normal exact baseline.

**Files/modules touched**
- safetensors shard discovery/filter and model loader;
- Eagle/NEXTN draft worker, target/draft LM-head and graph buffers;
- `--speculative-draft-model-quantization` and draft vocabulary/token-map wiring.

**Design**
- filter shards by header/key hints before mapping the file set;
- prove the selected draft tensors cover every required key and no unrelated weight shard is retained;
- keep the FP4-Local model's shipped draft head as normal control;
- H4 BF16 replacement runs on a separately named edition only after exact loader/shard behavior passes.

**Invariants**
- missing/duplicate MTP key fails load;
- shard count, RSS and startup path match intended keys;
- token-map and graph-captured buffers reference the active draft head;
- H4 outputs never overwrite normal evidence or edition identity.

**Tests/evidence**
- malformed header, missing hinted shard, extra shard, TP and PP state-dict tests;
- per-item acceptance and target/draft logits; 256-token C1 smoke;
- load peak RAM/VRAM and startup delta; separate H4 quality and ABBA report.

**Exactness class:** shard-only loading exact; H4 head output-changing/experimental.

**Rollback:** re-enable shipped draft head and original shard set on normal.

## F-EDITIONS

**Scope:** isolate exact, output-changing, capacity and thinking experiments.

| Edition | Intended behavior | Production use |
|---|---|---|
| `normal` | exact FP4-Local/NVFP4 device route; retain only proven BF16/QSA/Cake/layout/speed changes | yes, after device-only LKG |
| `super` | `PRUNE_TAU=0.08`, `d4_rht`, H22 and FP8 HC | no; output-changing |
| `hyper` | adds low-M W4A16 MoE, draft/fused paths and L-OEA to `super` | no; output-changing |
| `hyperpro` | `hyper` stack plus ThinkingCap assets | no; assets and flags both identify the edition |
| `hyperloop` | loop/adapters plus packed MXFP4 | no; output/capacity-changing |
| `minigun` / `minigun32` | profiles, not editions: 416/368 resident experts; `minigun32` defaults to 1,703,936 tokens + MXFP4 | no; tier placement alone need not change math, but capacity/assets still differ |

**Files/modules touched:** edition manifest, `serve-fast.sh`, kernel/feature allowlists, launcher, benchmark identity.

**Invariants**
- edition is explicit, never inferred from omitted environment variables; resolve flags and required assets together (for example, a GDN comment and edition case can disagree);
- `normal` permits legitimate BF16 activations and proven exact QSA/layout/startup speedups, but excludes relative QSA prefill, approximation knobs, head replacement, low-M/MXFP4 bundles and unqualified kernel sets;
- `normal` fails on any forbidden experimental feature flag or asset;
- caches and evidence directories include edition and full identity;
- no output-changing edition can write accepted normal state or benchmark records.

**Tests/evidence:** manifest unit tests, duplicate/conflicting flag rejection, flags-off normal equivalence, separate quality/speed report per edition.

**Exactness class:** `normal` exact; all others experimental.

**Rollback:** force `FLASH_NEXT_EDITION=normal` and restart last accepted normal SHA.

## F-QUALITY

**Scope:** mechanical quality and completeness gate for every accepted family and release.

**Inputs**
- fixed prompt fixture with CJK-instruction, no-CJK-output prompts;
- required tool-call JSON-schema prompts;
- prose, code and long-context/NIAH prompts;
- GSM8K 250 and MMLU 250 paired sets;
- BetterBench levels C1,2,4,6,8,10,12 with exactly 48 requests each.

**Files/modules touched**
- notes: `tools/v3-quality-gate.sh`, fixed prompt manifest/hash, JSON schema validator and summary format;
- existing `tools/bench-run.sh`, `tools/acc-run.sh`, dispatcher review/merge hooks;
- no production output grammar may be weakened to pass the gate.

**Invariants**
- no output text is substituted or post-processed to hide leakage;
- tool-call output parses as JSON and validates against the fixed schema;
- benchmark run identity is expected SHA and completion is 48/48 at C1/2/4/6/8/10/12 in **each repeat**, with before/after endpoint identity and no hash drift;
- C12 is observed at 12 admitted requests (or a documented 16-seat preset), not merely 12 clients queued on an 8-slot server;
- a mock, partial, stale, foreign-URL or declared-but-unproven cache run is unqualified and never satisfies P8/ACCEPT.

**Tests/evidence**
- script negative tests for CJK leak, malformed JSON, 47/48, wrong engine SHA, missing startup identity, hash drift and dirty source;
- positive fixture run;
- paired 250+250 per-item IDs/errors, CJK checks only where forbidden, tool name/arguments/schema, NIAH, long prefill and mixed-load stability;
- every seven-load repeat has 48/48; C12 admission/observed concurrency evidence is linked separately from client count;
- independent reviewer checks generated summary and raw evidence.

**Exactness class:** detects and blocks output regression; itself has no model-output path.

**Rollback:** never override quality failure. Return family to HOLD-REWORK and relaunch last accepted SHA.
