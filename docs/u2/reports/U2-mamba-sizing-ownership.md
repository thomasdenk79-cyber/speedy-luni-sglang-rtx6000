# U2 Mamba-slot sizing — trace and ownership ruling

- Executor/model: local/qwen3.8 (subagent, read-only). No GPU, no engine started, nothing committed.
- Date: 2026-12-05. Identities: BASE `2b71d22d6a0`, REF `0bacb363cf5`, U2 start (A00) `09ce273be2d`,
  A04 ACCEPT `0e21d33605c`, live `u2/wip` head `0e434486a6d` (A05 running), T1 control A05 `071fe46a3c5`.
- Question: where is Mamba-slot sizing decided in U2, who owns a future capacity/tuning correction,
  and what test proves extra local-agent parallelism is safe without artificial benchmark bottlenecks.

## Contents
- [1. Code trace on U2 head](#1-code-trace-on-u2-head)
- [2. The `none` mode gap and the checkpoint pool](#2-the-none-mode-gap-and-the-checkpoint-pool)
- [3. A00/A12 protected fixes in the sizing path](#3-a00a12-protected-fixes-in-the-sizing-path)
- [4. Ownership ruling](#4-ownership-ruling)
- [5. Launch-flag tuning vs root-cause capacity fix](#5-launch-flag-tuning-vs-root-cause-capacity-fix)
- [6. The parallel-agent safety proof (no artificial bottleneck)](#6-the-parallel-agent-safety-proof-no-artificial-bottleneck)
- [7. Constraints and open items](#7-constraints-and-open-items)

## 1. Code trace on U2 head

All in `python/sglang/srt/mem_cache/kv_cache_configurator.py` on `u2/wip` `0e434486a6d`
(worktree `/srv/community-repos/speedy-wt/U2`) unless noted.

**Entry.** `resolve_pre_token_capacity` path computes `rest_memory` (L3400–3463): available memory
minus `slack_gb` (display/post-capture reserve), minus MM reservation; `post_capture_kv_active`
forces `pre_capture_activation_reserve_mb` because "Mamba state is a fixed pre-capture allocation,
so it can't ride the ~0 post-capture slack" (L3428). The `capped_full_prefill_role` exemption at
L3415 only applies when `max_mamba_cache_size` is *explicitly set* — an unset size re-opens
auto-sizing, so the exemption is deliberately gated on the explicit flag.

**`_handle_max_mamba_cache` (L3822–4069) — three branches:**

| Branch | Condition | Slot count K | Note |
|---|---|---|---|
| explicit | `get_schedule().max_mamba_cache_size is not None` (L3945) | user value `// attn_dp_size` (`mamba_pool.per_dp_shard`) | launch flag; intermediate spec state charged on top |
| radix-off | `disable_radix_cache` or `mamba.decode_state_free_radix` with `max_running_requests` set (L3965) | `K = max_running_requests // attn_dp_size` (`mamba_pool.from_max_running_requests`) | 1 slot/req, no radix ping-pong |
| budget solve | else (L3983) | joint solve of main state + spec intermediate from `mamba_full_memory_ratio` budget | `K = (budget − per_req(1+D) − extra) // (per_req(1 + D/ratio) + extra)` |

**Per-slot/host-device accounting** (L3881–3940): the priced entry is the *unified factory* entry
`fused_entry_bytes("mamba")` (host + draft + pad), not the bare host entry; PP scales by the
largest stage's layer share (`pp_layer_scale`); ReplaySSM ring is charged per slot or per request
(`request_scoped` = replayssm ∧ (non-KDA ∨ host-only-checkpoint), L3912) via
`replayssm_ring_memory_charge`; extra per-request-row bytes (padding row + PD pre-alloc) are fixed
charges (L3925–3934). Spec state is reserved only if `has_spec_dec ∧ ¬replayssm ∧ ¬PD-prefill ∧
allocate_intermediate_ssm` (`reserves_spec_state`, L3935). The final validation (L4052) fails fast
with a *launch-flag* message ("reduce --max-running-requests, increase --mem-fraction-static,
reduce --speculative-num-draft-tokens") — advice, not a fix (see §5).

**`resolve_max_num_reqs` (L3533–3576).** `max_running_requests` is capped by
`mamba_cap = max_mamba_cache_size // ratio` and warns "To raise it: increase
--mamba-full-memory-ratio or --max-mamba-cache-size, or halve the state size with --mamba-ssm-dtype
bfloat16" — again flags, and the operator-visible place where *low Mamba headroom with ample KV*
becomes the admission bottleneck for this hybrid model.

**`_calculate_mamba_ratio` (L3465–3502).** Base `MAMBA_CACHE_SIZE_MAX_RUNNING_REQUESTS_RATIO = 3`
(L262), −1 under `SGLANG_OPT_MAMBA_SKIP_DECODE_LOCK`, +`get_mamba_tracking_slots(...)`
(`mem_cache/allocation_sizing.py:14`) for the extra-buffer ping-pong (overlap/lazy aware);
radix-off ⇒ 1; host-only checkpoint ⇒ `1 + tracking_slots` — live + ping-pong, **no donate slot**.

**Unified pool.** `unified_memory_pool.py` L1128–1316 bills `max_mamba_cache_size *
mamba_spec.entry_bytes()` into the single KV+state ledger and logs it — the byte-ledger hook the
`QFN-U2-MEMACCT` proof must read.

## 2. The `none` mode gap and the checkpoint pool

The `none`-mode intermediate sizing is **not on U2 at all**. In the T1/speedy line
(`/srv/community-repos/speedy-sglang`, `speedy/main`) it comes from donor commit
`d21289fb923 "flash-next-fast 2026-10-27: normal and hyperpro editions"` and consists of
`SGLANG_OPT_MAMBA_NONE_MODE_SIZING` (environ.py:1377, default off), the
`gdn_mtp_cache_mode == "none"` predicate, and
`_none_mode_intermediate_sizes` + `_mamba_intermediate_reservation`
(kv_cache_configurator.py:2111–2164): under spec-decode none-mode it charges the true padded conv
window (`num_draft + window_len − 1` columns with dedup, else `D·window_len`) plus the FlashInfer
recovery inputs, instead of the legacy `(capped_reqs+1) · D · stage_per_req` full-state snapshots.
That freed intermediate *is* extra slot capacity — a root-cause capacity correction, not tuning.

U2 facts: `grep` for `SGLANG_OPT_MAMBA_NONE_MODE_SIZING|gdn_mtp_cache_mode` over
`speedy-wt/U2/python` → **no matches**. A04 briefly carried the 205-line
`test/registered/unit/mem_cache/test_mamba_none_mode_sizing.py` (10 tests: flag-off legacy parity,
none-mode conv+recovery charge, radix-off, adaptive width, layers scaling) and deleted it in
`0e21d33605c "U2-A04: defer none-mode sizing test to A06"` — "not carrying the test before its
producer". `docs/u2/delta-u2.tsv:369` keeps the row NOT-TOUCHED, and `families-u2.tsv` reassigned
it to A06. So on U2 today: no producer, no flag, no test — the whole correction waits for A06.

**Checkpoint pool.** `mem_cache/mamba_checkpoint_pool.py` (7-hunk REF port, A04 `11160ea1f55`)
defines `MambaCheckpointPool` + `MambaSlotAllocator` and a free-memory probe; it stays dormant
until its consumers land. `host_only_mamba_checkpoint()` (L348) keeps radix mamba checkpoints in
the hicache **host** pool (`SGLANG_OPT_MAMBA_HOST_ONLY_CHECKPOINT`, requires
`--enable-hierarchical-cache`, excludes int8 checkpoints) and feeds the ratio (no donate slot).
The host-side slot accounting itself, `mem_cache/pool_host/mamba.py`, is a DEFER row owned by
`later-hicache-nixl-port` (LATER) — the tier-2 host capacity is deliberately not an A-card.

## 3. A00/A12 protected fixes in the sizing path

`tasks.md` §0 "Protected U2 fixes" (never overwrite with REF):
- `arg_groups/kv_cache_hook.py` — QSA exemption for `--kv-cache-dtype nvfp4` (likely cause of U1's
  no-log boot failure);
- `model_executor/pool_configurator.py` — QSA-specific NVFP4 pool sizing (REF over-counts → OOM).

The second one sits directly in the pool-sizing path: generic-recipe over-counting was exactly the
`QFN-R01-MEMACCT` hypothesis on T1 ("pool_configurator sizes FP4 cells with the generic recipe
while allocation uses the QSA recipe"). A04's report records both files untouched; A12 (`tasks.md`
§2, needs A04+A06) re-verifies `git diff 09ce273be2d -- <file>` shows only intended REF hunks and
runs the QSA-nvfp4 parse + QSA-method pool-sizing tests. Any A06 Mamba sizing hunk in shared files
must therefore be ported **into** the U2 versions, never re-based on REF copies.

## 4. Ownership ruling

| Correction | Owner | Basis |
|---|---|---|
| Runtime `none`-mode/GDN Mamba sizing mechanism (arg `gdn_mtp_cache_mode`, env `SGLANG_OPT_MAMBA_NONE_MODE_SIZING`, the two configurator hunks) + reviving `test_mamba_none_mode_sizing.py` | **A06 (RUNTIME, mai-code-2)** | A04 ownership gate ("A06 owns runtime none-mode/GDN/Mamba sizing and DSPARK/DFLASH guards"), deletion commit `0e21d33605c`, `families-u2.tsv` reassignment, `delta-u2.tsv:369`, `tasks.md` A06 RUNTIME row |
| Byte ledger across load/pools/capture/autotune/8K-prefill/C12, KV+Mamba capacity reconciliation | family **`QFN-U2-MEMACCT`** (`patches/families.yaml`, HOLD-REWORK), executed as a post-G3 **D card** ("`QFN-R01-MEMACCT` capacity", Opus writes card + exactness test, mai-code-2 implements, Opus judges) | families.yaml next_proof ("Record bytes after load, pools, capture, autotune and 8K/C12 prefill; no OOM and the required KV floor **without launch-flag tuning**"); `tasks.md` §3 D cards; AGENTS gate "the root cause goes into a family entry (example: QFN-R01-MEMACCT)" |
| Protected QSA nvfp4 hook + QSA pool-sizing verification | **A12** after A04+A06 | `tasks.md` A12 card |
| PLE-side pool behaviour, GDN kernels | A05 (running) | A04 ownership gate; A05 is MODEL, explicitly *not* the sizing owner |
| Host mamba pool / checkpoint offload (tier 2) | `later-hicache-nixl-port` (LATER), family `QFN-U2-HICACHE` | `delta-u2.tsv:265`, families.yaml |

**Ruling: A06 owns any future Mamba capacity/sizing correction in the runtime/configurator path.**
A06 must land the none-mode producer *and* its deferred test in one vertical commit set
(no test-before-producer inversion, per `0e21d33605c`), keep the two protected files intact for
A12, and file any residual headroom finding (explicit-size vs solve divergence, ring undercharge,
ratio accounting) as a `QFN-U2-MEMACCT` family entry rather than a flag change. Post-G3 ledger
work stays in the D-card queue under the same family.

## 5. Launch-flag tuning vs root-cause capacity fix

| Launch-flag tuning (not a fix; AGENTS engine-quality gate) | Root-cause capacity fix |
|---|---|
| `--max-mamba-cache-size` (pins K, bypasses the solve; also silently unlocks the `capped_full_prefill_role` slack exemption), `--mamba-full-memory-ratio`, `--max-running-requests`, `--mem-fraction-static`, `--mamba-ssm-dtype bfloat16`, `--speculative-num-draft-tokens` | Charge the real intermediate shape instead of `D` full snapshots (`_none_mode_intermediate_sizes`: dedup-aware conv window + FlashInfer recovery bytes) — the A06 hunk |
| These only redistribute a fixed byte budget between KV and Mamba and are exactly what the two RuntimeErrors suggest (L4058–4061, L3559–3561) | ReplaySSM exemption from the `(1 + D/ratio)` intermediate factor so freed scratch becomes persistent slots (`max_running` rises) — already upstream in the solve |
| Setting `--max-mamba-cache-size` to dodge the `mamba_cap` warning leaves the accounting bug in place | Correct ring/extra/row charges in the solve (`replayssm_ring_memory_charge`, `extra_mamba_cache_bytes_per_(req|request_row)`), host-only-checkpoint ratio (no donate slot), QSA-vs-generic recipe split (protected `pool_configurator.py`), explicit prefill workspace reserve |

Discriminant to apply in review: **if the change only moves bytes between pools via an operator
flag, it is tuning; if it changes what the configurator *believes it must reserve* for a given
workload, it is capacity and needs the `QFN-U2-MEMACCT` byte ledger (0.91-fraction ledger, KV
floor 1.2 M, no OOM) as `next_proof`.** A slow/neutral/OOM result from the ledger is HOLD-REWORK,
never a drop.

## 6. The parallel-agent safety proof (no artificial bottleneck)

Ground rules binding this test:
- luni-base benchmarks: *never measure artificial bottlenecks* (slots, max-running, graphs, KV
  pressure) — so the proof may **not** fix `--max-mamba-cache-size`, shrink `max_running_requests`
  or squeeze `mem-fraction` to manufacture a "safe" concurrency number; those would invalidate it.
- AGENTS operating cycle (2026-12-05): dispatch gate follows live engine state, not a static agent
  count: no new dispatch while `sglang:num_queue_reqs > 2` sustained, or
  `sglang:mamba_available_tokens <= 3` with `sglang:mamba_usage >= 0.8`; stop/throttle only for
  documented hang, repeated 503/retraction/OOM, a real bench/boot quiet window, or correctness
  pressure; keep the queue running otherwise (queue depth is capacity evidence).
- All three gauges exist on U2 (`srt/observability/metrics_collector.py:390,448,524`; fed by
  `scheduler_components/pool_stats_observer.py` where `mamba_usage = mamba_num_used / mamba.capacity`
  measures the *active* pool) — the gate is measurable without any patch.

**Test (soak A/B on the live :30000 engine, per runbook "idle candidate = free soak test"):**
1. Same non-duplicate task set (every active request a distinct task, duplicates forbidden by the
   cycle rule) run at concurrency 1 (serial baseline) and at agent-driven N, natural admission only.
2. Sampler = U2 observability monitor P1 (`reports/U2-observability-monitor-plan.md`: JSONL of
   `/metrics`+`/health`+GPU+container state, traffic class `agent_soak` vs `bench`, boot-window
   identity) so soak evidence can never mix with benchmark evidence.
3. Adaptive dispatch loop implementing the live gate above; record every throttle event.
4. Pass proof: at N, median per-request TTFT and aggregate decode throughput stay within the
   non-inferiority band vs serial, **zero** OOM/restart, retraction/503 rate at baseline, and the
   gate demonstrably prevents the pathological state (queue never sustained >2, mamba headroom
   respected). Fail proof = avoidable-prefill blow-up at N, which is legitimate evidence, not a
   reason to add a flag cap.
5. Retain the eviction / prefill-compute / cache-hit evidence per level for the next test release
   (AGENTS: separate KV-vs-Mamba headroom; low Mamba headroom + ample KV ⇒ the Mamba pool, not KV,
   is the parallelism bottleneck).

**Qualification boundary (binding, AGENTS 2026-12-05):** on the *current control engine* (A05, no
working hybrid radix + HiCache/NIXL tier, no cache-aware admission) an agent queue is **not**
capacity proof — excess concurrency there causes avoidable prefills and can recompute more than it
generates. The parallelism claim is qualified only after the **newest fork** preserves KV+Mamba
prefixes as evictable radix state, proves tier selection **device-hit → host-hit → storage-hit →
uncached** (uncached arrivals must not displace cached work; no age-based fairness override), and
shows lower recompute/TTFT without throughput loss, with cache-tier service ratios measured
together. That makes the *definitive* version of this test land with the HiCache/NIXL stage
(`QFN-U2-HICACHE`, LATE); what can be proven *now* on the measured idle engine is the cheaper
half: the metric-gated adaptive dispatch keeps the engine OOM-free and non-inferior while the queue
runs, and the headroom telemetry identifies the Mamba pool as the limiter.

## 7. Constraints and open items

- Read-only subagent on local/qwen3.8; no GPU touched, no engine traffic, no commit; `docs/u2/`
  and the engine worktree were not modified (this file is the only write, landing per orchestrator).
- Open items for A06: port `gdn_mtp_cache_mode` + `SGLANG_OPT_MAMBA_NONE_MODE_SIZING` +
  `_none_mode_intermediate_sizes`/`_mamba_intermediate_reservation` into the U2 configurator
  structure (U2's `reserves_spec_state`/replayssm solve differs from T1's; do not copy REF hunks
  verbatim), restore `test_mamba_none_mode_sizing.py` in the same card, log the
  `Mamba none-mode intermediate reservation: old=… new=…` line as boot evidence.
- Open items for the D card (`QFN-U2-MEMACCT`): byte ledger at the exact profile, KV floor 1.2 M,
  explicit prefill workspace reserve, no launch-flag tuning in the proof; reconcile the
  explicit-size branch's slack exemption (L3415) with the ledger so a pinned
  `--max-mamba-cache-size` cannot silently reclassify the prefill role.
- Review note: `pool_stats_observer` charges `mamba_usage` on the active bf16 pool only; if
  NVFP4/int8 checkpoint routes activate, verify the gauge still reports the binding constraint
  before using it as a dispatch gate on a newer fork.
