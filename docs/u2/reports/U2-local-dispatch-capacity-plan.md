# U2 adaptive local-agent dispatch policy from live SGLang metrics

- Author: local/qwen3.8 (subagent, design only)
- Date: 2026-12-05
- Scope: policy + script design. **No engine edits, no GPU, no commit.** File lands untracked;
  the orchestrator commits it via `tools/u2-notes-commit.sh` when accepted.
- Inputs used: AGENTS.md operating-cycle rule (owner diff 2026-12-05: adaptive dispatch, queue is
  evidence not a stop signal, KV vs Mamba capacity treated separately), `docs/u2/runbook-orchestrator.md`
  §0/§2/§5.5/§6, `docs/u2/reports/U2-local-throughput-audit.md`, `docs/u2/reports/U2-observability-monitor-plan.md`,
  live sample `docs/u2/reports/U2-live-monitor-current.tsv`, real metric names from
  `python/sglang/srt/observability/metrics_collector.py` and
  `python/sglang/srt/managers/scheduler_components/pool_stats_observer.py`.

## Contents
- [1. Principle](#1-principle)
- [2. Input metrics (verified names)](#2-input-metrics-verified-names)
- [3. Green/yellow/red thresholds](#3-greenyellowred-thresholds)
- [4. Queue semantics: when 5 queued is fine, when it is shortage](#4-queue-semantics-when-5-queued-is-fine-when-it-is-shortage)
- [5. Scale-up / scale-down behavior](#5-scaleup--scaledown-behavior)
- [6. Why agents are not stopped merely because queued](#6-why-agents-are-not-stopped-merely-because-queued)
- [7. Runbook integration](#7-runbook-integration)
- [8. Check script and metric queries](#8-check-script-and-metric-queries)
- [9. Max-parallel formula](#9-max-parallel-formula)
- [10. Evidence retention for the next test release](#10-evidence-retention-for-the-next-test-release)
- [11. Non-goals and risks](#11-non-goals-and-risks)

## 1. Principle
Replace the fixed "keep several agents busy" guess with a closed-loop advisor: sample the live
engine, classify the boot window **green / yellow / red**, and derive a target agent count from
headroom — never a hard stop from queue depth alone. The scheduler's waiting queue is a buffer by
design; a non-empty queue while pools are healthy means the GPU is fully fed, which is exactly the
state AGENTS.md asks us to keep ("maximize the measured engine"). Stopping is reserved for the four
documented triggers in §7.

Hysteresis is mandatory: every transition needs a dwell of consecutive samples (advisor cadence
10 s ⇒ yellow→green 3 samples ≈ 30 s, any→red immediate, red→green 6 samples ≈ 60 s). One noisy
sample must never flap the dispatch rate.

## 2. Input metrics (verified names)
All from `GET http://127.0.0.1:30000/metrics` (`sglang:` prefix confirmed in `metrics_collector.py`);
fallback log lines are `#queue-req:` / `mamba usage:` from the scheduler log.

| Input | Metric | Meaning for dispatch |
|---|---|---|
| queue depth | `sglang:num_queue_reqs` (gauge) | waiting-queue backlog |
| running width | `sglang:num_running_reqs` (gauge) | admitted batch size |
| queue wait | `sglang:queue_time_seconds` (histogram sum/count) | real waiting cost, distinguishes transient vs stuck |
| KV/token pressure | `sglang:token_usage`, `sglang:full_token_usage` (0–1) | full-attention pool occupancy |
| KV free/evictable | `sglang:kv_available_tokens`, `sglang:kv_evictable_tokens`, `sglang:kv_used_tokens` | radix-cache vs capacity split |
| Mamba pressure | `sglang:mamba_usage` (0–1) | active SSM-state pool occupancy (hybrid GDN model!) |
| Mamba free/evictable | `sglang:mamba_available_tokens`, `sglang:mamba_evictable_tokens`, `sglang:mamba_used_tokens` | separate capacity axis from KV |
| cache hit | `sglang:cache_hit_rate` | eviction/thrash signal when it falls while pressure rises |
| generation throughput | `sglang:gen_throughput` (gauge tok/s) + `sglang:generation_tokens_total` (counter, for EMA/rate) | progress signal |
| prefill time | `sglang:time_to_first_token_seconds` (histogram) + `sglang:forward_execution_seconds_total` (counter; verify forward-mode labels at implementation) | prefill starvation / inflation |
| retract/OOM precursors | `sglang:num_retracted_reqs`, `sglang:num_retracted_requests_total`, `sglang:num_paused_reqs` | hard capacity/correctness pressure |
| liveness | `/health` HTTP code, container state (`podman inspect speedy-prod`) | hang detection |

Note (from `pool_stats_observer.py`): `token_usage` = max over KV pools and **excludes** the Mamba
pool; `get_max_pool_usage()` includes `mamba_usage` for hybrid-SSM. The advisor must therefore read
`mamba_usage` separately — never trust `token_usage` alone for this model. The current live TSV shows
empty mamba columns while KV sits at ~91 %: that gap is exactly the signal this policy consumes.

## 3. Green/yellow/red thresholds
EMA = exponential moving average over ~6 samples (α=0.3); `*_ema` below means smoothed. Baselines
(baselines are learned per boot window, never constants): `gen_floor_ref` = p10 of `gen_throughput`
observed during the first 5 min of agent_soak in this boot. Live TSV shows tok/s swinging 47→478 at
7–8 running, so an absolute tok/s threshold would be wrong — relative-to-recent only.

| Signal | GREEN | YELLOW | RED |
|---|---|---|---|
| queue | `queue_ema ≤ max(2, running_ema)` | ≤ `2×running_ema + 4` | > that bound for ≥ 6 samples, **or** Δ`queue_time` mean > 5 s, **or** queue > 0 while `running == 0` for ≥ 6 samples |
| KV pressure `token_usage` | < 0.70 | 0.70–0.88 | > 0.88 |
| Mamba pressure `mamba_usage` | < 0.80 | 0.80–0.93 | > 0.93 **and** `mamba_available_tokens == 0` |
| KV/Mamba split | both heads ≥ 0.15 | one head < 0.10 while the other ≥ 0.30 | one head pinned ≥ 0.93 with the other ≥ 0.50 → **non-KV bottleneck** (see §10) |
| `cache_hit_rate` | ≥ 0.7× of window baseline p10 | < 0.7× baseline p10 while `*_evictable` shrinking | < 0.4× baseline p10 for ≥ 3 samples (thrash/eviction storm) |
| `gen_throughput` | ≥ `gen_floor_ref` | 0.5–1.0 × `gen_floor_ref` | < 0.5 × `gen_floor_ref` for ≥ 3 samples **while** `running > 0` and queue > 0 (stall) |
| prefill wait (TTFT p95 from histogram) | < 2 s | 2–10 s | > 10 s sustained (prefill starvation) |
| retracts / 5xx | 0 retracts, health 200 | any retract in the last 60 s | retracts repeating across ≥ 2 windows, or `/health` non-200/timeout |
| liveness/hang | forward progress visible (token counters increase) | progress stalls 1 window | token + running counters frozen ≥ 3 samples with work submitted ⇒ **genuinely hung** |

**Window color = worst single signal** (fail-closed on the most severe), with two carve-outs:
(a) queue alone can at most set YELLOW — by AGENTS.md it can never be the sole RED cause;
(b) `observability_down` in the current TSV (no Prometheus/Grafana/Loki) is a monitoring gap, not a
dispatch signal — the advisor falls back to direct `/metrics` curl and keeps working.

## 4. Queue semantics: when 5 queued is fine, when it is shortage
**5 queued is acceptable** (normal, even desirable) when: parallel local agents were just dispatched
(burst admission — 5–8 simultaneous subagents legitimately present ~5 requests), pools green, no
retracts/5xx, `gen_throughput ≥ gen_floor_ref`, TTFT p95 < 2 s, and the queue is *draining*
(`queue_ema` non-increasing over 3 samples). A short backlog is free prefix-cache warmth: queued
requests will re-hit radix next turn, so draining them is productive, not degraded.

**5 queued indicates capacity shortage** when it is *sustained* (≥ 2–3 min / ≥ 12–18 samples at
cadence 10 s) **and** any corroborator is present: `queue_time` mean rising, `token_usage` or
`mamba_usage` yellow/red, retracts > 0, `cache_hit_rate` collapsing (thrash), or throughput below
floor. Then the queue is a symptom, not the cause. The response is diagnosis, not agent slaughter:
which pool is pinned (§3 split row) decides whether this is KV capacity, Mamba-slot/radix
parallelism, or a kernel/prefill regression. Per AGENTS.md the root cause goes into a family entry
(example pattern `QFN-R01-MEMACCT`); launch-flag tuning (`mem-fraction`, disabling a kernel) is not
a fix and does not justify stopping agents either.

## 5. Scale-up / scale-down behavior
- GREEN: dispatch up to `N_target` (§9) — preflights, independent reviewers, CPU tests, one writer;
  new agents may start immediately. Prefer adding read-only agents first (they cannot conflict).
- YELLOW: hold — no *new* dispatches; in-flight agents finish their current card/section normally.
  Advisor re-checks each interval; a return to GREEN releases the hold.
- RED (pressure/hang, not queue-only): throttle to the floor `N_min = 2` (writer only if one is
  mid-commit, else monitor-only). Never 0 unless a runbook stop window (§7) applies or the owner
  says so. Log the throttle event with the triggering metric to the advisor report.
- Symmetry rule (anti-flap): scale-down is immediate (protect the engine), scale-up is rate-limited
  (max +1 agent per 2 intervals, never from 2→cap in one step) and requires GREEN dwell.
- Any RED must write one line to the boot-window evidence (see §10) so the next test-release
  manifest contains it; RED that lasts < 1 window with GREEN before/after is recorded and forgotten
  for dispatch purposes.

## 6. Why agents are not stopped merely because queued
1. **The queue is lossless buffer, not failure.** SGLang admits requests when pools allow; backlog
   means the GPU is saturated and the next batch is staged — the exact "maximize the engine" state
   AGENTS.md mandates. Killing agents destroys the backlog's information: sustained queue depth is
   the cheapest live evidence of the capacity ceiling and of *which* pool caps first.
2. **Stopping oscillates.** Local agents are bursty (think-tool-call-turn cycles). Queue depth tracks
   the burst envelope, so a queue-triggered stop/start loop idles the GPU right after each stop,
   losing throughput *and* producing worse p95 queue times than letting the queue drain.
3. **Lost work is not free.** A killed session drops card context; the card regresses to `running`
   or `todo`, violating the delivery-first cycle and wasting the completed preflight/implementation.
4. **Soak value.** Agent traffic between measurements is the free soak that exposes OOM/retract/
   stability bugs before the G cards; a queue-phobic policy removes the soak and moves the failure
   into the expensive measured window.
5. **Runbook alignment.** §5.5 already stops traffic only for measurement windows; the owner rule
   (2026-12-05) says keep accepted work through ordinary queueing and stop only for documented
   hang, repeated 503/retract/OOM, a real benchmark/boot quiet window, or correctness-threatening
   pressure. Queue depth by itself is on none of those lists.

## 7. Runbook integration
Advisor states map onto the runbook lifecycle, not over it:

| Runbook situation | Advisor behavior |
|---|---|
| P0 measurement window (§5.5, GPU lock held, `bench` class marker) | Advisor forced to `OFF/quiet`: no HTTP scrapes (per monitor-plan §7), no dispatch; agents stay stopped because the runbook says so, not because of metrics |
| P0 not yet complete | dispatch blocked regardless of GREEN (measurement-first is binding) |
| P1 build phase, engine idle-measured | advisor active, this policy governs `N_target` |
| Next release candidate complete (cards for next bundle ACCEPTed, evidence committed) | stop agent traffic for boot — planned, not metric-driven |
| Genuine stall/hang (§3 liveness row) or repeated 503/retract/OOM | stop/throttle per §5 RED + dispatch a fix to mai-code-2 per runbook §5.2; this is the *documented* stop the runbook allows |
| Normal queueing (even queue=12 as in the live TSV) | keep agents; record `PRESSURE:queue=N` observation only |

The existing TSV flag `PRESSURE:queue=8` must therefore not be a stop trigger; it is exactly the
case this plan reclassifies as green-draining or yellow-hold depending on the corroborating signals.

## 8. Check script and metric queries
**Proposed script:** `tools/u2-dispatch-advisor.py` — stdlib-only, read-only, complements (does not
duplicate) the planned `tools/u2-monitor.py`: if the monitor's `samples.jsonl` for the current run
is fresh (< 2× interval), the advisor reads it; otherwise it scrapes `:30000` directly. Subcommands:
`status` (one-shot color + `N_target`), `watch --cadence 10` (append TSV), `explain` (last 30
samples + triggering signals). Exit code `0=green, 1=yellow, 2=red` so the orchestrator can gate
dispatch on it. Writes only to `/srv/llm-cache/speedy/u2-dispatch/` and (append-only)
`docs/u2/reports/U2-dispatch-advisor.tsv`; never touches engine, GPU, or git.

Direct scrape (fallback path, no Prometheus — matches today's reality where :9090 is down):
```bash
curl -sf --max-time 3 http://127.0.0.1:30000/metrics | grep -E '^sglang:(num_queue_reqs|num_running_reqs|gen_throughput|token_usage|full_token_usage|mamba_usage|mamba_available_tokens|mamba_evictable_tokens|mamba_used_tokens|kv_available_tokens|kv_evictable_tokens|cache_hit_rate|num_retracted_reqs|num_paused_reqs)\b'
curl -sf --max-time 3 http://127.0.0.1:30000/metrics | grep -E '^sglang:(queue_time_seconds_(sum|count)|time_to_first_token_seconds_(sum|count))\b'
curl -sf -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:30000/health
podman inspect -f '{{.State.Status}} {{.State.RestartCount}} {{.State.StartedAt}}' speedy-prod
```

PromQL (when Prometheus returns; names verified against the collector):
```promql
avg_over_time(sglang:num_queue_reqs[1m])
avg_over_time(sglang:token_usage[1m])  OR  avg_over_time(sglang:mamba_usage[1m])   -- take max manually
rate(sglang:queue_time_seconds_sum[1m]) / rate(sglang:queue_time_seconds_count[1m])
rate(sglang:generation_tokens_total[1m])
histogram_quantile(0.95, sum by (le) (rate(sglang:time_to_first_token_seconds_bucket[2m])))
increase(sglang:num_retracted_requests_total[2m])
avg_over_time(sglang:cache_hit_rate[2m])
rate(sglang:forward_execution_seconds_total[1m])      -- prefill/decode split: confirm labels at implementation
```
Log-based fallback (metrics off but container alive): tail `/srv/llm-cache/speedy/u2-logs/` for
`#queue-req:`, `mamba usage:`, `token usage:` scheduler lines.

## 9. Max-parallel formula
Deterministic, clamped, EMA-smoothed; all coefficients tunable constants at the top of the script.

```
N_cap     = min(8, floor(free_host_cores / 2))          # host sanity (32 cores ⇒ 8); roles: ≤1 writer/worktree, ≤7 read-only
P         = max(token_usage_ema, mamba_usage_ema)       # hybrid-aware pressure (KV alone is not enough)
H         = 1 − clamp((P − 0.70) / 0.25, 0, 1)           # headroom: 1 below 0.70 pressure, 0 at ≥0.95
T         = clamp(gen_throughput_ema / gen_floor_ref, 0, 1.25)
Q         = clamp(queue_ema / max(1, running_ema) , 0, 4) / 4   # backlog ratio penalty, queue may only dent, never zero out

N_raw     = floor( N_cap · min( H , 0.5 + 0.5·T ) · (1 − 0.25·Q) )
N_target  = clamp(N_raw, N_min, N_cap)                  # N_min = 2 while engine is up and not in a stop window
```
Properties: fully idle engine with empty pools ⇒ `N_target = N_cap` (maximize); pinned Mamba with
ample KV ⇒ `H→0` but the Q term keeps ≥ 2 read-only reviewers running so the bottleneck keeps
generating evidence; a pure queue burst at healthy pools moves Q a little, never below `N_min`;
hang (T→0 with work pending) is handled by the RED state machine, not the formula, because the
formula's floor is 2 — RED overrides it to writer-only/monitor.

## 10. Evidence retention for the next test release
Every color transition, throttle event, and the per-sample TSV row (`ts, color, queue, running,
token_usage, mamba_usage, mamba_avail, mamba_evictable, kv_evictable, cache_hit_rate, gen_tps,
ttft_p95_est, retracted_1m, health, N_target, trigger_signals`) is kept under
`/srv/llm-cache/speedy/u2-dispatch/<run-id>/` and the summarized TSV/`advisor.json` committed via
`tools/u2-notes-commit.sh` into `docs/u2/reports/` with the bundle evidence. Per the owner rule,
**low Mamba headroom with ample KV must be retained with eviction/prefill/cache-hit evidence**:
the bundle manifest fragment (monitor-plan §6a) embeds the pinned-pool window's `mamba_usage`,
`mamba_available_tokens==0`, `cache_hit_rate` trajectory and TTFT inflation, so the next release
candidate review can decide whether the cap is the radix-cache/parallelism path rather than KV size
— and `HOLD-REWORK` it into a family entry instead of dropping the concept.

## 11. Non-goals and risks
- No engine-side change, no new engine flags, no GPU work, no alerting; advisor is read-only and
  killable; its own scrapes are ≤ 1 HTTP + 1 podman inspect per interval (same cost class the
  monitor plan already deemed noise-level) and it must pause during `bench` windows like the monitor.
- `gen_floor_ref` learning: if a boot never enters soak (instant bench), fall back to the previous
  run's ref from the index ledger; document the fallback in the TSV row.
- Metric availability drift: if mamba gauges are absent (non-hybrid arm or older build), drop the
  Mamba axis explicitly with a `mamba_metrics_absent` flag — never silently treat missing as 0 headroom.
- Single-GPU, single-container reality keeps `N_cap` modest; the formula matters more for the
  red/yellow discrimination than for the exact cap.
