# U2-A06 R3 — manager/entrypoint/disaggregation ownership (hunk-level)

Read-only adjudication 2026-12-05 (subagent). No engine edits, no GPU, no port 30000, no
commit to the engine tree. Inputs: base `41f37db40fa` (`u2/wip` tip, A06 R2 complete) vs REF
`0bacb363cf5` (U1 reference, merge of upstream `2b71d22`), merge-base verified as
`2b71d22d6a0`. Files reviewed: `managers/scheduler.py`, `managers/tokenizer_manager.py`,
`managers/detokenizer_manager.py`, `managers/utils.py`, `managers/data_parallel_controller.py`,
`managers/scheduler_components/weight_updater.py`, `managers/overlap_utils.py`,
`entrypoints/engine.py`, `distributed/bootstrap.py`, `disaggregation/decode.py`,
`disaggregation/prefill.py`. Every producer/consumer claim below was re-verified by
`git grep` at both immutable trees; card assignments come from `docs/u2/families-u2.tsv`
and the binding decisions in `U2-A06-ownership-decisions.md` (Q1–Q5) and
`U2-A06-hp-r3-preflight.md`.

## Verdict summary

| File | Hunk | Verdict | Owner | Basis |
|---|---|---|---|---|
| scheduler.py | donor header line | EXCLUDE cosmetic | — | U2 PORT files carry no `Modified by aiueo52` header (0 matches under managers/entrypoints/disaggregation/distributed at base; headers exist only in COPY-ed whole files) |
| scheduler.py | `from sglang._front_timing import front_phase` | EXCLUDE front timing | A11 | module absent at base; ships atomically with A11 (row `python/sglang/_front_timing.py`, C01/A11-owned per HP R3) |
| scheduler.py | `front_phase("tokenizer_processor_done")` in `__init__` | EXCLUDE front timing | A11 | boot.tsv phase mark |
| scheduler.py | `front_phase("child_imports_done")` in `run_scheduler_process` | EXCLUDE front timing | A11 | boot.tsv phase mark |
| scheduler.py | import `graph_capture_gc_phase` from `model_executor.runner.base_cuda_graph_runner` | **ACCEPT A06** | A06 | producer already at base (`base_cuda_graph_runner.py` L58, `@contextmanager`, gated `SGLANG_GRAPH_GC_COLLECT`, declared by R2 `052a7a346e3`) |
| scheduler.py | `init_all_cuda_graphs`: `getattr(self.draft_worker,"validate_dl_length_storage")` call + wrap all three stages in `graph_capture_gc_phase()`, order target → DeepGEMM refresh → draft unchanged | **ACCEPT A06** (both lines) | A06 | HP R3 PASS ruling; producer `validate_dl_length_storage` is an A09 `eagle_worker_v2.py` row but the getattr guard makes the consumer strictly inert at this head (same precedent as the R2 HiCache COW-wait getattr); wrapper is a base-present producer |
| scheduler.py | `_vt_grammar_refusal` helper + call in `_finish_generate_request` | DEFER | A09 SPEC | consumers `_vt_enabled`/`_vt_grammar` exist only in REF `eagle_worker_v2.py`; key `SGLANG_RND_VT_GRAMMAR` read via `vt_policy.py` (A09 row, Q4 decision: `_VT_*` lands atomically with `vt_policy.py`); error string quotes donor `STACK_D=0` launcher semantics — no A06 consumer |
| scheduler.py | `ple_defer.wait_all("scheduler ready")` before `pipe_writer.send(...)` | **ACCEPT A06** | A06 | module `model_loader/ple_defer.py` + `wait_all(where)` present at base (A03 `f018975ef34`, A05 C5); **zero scheduler-side join exists at base** (tree-wide `wait_all(` grep finds only unrelated mori transport) → without this hunk the PLE table load is never joined before readiness. REF call sites: `scheduler.py` L7940/7942 (+loader/ple_early/qwen4_exp, which are C02/A03b/A05 rows) |
| scheduler.py | `oea_prologue.mark_serving()` in `run_scheduler_process` | EXCLUDE | LOSSY/LATER | binding Q3 decision: OEA dir absent at base, keys excluded; lands with `oea_prologue.py` first consumer |
| tokenizer_manager.py | donor header | EXCLUDE cosmetic | — | as above |
| tokenizer_manager.py | `except BaseException as exc` rebind + `_abort_unfinished_single()` (introduced by `d21289fb923` flash-next-fast) | EXCLUDE — dead code, HOLD-REWORK | A12 audit row | tree-wide REF grep: the method has **no call site anywhere, even in REF**; `exc` is unused. The base already owns the live path (`_release_req_states_on_failure`). Shipping an uncalled private abort path violates "keep the stock path testable" and adds an untestable branch. Cheapest proof: search later donor/U1 series for the intended call site (e.g. a `finally:`/GeneratorExit wiring); only then port pair-wise with a CancelledError/GeneratorExit CPU test, else record DROP-diagnostic at A12 |
| detokenizer_manager.py | donor header | EXCLUDE cosmetic | — | as above |
| detokenizer_manager.py | `import os` + `SGLANG_IMPORT_GC_OFF=1 → gc.enable()` in `run_detokenizer_process` | **ACCEPT A06** | A06 | same boot-GC unit A06 R2 already owns (`41f37db40fa` model_runner `_boot_gc_setup`); key is read via raw `os.environ` everywhere (no environ.py declaration needed — base `model_runner.py` precedent); producer set is launcher-side (`serve-fast.sh` L289 export, `server.py` L37–46 GC timer = A10/C01 LAUNCHER rows) so the hunk is default-off/inert until A10 |
| managers/utils.py | donor header | EXCLUDE cosmetic | — | as above |
| managers/utils.py | `GenerationBatchResult.draft_context_topk_ids` field | DEFER | A09 SPEC | first consumers are REF `layers/logits_processor.py`, `model_executor/runner/decode_cuda_graph_runner.py`, `speculative/eagle_worker_common.py`, `speculative/eagle_worker_v2.py` (all NOT-TOUCHED A09 rows); no A06 consumer → excluded with the width-table/ctx-vocab cluster; do not ship a dead dataclass field |
| data_parallel_controller.py | header + `front_phase` import + `front_phase("spawn_scheduler", child_pid=…)` | EXCLUDE entirely | A11 | whole file delta is front timing + header only; no A06 runtime content |
| weight_updater.py | donor header | EXCLUDE cosmetic | — | as above |
| weight_updater.py | `pb_recovery_fence` import + `wait_for_pending_commit(req_to_token_pool.mamba_pool, host=True)` before KV/CUDA-graph tag release | **ACCEPT A06** | A06 | producers `mem_cache/pb_recovery_fence.py` (`wait_for_pending_commit`, `_PB_TRIM5 = HBMTP_PB_TRIM5 default "0"`) and `mamba_checkpoint_pool.py` consumer sibling are at base (A06 FC-1 chain `1b0b05c3d02`/`52c6066cf15`); strictly gated/inert by default; keeps the A04 fence semantics intact per HP R3 ("retain A04 pb_recovery_fence behavior") |
| overlap_utils.py | donor header | EXCLUDE cosmetic | — | as above |
| overlap_utils.py | `draft_support_probs`/`draft_support_tokens`: RelayPayload fields, `from_draft_input` pass-through, FutureMap buffers + two staging sites | DEFER | A09 SPEC | producer is `kernels/ops/speculative/sparse_rs.py` (RS2, `SGLANG_OPT_SPEC_SPARSE_RS`) plus `eagle_info.py`/`eagle_worker_v2.py`/`eagle_utils.py` — all NOT-TOUCHED A09 rows. Hard atomicity proof: `from_draft_input` reads `draft_input.draft_support_probs` **without** a getattr default → AttributeError at this head unless the `eagle_info` DraftInput fields land first. Also two lines violate black formatting — A09 must fix under `git diff --check` |
| entrypoints/engine.py | donor header | EXCLUDE cosmetic | — | as above |
| entrypoints/engine.py | `front_phase` import + 10 marks (`tokenizer_processor_done`, `template_done`, `spawn_weight_cache_daemon`, `spawn_scheduler`, `spawn_data_parallel_controller`, `spawn_detokenizer` ×2, `spawn_detokenizer_router`, `launcher_imports_done`, `server_args_done`) | EXCLUDE front timing | A11 | boot.tsv spawn/phase marks; A11 must add `front_phase()` (with `child_pid=` kwarg) once for all call sites — one module import, never per-card partials |
| entrypoints/engine.py | `SGLANG_IMPORT_GC_OFF=1 → gc.enable()` after `_launch_scheduler_processes` | **ACCEPT A06** | A06 | boot-GC unit (see detokenizer row); `import gc`/`import os` already at base engine.py L26/L29 — no import hunk needed |
| entrypoints/engine.py | `envs.SGLANG_MM_PREWARM_POOL` → `mm_processor.shutdown()` in startup rollback | EXCLUDE — no A06 consumer | none (DROP candidate) | key absent at base and from base environ; producers are REF `environ.py` + `multimodal/processors/llava.py` whose families row is **KEEP-BASE**; target model is text-only. If mm-prewarm is ever revived it comes with its own unit; A06's environ slice must NOT declare `SGLANG_MM_PREWARM_POOL` |
| distributed/bootstrap.py | header + `front_phase` import + `front_phase("init_torch_distributed_begin")` | EXCLUDE entirely | A11 | whole file delta is front timing + header only |
| disaggregation/decode.py | donor header | EXCLUDE cosmetic | — | as above |
| disaggregation/decode.py | `pb_recovery_fence` import + `wait_for_pending_commit(mamba_pool)` inside `_mamba_payload` before the index D2H | **ACCEPT A06** | A06 | as weight_updater row; host-side peer transfer is exactly the fence's documented case ("host before native memory teardown") |
| disaggregation/prefill.py | donor header | EXCLUDE cosmetic | — | as above |
| disaggregation/prefill.py | same fence in `_mamba_payload` (blocking index D2H path) | **ACCEPT A06** | A06 | ditto |

