# Mixed chunked prefill and decode for the GDN + QSA + MTP model

## Contents

- [Decision](#decision)
- [Scope and terms](#scope-and-terms)
- [Evidence](#evidence)
- [Design](#design)
- [Batch and metadata contracts](#batch-and-metadata-contracts)
- [GDN, QSA, and MTP paths](#gdn-qsa-and-mtp-paths)
- [Scheduler and token budget](#scheduler-and-token-budget)
- [CUDA graphs](#cuda-graphs)
- [Correctness, performance, and rollout](#correctness-performance-and-rollout)
- [Risks](#risks)
- [Change list](#change-list)
- [Quick wins](#quick-wins)
- [Review](#review)

## Decision

Implement mixed execution in two gates. Do **not** start by implementing simultaneous speculative verify rows and a prefill chunk in one target forward.

1. **Gate A: spec-aware mixed tail.** Adapt SGLang's existing **non-speculative** `MIXED` one-token-tail path to EAGLE/NEXTN spec-v2: a prefill chunk plus each running request represented as a one-token `EXTEND`. The mixed target step is eager. Spec-aware preparation supplies the bonus/next token and committed base length, while post-forward handling splits prefill draft extend from tail draft re-seeding. No current donor evidence shows this path has run with EAGLE.
2. **Gate B: bounded interleaving.** Tune small prefill chunks and decode priority using the `prefill_decode_interval`, admission guards, and a wall-time-aware chunk ceiling. This is the preferred initial product behavior.
3. **Deferred Gate C: mixed speculative verify.** Add per-row prefill versus target-verify metadata only if Gate A/B cannot meet the measured p95/p99 inter-token-latency objective. Gate C requires new GDN rollback/commit semantics, QSA row mapping, per-row speculative sampling, and dedicated eager/graph coverage. It is a separate family-sized change, not a flag cleanup.

This preserves the service benefit described by vLLM chunked prefill—decode progress is not paused behind an entire long prompt—without pretending that a one-token tail and a `1+K` verify tree are the same operation.

## Scope and terms

- **Prefill chunk:** `P` prompt tokens for one or more new requests.
- **Mixed tail:** `D` running decode requests, each contributing exactly one committed/next token as a one-token extend.
- **Verify rows:** speculative target rows, normally `D * (1+K)` for a linear `K`-token draft, or a row layout described by the verify tree.
- **Committed token:** a token accepted by target verification. Draft tokens do not count toward useful throughput until accepted.
- **MIXED mode:** scheduler batch mode. It is metadata/layout, not permission to execute all per-row workloads in any forward mode.

The design target is the Qwen4-Exp/Flash-Next hybrid: 36 GDN linear-attention layers, 12 QSA full-attention layers, and MTP/NEXTN (EAGLE-family in SGLang).

## Evidence

### vLLM reference

Local evidence from the earlier source audit records vLLM's common shape: reserve `1+K+lookahead` tokens per speculative decode request, build cumulative logit-offset metadata per row, represent a prefill row with one sampled logit (from its final chunk token) and a verify row with `1+K` logits, and reject/sample within each row boundary. Mixed/varied compilation shapes use piecewise or eager execution; full decode CUDA graphs are used for stable uniform decode shapes (`docs/perf-2026-11-21/11-MIXED-SPEC-SPIKES.md`, citing the audited vLLM checkout at `4388bec`). No vLLM checkout is present in the current workspace, so this design uses the repository's recorded line-level audit rather than claiming a fresh current-vLLM measurement.

The transferable contract is explicit row metadata:

```text
row offsets:        [0, P, P+1, ...]
row kind:           PREFILL | DECODE
query rows:         P       | 1             (Gate A)
                    P       | 1+K or tree  (Gate C)
logits span:        one per final chunk token, or per verify tree row
```

A token budget alone is insufficient: QSA prefix repacking and GDN recurrent work scale with request lengths and prefixes, while speculative reserve scales with draft width and lookahead, not only the newly appended token count.

### Current SGLang donor checkout

The active engine reference is `/srv/community-repos/speedy-sglang` at `f9bf31ad1a7`. The task's premise is partly stale there:

- `server_args.py:10205-10209` has a speculative check whose assertion text is contradictory: it asserts `not enable_mixed_chunk` while saying mixed chunk is required. `arg_groups/speculative_hook.py:720-729` also resolves `enable_mixed_chunk=False` for EAGLE/NEXTN, so the practical result is that the user flag is not retained.
- `managers/scheduler.py:3559-3577` creates `MIXED` only when enabled, with running requests prepared for one-token decode, and forbids the mix with logprobs or `input_embeds`.
- `managers/schedule_batch.py:2793-2824` rewrites every running request to a one-token extend, appends `extend_lens=1`, and records `decoding_reqs` separately. The speculative decode-preparation path early-returns before establishing the ordinary one-token decode inputs, so this is not a working EAGLE mixed path and is not a verify-row batch.
- `speculative/eagle_worker_v2.py:2271-2309` dispatches a whole batch containing extend work to target prefill, then `_draft_extend_for_prefill` over the batch; it does not consume `decoding_reqs`, split tail-row draft re-seeding, or mix target verify with prefill rows.
- `forward_batch_info.py:742-749,880-910` builds extend lengths/prefix positions for a mixed batch as extend metadata.
- `model_executor/runner/prefill_cuda_graph_runner.py:1516-1527` normalizes `MIXED` to `EXTEND` for graph guards. The current correct baseline should nevertheless keep the Gate A mixed step eager until replay is proven across the GDN, QSA, and speculative hidden-state paths.
- `server_args.py:10214-10217` requires chunk size to be divisible by page size.

Thus Gate A must first adapt the non-speculative one-token-tail plumbing to spec-v2, conditionally lift the EAGLE guard, and prove token/state ownership. It must not claim that the donor already supports EAGLE mixed tails or simultaneous speculative verification.

## Design

### Gate A batch composition

For one scheduler step:

1. Admit at most one prefill request chunk, or a small bounded set when the scheduler's existing admission path permits it.
2. Append every eligible running decode request as one one-token extend row.
3. Assign a batch-wide `MIXED` mode plus explicit per-request `row_kind`, `query_start_loc`, `prefix_len`, and `extend_len` metadata.
4. Prepare running-tail rows from spec-v2 state: use the draft input's bonus/next token, its committed `seq_lens` base, and reserve the corresponding KV token. Do not rely on the ordinary `prepare_for_decode` early-return path or `output_ids[-1]`.
5. Run the target model once as extend. For the running rows, the input token is the spec-aware committed/next token at the committed sequence end.
6. Split post-forward draft handling: prefill rows use `_draft_extend_for_prefill`; running-tail rows are re-seeded from committed target hidden state without replaying them as new prompt chunks. Do not draft and verify inside this same forward.
7. On the following scheduled step, resume the standard graphed draft/target-verify pipeline for all decode-eligible requests.

Eligibility excludes:

- requests with output/input logprobs;
- requests using `input_embeds`;
- beam or grammar paths not proven by metadata tests;
- requests whose next KV, Mamba, or speculative reservation does not fit;
- a mixed batch whose QSA or GDN metadata shape is not representable without padding ambiguity.

The batch fails closed to serial prefill/decode rather than guessing row ownership.

### Gate C batch composition (deferred)

Gate C extends the flat token batch with both a prefill segment and `PREFILL`, `VERIFY`, and `BONUS` row spans. Its acceptance is per-row and writes state only for the accepted prefix. It needs a real heterogeneous-forward metadata contract; reusing `extend_lens=1` for verify tails is incorrect.

Do not implement Gate C with a batch-wide `is_extend()` branch, because it would route verify rows through draft prefill and omit the speculative tree/sampler semantics.

## Batch and metadata contracts

Add a compact, device-resident row descriptor derived from CPU scheduler data:

| Field | Gate A | Gate C |
|---|---|---|
| `row_kind` | `PREFILL`, `TAIL_EXTEND` | `PREFILL`, `VERIFY`, `BONUS` |
| `query_start_loc` | cumulative token offsets, CSR | same, with padded verify-tree rows explicit |
| `query_len` / `extend_len` | chunk length or 1 | chunk length or verify-tree width |
| `prefix_len` | committed/cached prefix | committed target prefix before verify |
| `position_start` | first logical position | start per row plus tree parent positions |
| `out_cache_start` | first token slot per row | same; all tree slots reserved before forward |
| `logit span` | last chunk token / one tail token | all target verify tokens |
| `state slot` | Mamba slot and cache-mode contract | same plus snapshot/rollback indices |
| `spec state version` | draft seed after tail output | per-row pre-verify and post-commit version |
| `padding mask` | real token count | required for graph bucket padding |

Invariants:

- `sum(query_len) == num_token_non_padded`.
- `query_start_loc[-1] == num_token_non_padded`.
- every QSA row maps to exactly one request and no padded row crosses a request boundary;
- every GDN update maps to exactly one request state slot;
- a running tail starts at the committed end, not the last visible overlap-scheduler buffer;
- every speculative slot is reserved before any verify kernel runs;
- a failed tail/prefill batch does not publish partial state as committed.

## GDN, QSA, and MTP paths

### GDN

Gate A uses the normal extend recurrence. The recurrent state and convolution window are indexed per request. The GDN backend already distinguishes non-target-verify extend work and computes the causal recurrent update from `query_start_loc`, prefix state, and cache indices (`linear/gdn_backend.py:647-714,977-1012`).

Requirements:

- running tails use one-token segments with the committed prefix state;
- chunk checkpoints and `mamba_track_mask` remain request-local;
- non-contiguous state pools gather and scatter by slot without cross-row writes;
- no target-verify snapshot/ReplaySSM path is entered for the tail rows;
- after tail output, accepted target state becomes the seed for the resumed draft worker.

Gate C cannot reuse this path blindly. Verify rows must snapshot or replay every candidate branch and commit only the accepted recurrent path. This needs the existing target-verify recovery protocol, but with a nonuniform subset of mixed rows. It is the main GDN correctness risk.

### QSA

Gate A uses QSA extend metadata. Chunk rows and one-token tails share paged K/V metadata, but lengths differ. Build `token_to_batch_idx` from each request's `extend_seq_lens`; do not infer it from one query row per request (`qwen_sparse_attn_backend.py:885-934`).

Requirements:

- compressed index keys and pending QSA group state advance in logical-position order per request;
- chunk boundaries preserve mRoPE/position, top-k selection, and pending-group counters;
- NVFP4 pages and scale sidecars are allocated for the whole chunk plus tail;
- QSA output sampling selects only the final real row for each prefill request and the one real row for each tail.

For Gate C, verify rows have variable `1+K` or tree fan-out, and a row must not be treated as a normal contiguous extend. Add a speculative mixed-row metadata branch rather than overloading the ordinary extend mapping. Existing QSA code already has a separate speculative paged mode; that logic is the starting point.

### MTP / EAGLE

Gate A is intentionally not a simultaneous speculative step:

- the mixed target forward captures full target hidden state for the prefill/draft seed path;
- `eagle_worker_v2` performs draft extend for prefill requests;
- running-tail rows resume normal EAGLE on the next pure generation step;
- no accepted/rejected prefix is committed from a speculative tree in the mixed forward.

This avoids the largest current blocker: whole-batch `is_extend()` dispatch. Gate C requires refactoring `EagleWorkerV2.forward_batch_generation` into a per-row plan, or splitting target attention forward from draft/verify orchestration. The per-row target logits must then feed the existing rejection sampler with row spans and accepted-prefix recovery.

## Scheduler and token budget

The scheduler should use a hierarchical budget rather than a global token count alone:

```text
reserved_tokens = sum(running_reserve(req)) + prefill_chunk
available_tokens = min(page/KV room, speculative reserve, Mamba state/admission room)
chunk = min(configured_chunk, available_tokens, wall_time_chunk_cap)
```

For Gate A, reserve for each running request:

- one target tail token now;
- the KV page/position needed to publish it;
- the normal next-step draft/target verify reserve (`1+K` plus lookahead) for the resumed speculative step;
- QSA index-key/pending-ring capacity;
- one valid GDN state slot and any overlap/checkpoint capacity.

Admission order:

1. retain all eligible running decode requests;
2. retract/abort only through existing KV/GDN fail-safe policy;
3. use remaining token and latency budget for the prefill chunk;
4. if no chunk fits, run pure decode;
5. if a mixed metadata path is ineligible, fall back to serial prefill/decode, never partial state.

The chunk ceiling should be calibrated from observed wall time by prompt prefix length. A 1K chunk against a 128K prefix may be more expensive than an 8K fresh chunk because QSA currently repacks/scans prefix-dependent data. Initially sweep 64, 256, 512, 1024, 2048, and 4096 tokens under active decode; do not use 8192 as the mixed default.

`prefill_decode_interval` remains an independent cadence control:

- after a pure/mixed prefill step, defer subsequent prefill for `N` decode steps;
- use 0 for maximum mixing, 1 for decode-priority A/B, and a small sweep for saturation tests;
- synchronize the same cadence across DP ranks.

## CUDA graphs

The initial graph policy is:

- pure decode and target-verify: existing CUDA graphs;
- Gate A mixed step: eager `EXTEND`, including the running one-token tails;
- pure prefill: existing eager or prefill-graph policy only;
- rare shapes, logprobs, embeddings, and metadata fallbacks: eager.

Do not describe this as "decode graphed inside a mixed graph." A mixed batch has one flat model forward, so one graph topology cannot contain a normal decoded request and an eager prefill request independently unless the kernels are deliberately partitioned into piecewise graphs. The first implementation sacrifices that capture to preserve correctness and latency bounds.

A later optimization can piecewise-capture stable segments if profiling shows graph-launch overhead matters, but graph keys must include:

- prefill/chunk token bucket;
- running-tail count;
- request count and row offsets;
- GDN state/checkpoint mode;
- QSA backend and index dtype;
- speculative width/tree shape;
- capture hidden-state mode and sampling/logprob route.

Gate C cannot use a fixed uniform decode graph as-is. It needs separate per-row sampling/verify spans and either eager mixed execution or a new keyed piecewise graph family.

## Correctness, performance, and rollout

### Static and CPU checks

- unit-test row-offset building and mixed eligibility;
- test the donor's resolved synchronous spec-v2 input-token selection; add overlap only if a future configuration proves overlap is enabled for the exact mixed mode;
- verify no mutation leaks from `mix_with_running` into the running batch;
- test GDN slot mapping, QSA mapping, and page reservation with uneven row lengths;
- negative tests: logprobs, input embeddings, beam, insufficient KV/GDN room, padded QSA ambiguity;
- serialization/metrics test for resolved `enable_mixed_chunk` (requested versus effective value).

### GPU correctness gates

Compare mixed Gate A against serial scheduling, target-only recomputation, and the pure non-mixed speculative path:

- deterministic greedy token identity at every boundary for at least 100 short and long prompts;
- per-layer logits/state oracle on chunk sizes crossing 64/256/512 and page boundaries;
- synchronous spec-v2 scheduler arm; run an overlap arm only if the resolved launch still enables overlap for this mode;
- GDN cache checkpoint/fork/retract/cancel/slot-reuse cases;
- QSA prefix reuse, chunk boundary, compressed-index pending group, and long prefix;
- EAGLE resume, accepted length, bonus token, rejection, EOS, stopping, grammar, and logprob fallback;
- no cross-request writes into padded rows;
- no Traceback, illegal access, retraction, eviction, or graph miss in valid benchmark runs.

### Service benchmark

Use the same engine/image/checkpoint/cache state and mixed-arrival request stream. Keep the benchmark free of artificial admission bottlenecks (`max-running-requests 12`, enough Mamba slots, adequate KV). Compare:

- serial chunked prefill;
- Gate A mixed with chunk sweeps 64/256/512/1024/2048/4096;
- `prefill_decode_interval` 0/1/2;
- C1, C4, C8, and C12;
- short and long prefixes.

Report TTFT, p50/p95/p99 ITL, committed aggregate throughput, accepted tokens/step, acceptance rate, queue delay, fairness/starvation, GPU busy, graph hit rate, retraction/eviction count, and prefill chunk wall time.

Expected outcome is a **latency/smoothness gain**, not an unconditional throughput gain:

- long-prompt prefill should stop creating a full-step decode stall;
- p95/p99 ITL should improve when decode rows are active;
- TTFT may improve through earlier admission or worsen from frequent decode interruptions;
- aggregate throughput is expected to be roughly flat to modestly lower in eager mixed steps, because a captured decode graph becomes an eager extend forward;
- Gate A is justified if service latency improves without materially reducing committed tokens/s or correctness.

No numeric speedup is predicted until the P16 profile exists.

### Rollout

- Default off.
- Enable for EAGLE/NEXTN only after Gate A L0/L1/L2 correctness gates.
- Start with chunk <=1024 and `prefill_decode_interval=1` unless measurements support another point.
- Keep explicit fallback counters for every ineligible cause.
- Promote by model/backend/state-mode matrix; do not infer that another hybrid attention or speculative algorithm is safe.

## Risks

| Risk | Impact | Mitigation / gate |
|---|---|---|
| Running tail uses a delayed or bonus token twice | wrong output, duplicate state | exact committed-token oracle; synchronous tests first, overlap only where the exact resolved mode enables it |
| GDN tail and draft resume advance state at different bases | recurrent divergence | state/logit comparison after each mixed boundary; one state owner/commit point |
| GDN verify replay mixed with prefill (Gate C) | silent accepted-state corruption | defer; per-row snapshot/rollback tests before implementation |
| QSA pending index ring/group crosses chunk boundary incorrectly | wrong sparse selection | boundary and long-prefix oracle; assert logical positions and group counters |
| QSA repack cost dominates mixed chunk | no latency gain | prefix-length-aware wall-time chunk cap; profile 128K+ prefixes |
| Batch-wide EAGLE extend dispatch bypasses verify | lower acceptance/incorrect resume | Gate A explicitly resumes spec next step; Gate C gets new per-row dispatcher |
| Mixed graph guard or shape captures padded writes | cross-request output | eager Gate A; prohibit mixed graph until keyed captures and scrub tests pass |
| KV/Mamba/spec reserve underestimated | retraction/abort | reserve all next-step structures before forward; pure-decode fallback |
| Token-budget equality hides expensive prefix work | unpredictable ITL | scheduler records predicted wall-time/work, not only tokens |
| Prefill starvation or decode starvation | poor fairness | decode-first admission and per-request age; interval sweep and fairness metric |
| Logprob/embedding/beam paths mis-map logits | output API breakage | fail closed to serial path |
| Performance gain disappears at C8/C12 because weights already fill GPU | unnecessary complexity | gate promotion on measured latency and accepted-token/s, not premise |

## Change list

All engine paths below are relative to `/srv/community-repos/speedy-sglang/python/sglang/srt/`.

| Stage | File(s) | Change | Effort |
|---|---|---|---|
| A0 | `arg_groups/speculative_hook.py`, `server_args.py` | replace the forced EAGLE reset and the unconditional spec assertion with one capability-controlled decision: `none`, `tail-only`, or `full-verify`; retain only EAGLE/NEXTN tail-only for Gate A | S/M, 1-2 days |
| A0 | `speculative/spec_info.py` | add the explicit mixed capability and model algorithms by `NONE`, tail-only, full-verify | S, 0.5 day |
| A1 | `managers/scheduler.py` | expose resolved ineligibility metrics, reserve tail+next-spec capacity, support wall-time chunk cap and decode-priority fallback | M, 1-2 days |
| A1 | `managers/schedule_batch.py` | add spec-aware tail preparation, taking the bonus/next token and committed base from draft state; formalize row metadata and immutable tail ownership | M/L, 2-3 days |
| A1 | `model_executor/forward_batch_info.py` | carry row descriptors and row spans; reject ambiguous padded layouts; populate CPU/GPU mirrors | M, 1-2 days |
| A2 | `layers/attention/linear/gdn_backend.py`, linear metadata | validate one-token mixed recurrence and state commit; add row-local GDN assertions/checkpoints | M, 1-2 days |
| A2 | `layers/attention/qwen_sparse_attn_backend.py`, QSA metadata | use mixed request lengths/row spans; protect index-ring/group state; add fail-closed mapping checks | M/L, 2-3 days |
| A2 | `speculative/eagle_worker_v2.py` | split post-forward work: `_draft_extend_for_prefill` for prefill rows and committed-state draft re-seed for tail rows; validate resumed spec state | M/L, 3-5 days |
| A3 | `model_executor/runner/*` | keep Gate A eager; add counters/assertions rather than mixed CUDA capture; only later optimize piecewise graph keys | S/M, 1-2 days |
| A4 | `test/` scheduler, GDN, QSA, spec tests | metadata, oracle, synchronous spec-v2 (overlap only if the resolved mode enables it), boundary, fallback, graph-eager and service tests | L, 3-5 days |
| B | same scheduler/QSA/GDN/metrics paths | wall-time chunk predictor, interval sweep, fairness and rollout flags | M, 2-4 days after evidence |
| C | scheduler + GDN/QSA + `eagle_worker_v2.py` + runner/graphs | true heterogeneous prefill/verify rows, per-row sampler/rollback, piecewise graph support | XL, 2-4 engineer-weeks plus L2/L4/L5 validation |

Estimated Gate A/B implementation is 2-4 engineer-weeks including the spec-v2 tail adaptation, review, and GPU validation. Gate C is not justified until Gate A/B misses a measured SLO and should be tracked separately.

Documentation and recipe changes in this repository:

- `docs/concept/mixed-chunk.md`: this design and decisions;
- `docs/concept/sm120-architecture.md`: replace the stale “unsupported” description and reference this gate plan;
- `bench/`: mixed-arrival profile, benchmark identity, counters, and results for a later GPU ticket;
- `tasks/reports/`: task evidence and rollout decision.

## Quick wins

1. **Tune `prefill_decode_interval`.** Try 0, 1, and 2. It is already scheduler-local and can reduce uninterrupted decode interruptions without a new metadata path.
2. **Smaller chunks under decode load.** Keep the normal 8192 chunk for idle/prefill-only traffic, but use a smaller latency cap (start 512 or 1024) whenever running requests exist.
3. **Decode-first admission.** Never consume the entire remaining token budget with a prefill chunk; reserve a complete normal speculative next step for each runner before admitting prefill.
4. **Prefix-aware chunking.** Reduce the chunk for long prefixes, where QSA prefix gather/repack can dominate; one token budget does not predict wall time.
5. **Instrument first.** Count mixed eligibility, fallback reason, prefill chunk size, active tail rows, chunk duration, ITL, and resumed-spec acceptance. This separates a scheduler issue from a kernel-cost issue.
6. **Disable mixed for unsafe request features.** Preserve serial fallback for logprobs, input embeddings, and unproven beam/grammar rows; do not block the common coding-agent path.

These quick wins are independently reversible and can land before Gate C. `prefill_decode_interval` is a policy lever, but it does not eliminate a large first prefill; small dynamic chunks do. The best early result likely combines both.

## Review

- 2026-12-03: Opus review found `HOLD-REWORK` because Gate A was described as an existing EAGLE/NEXTN path. Resolved in the design by requiring spec-v2 tail preparation and split draft re-seeding, correcting both the server guard and capability reset, aligning the architecture note, limiting validation to the resolved synchronous spec-v2 mode unless overlap is proven, and raising Gate A/B effort to 2-4 engineer-weeks.
- Acceptance status after re-review: recorded in `tasks/reports/task_026.md` and, if completed, `tasks/reports/task_026.review.md`.
