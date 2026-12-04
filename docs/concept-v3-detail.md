# HyperBurst v3 family concept

This document expands `docs/plan-v3-2026-12.md`. Engine paths are relative to `/srv/community-repos/speedy-wt/V3`; notes/evidence paths are relative to this repository. No family is complete without a QFN register state, family trailer, review, merged ref and pushed remote identity.

## Common contracts

| Contract | Required implementation |
|---|---|
| Exact normal | edition `normal` may not enable `super`/`hyper` math changes or `hyperpro`/`hyperloop`/`minigun` state |
| No fallback verdict | a run that takes BF16/FP8/generic fallback is diagnostic, not evidence for the candidate kernel |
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
- SGLang `#55385`: read V-head metadata without reading/dequantizing the full value pool.
- `#53163`/`b7df0693ff5`: own graph scratch for its full capture lifetime.
- Pennyroyal `8bb2512d895`: size graph page-table and packed scratch from allocated row capacity.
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

**Scope:** implement the host/L3 paths that commit `5ca80542911` intentionally refuses for QSA NVFP4 device pools.

**Files/modules touched**
- HiCache host pool, scheduler admission, radix/backup and load-back ordering;
- `python/sglang/srt/mem_cache/` NVFP4 K/V serializers and device transfer paths;
- QSA compressed index and scale sidecar serializers;
- Mamba/GDN recurrent state, PLE metadata and MTP/speculative state;
- NIXL/file backend, durable completion acknowledgement, restart scanner and metrics;
- notes launcher/env/volume contract.

**Design**
Use a versioned, checksummed block record:

| Component | Required bytes/metadata |
|---|---|
| K/V | packed NVFP4 payload plus shape, stride, token range |
| scale sidecars | packed K/V scale payloads, block shape, swizzle, endian/version |
| QSA | compressed keys/index, head layout, pending/producer metadata |
| recurrent | Mamba/GDN state and slot epoch |
| speculative | MTP accept/verification state only when it affects continuation |
| PLE | exact table/owner identity or deterministic rebuild marker |
| commit record | family format version, source/candidate SHA, checksum, lengths, fsync/durable state |

Allocation and transfer sequence:
1. host quota is 10 GiB; file backend quota is 200 GiB;
2. reserve complete record capacity, not only K/V payload;
3. copy/serialize all components into private staging;
4. checksum and atomically publish the manifest;
5. emit a durable acknowledgement after NIXL/file completion;
6. on load, validate every sidecar and epoch before returning a slot to scheduler;
7. on any gap/corruption, reject load and cold-recompute without publishing a cache hit.

**Invariants**
- K/V, scales and QSA state commit and restore as one unit;
- no scheduler admission after a rejected/incomplete load-back;
- a durable hit has the same greedy continuation as cold recompute;
- host and disk quotas include metadata; overflow cannot partially admit a block;
- flags-off/device-only mode retains behavior of the qualified baseline.

**Tests/evidence**
- CPU round-trip for aligned/non-aligned layouts, scale swizzle and corrupt/truncated/trailing records;
- mocked NIXL failure: timeout, short write, reordered completion, restart after publish-before-fsync;
- slot rollback and Mamba/GDN epoch tests;
- GPU eviction/reload at 3 deterministic boundaries, including prefix boundary and reused slot;
- Prometheus hit/miss/bytes/latency proof; 10 GiB RSS cap; 200 GiB disk quota;
- 2-hour pressure/restart test and cold-recompute equivalence.

**Exactness class:** exact state restoration. A cache hit with different output is a correctness failure.

**Rollback:** keep device-only mode enabled; reject the new L3 records by format version, remove/retain candidate files under an archive key, and rebuild cold state.

## F-UPSTREAM-FIXES

**Scope:** port the ranked donor-v3 gaps as a dependency-ordered family stack, not an indiscriminate rebase.

**Files/modules touched**
- same QSA, NVFP4 pool, GDN, MTP, loader, FlashInfer overlay and scheduler paths named above;
- `flashinfer-overlays/` for FI `#10149`, QSA/GDN and MoE changes;
- regression/unit files adjacent to every port.

**Design/order**
1. correctness: `#55385`, `b7df0693ff5` / `#53163`, `8bb2512d895`, FI `#10149`;
2. loader: Pennyroyal `47377f1de5d`;
3. GDN/QSA: FI `#10402`, `#10113`; `9461ed19030`, `f0285287b57`, `75d24d4133a`;
4. exact speed: `ddc097ae751`, `4593b484412`, `fa7f8c755c2`, `49b9657aba9`, `aae809debbf`;
5. startup/prewarm and other P2/P3 work only if the integrated stack remains exact.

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
- Build one clean family branch from current accepted `speedy/v3`.
- Compare candidate and v3 equivalent at identical shapes, with route counters and numeric oracles.
- Sweep `M=1,8,16,32,512,513,8192`; balanced/skewed/masked experts; decode and prefill; captured and eager execution.
- Reject a kernel only on correctness or concept. A slow, neutral, OOM or non-firing result remains HOLD-REWORK with the missing dependency/fallback.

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
| `normal` | exact owner decisions; most new v3 kernels off | yes |
| `super` / `hyper` | `PRUNE_TAU`, `d4_rht` dense, H22 `lm_head` | no; output-changing |
| `hyperpro` | ThinkingCap overlay | no; later separate edition |
| `hyperloop` | looped execution + MXFP4 KV | no; output/capacity-changing |
| `minigun` | expert tiering, roughly 1.7 M KV claim | no; not an NVFP4 normal route |

**Files/modules touched:** edition manifest, `serve-fast.sh`, kernel/feature allowlists, launcher, benchmark identity.

**Invariants**
- edition is explicit, never inferred from omitted environment variables;
- `normal` fails on any forbidden experimental feature flag;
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
- benchmark run identity is expected SHA and benchmark completion is 48/48 at every level;
- a mock run is explicitly unqualified and never satisfies P8/ACCEPT.

**Tests/evidence**
- script negative tests for CJK leak, malformed JSON, 47/48, wrong engine SHA, missing evidence and dirty source;
- positive fixture run;
- 250+250 paired score delta, fixed prompt results, all 336 concurrency requests complete;
- independent reviewer checks generated summary and raw evidence.

**Exactness class:** detects and blocks output regression; itself has no model-output path.

**Rollback:** never override quality failure. Return family to HOLD-REWORK and relaunch last accepted SHA.