Hunk accounting: 27 diff hunks/header-lines reviewed = 8 ACCEPT (A06) + 12 EXCLUDE front
timing (A11, incl. the 4 import lines counted once per file) + 5 EXCLUDE cosmetic header +
2 DEFER A09 (VT refusal; overlap_utils cluster incl. its managers/utils field as a third
deferred symbol) + 1 dead-code HOLD-REWORK (tokenizer_manager) + 1 KEEP-BASE-excluded key.
No unowned hunk remains.

## Correct exclusions (binding, do not re-litigate inside R3)

1. **Front timing**: `sglang._front_timing` module and all 16 `front_phase` sites across
   scheduler/dp_controller/bootstrap/engine belong to **A11 boot logging** (module row is
   C01/A11 per HP R3). Phase-name set for boot.tsv normalization: the 11 distinct names
   listed above. A06 must not import the module, declare phase names, or land "just the
   call" — the import alone is dead code without the A11 COPY.
2. **Keys without A06 consumers**: `SGLANG_MM_PREWARM_POOL` (llava row KEEP-BASE),
   `SGLANG_RND_VT_GRAMMAR`/`SGLANG_OPT_SPEC_SPARSE_RS` (A09, atomic with their
   producers), OEA keys (LOSSY per Q3), `HBMTP_PB_TRIM5` (non-sglang namespace, raw
   `os.environ`, never enters environ.py). `SGLANG_IMPORT_GC_OFF`/`_MAX_S` are raw-env
   reads — do **not** add them to `environ.py`; base already reads them raw.
3. **Do not hoist** `refresh_deep_gemm_layout_memory_budget()` out of the draft-configured
   guard (HP R3 disproved that suspicion) and keep the existing
   target → DeepGEMM refresh → draft order inside the new gc-phase wrapper.

## Prerequisites

- ACCEPT hunks: **none missing** — `graph_capture_gc_phase` (base_cuda_graph_runner.py),
  `ple_defer.wait_all` (model_loader/ple_defer.py), `pb_recovery_fence`
  (`wait_for_pending_commit`, `_PB_TRIM5`), `SGLANG_GRAPH_GC_COLLECT` key: all verified
  present at base `41f37db40fa`. `SGLANG_IMPORT_GC_OFF` hunks are inert until the A10/C01
  launcher chain exports it (`serve-fast.sh`/`server.py` rows) — acceptable per first-consumer
  rule, same pattern R2 used for `SGLANG_CUTE_DSL_PERSIST`.
- A09 deferrals require, when A09 lands, the atomic cluster: `eagle_worker_v2.py`,
  `eagle_info.py`, `eagle_utils.py`, `eagle_worker_common.py`, `eagle_draft_cuda_graph_runner.py`,
  `hostw_policy.py`, `kernels/ops/speculative/sparse_rs.py`, `vt_policy.py`,
  `layers/logits_processor.py`, `runner/decode_cuda_graph_runner.py` — plus these manager
  consumer hunks (overlap_utils, managers/utils field, scheduler VT refusal). The
  `validate_dl_length_storage` getattr consumer already landed via A06 R3, so A09 only
  needs the producer.
- A11 prerequisite: COPY `python/sglang/_front_timing.py` from REF with `front_phase(name,
  *, child_pid=None)` signature preserved (three call sites pass `child_pid=`).

## Minimal commits (target `u2/next`, each `Family: QFN-U2-RUNTIME`, `Source:` trailer per A06 R2 style)

1. `U2-A06 R3: join deferred PLE tables before scheduler ready` — scheduler.py
   `ple_defer.wait_all("scheduler ready")` + import only.
2. `U2-A06 R3: coalesce startup graph capture and validate draft length storage` —
   scheduler.py gc-phase import + `init_all_cuda_graphs` wrapper (one feature: capture-time
   GC coalescing with its validation prelude; byte-identical to REF lines).
3. `U2-A06 R3: re-enable GC after import-off boot in launcher and detokenizer` —
   engine.py `gc.enable()` hunk + detokenizer_manager.py block + `import os` (one boot-GC
   handoff feature; if the reviewer demands one-file-per-commit, split engine/detokenizer —
   they are independently no-ops at default env).
4. `U2-A06 R3: fence pending Mamba commits at weight release and PD transfer` —
   weight_updater.py + disaggregation/decode.py + prefill.py fence hunks (one fence feature;
   alternative 2-commit split: release-side vs transfer-side).

Commit order 1→4 (no interdependencies; 2 must not reorder the DeepGEMM refresh, 4 must
keep the raw `HBMTP_PB_TRIM5` gate exactly as at REF). No environ.py hunk is needed for
any of them.

## CPU tests (all runnable without GPU, pinned image `13a05020f335`)

- Identity/import gates: `py_compile` + `ruff --select F811,F821,F401,F841` +
  `git diff --check` on the four commits; import every touched manager, engine, bootstrap,
  disagg module (same suite HP R3 mandated).
- PLE join: structural test (pattern of the A06 none-mode sizing fixture style under
  `test/registered/unit/`) asserting `wait_all("scheduler ready")` appears before
  `pipe_writer.send(scheduler.get_init_info())` inside the `try` of `run_scheduler_process`;
  monkeypatched `ple_defer.wait_all` recording call when a stubbed `Scheduler` class is
  injected (Scheduler ctor is too heavy to execute on CPU — structural + call-order
  assertion is the honest CPU proof).
- GC wrapper: monkeypatch `graph_capture_gc_phase` (contextmanager counter) and stubs for
  `tp_worker.init_cuda_graphs`, `draft_worker.init_cuda_graphs`, a draft-configured
  `model_execution_config`, and a fake `validate_dl_length_storage` recorder; assert
  validate → (enter) target → refresh → draft → (exit) order, single context entry, and
  that with no draft worker the sequence is target-only (mirrors the HP-disproved hoist
  guard). `SGLANG_GRAPH_GC_COLLECT` unset → wrapper no-op preserved (base behaviour test).
- Boot GC handoff: with `SGLANG_IMPORT_GC_OFF=1` and stubbed `mp.Process`/spawn helpers,
  assert engine calls `gc.enable()` once after `_launch_scheduler_processes` returns and
  that `run_detokenizer_process` re-enables before `setproctitle`/`load_plugins`
  (monkeypatch gc.enable, kill_itself_when_parent_died, setproctitle, load_plugins,
  configure_logger, publish); with the key unset, `gc.enable` is never called.
- Mamba fences: CPU unit with a stub pool carrying a pending event — assert
  `wait_for_pending_commit(pool, host=True)` executes on the weight_updater release path
  only when `_PB_TRIM5` is true (patch module attr) and tags include KV or graph; decode
  and prefill `_mamba_payload` closures with stub allocators assert the fence runs before
  `indices.cpu().numpy()`/`.ids()` materialisation, and stays inert (no event touched) at
  `_PB_TRIM5=0`.
- Regression pins (unchanged from HP R3): pinned `unittest` manager suites, A05 MODEL
  regressions, A04 QSA suites.

GPU-pending (G1 bundle, not this card): target/draft graph capture under
`graph_capture_gc_phase` with `SGLANG_GRAPH_GC_COLLECT=once`; PLE ready join at real boot;
`boot.tsv` phase extraction (A11 scope).

## Follow-ups for the orchestrator (not A06 work)

- A11 card: add the front_phase mark list (11 names) + `child_pid` kwarg to its extractor
  plan; the engine/dp_controller/scheduler/bootstrap marks become one A11 commit each or
  one combined "phase marks" commit — never scattered across future port cards.
- A09 card: attach the three deferred clusters (VT refusal; support-probs relay;
  topk field) to its spec row list so they land atomically with `eagle_worker_v2.py`.
- A12 audit: decide the `_abort_unfinished_single` dead hunk (DROP-diagnostic vs port with
  wiring after searching donor series for the intended call site).
- A10: keep `SGLANG_MM_PREWARM_POOL` out of the canonical env array; `HBMTP_PB_TRIM5` may
  be exported only by the HBMTP/trim5 profile, default unset.
