# U2 observability review — llm-infra-setup vs live SGLang on :30000

Independent read-only review (local qwen3.8), 2026-12-05, concurrent with infra restoration.
Reviewed: `/srv/luni-repos/llm-infra-setup` (HEAD `60b97c5`, dirty `M AGENTS.md`), live engine
container `speedy-prod` (host network, journald logs, mount `/srv/community-repos/speedy-wt/A05`
at `071fe46a3c54`), and `tools/bench-run.sh` in this notes repo. No infra or engine file was
modified. All findings below are evidence-backed; commands quoted were run read-only.

## Verdict

The dashboards, runtime-compat rules and benchmark gates are well designed **on paper**, but the
pipeline is currently **non-functional end to end**: no Prometheus, Grafana, Loki, Alloy or
Alertmanager is up, and even after restoration the SGLang metrics are structurally unscrapeable
(localhost-only bind + missing forwarder) and the engine's new dispatch-gate metrics
(`num_queue_reqs`, `mamba_available_tokens`, `mamba_usage` per the 2026-12-05 AGENTS rules) would
never reach any consumer. Fix P0-1..P0-3 before the next measurement batch.

## P0 findings

### P0-1 — Whole observability stack in crash-loop since ~8 h (stale worktree mount)

- `systemctl --user list-units` shows `prometheus, grafana, loki, alloy, alertmanager,
  llm-cadvisor, llm-proxy, wiki, incident-agent` all in `activating auto-restart`
  (prometheus restart counter ≥ 1942 × 15 s ≈ 8 h). Only Dozzle, exporters, open-webui,
  homepage, litellm survive.
- Journal cause, identical for all of them:
  `Error: statfs /home/z000g9hu/srv/luni-repos/.wt/llm-infra-M/config/monitoring: no such file or directory`.
  The instantiated quadlets in `~/.config/containers/systemd/*.container` had `@CONFIG_ROOT@`
  rendered to the **deleted worktree** `.wt/llm-infra-M` (only `.wt/llm-infra-M2` exists now;
  the live checkout is `/srv/luni-repos/llm-infra-setup`).
- Consequence for U2: during this window there are **zero** inference metric series and no
  Loki logs; any benchmark run in this window cannot be corroborated from Prometheus.
- Smallest fix (infra owner action): re-render the units from the live checkout —
  `cd /srv/luni-repos/llm-infra-setup && ./scripts/60-install-monitoring.sh` (the installer
  copies `quadlet/*.container` and substitutes `@CONFIG_ROOT@`), or sed the 9 stale
  `Volume=`/`Exec=` lines from `.wt/llm-infra-M/` to the live path, then
  `systemctl --user daemon-reload && systemctl --user restart prometheus grafana loki alloy alertmanager`.
- Add a cheap guard: the installer's `--check` mode already detects missing units; extend the
  U2 boot gate (`docs/u2/runbook-orchestrator.md`) to require `curl -sf localhost:9090/-/ready`
  plus `up` targets before starting a measurement batch — an 8 h blind spot must not be
  survivable again.

### P0-2 — SGLang metrics are structurally unscrapeable: engine binds 127.0.0.1, Prometheus scrapes host.containers.internal

- `tools/bench-run.sh` side evidence of runtime identity is fine, but the serving process is
  started by `/opt/sglang/serve-local.sh:65` with **`--host 127.0.0.1 --port "$PORT"`**;
  `ss -tln` confirms `127.0.0.1:30000` only.
- `config/monitoring/prometheus.yml` `job_name: vllm` scrapes
  `host.containers.internal:30000`; tested directly against both candidate gateway IPs
  (`10.89.1.1`, `10.89.0.1`) → connection refused. The comment at prometheus.yml:136–141 claims
  "Requires the runtime to bind 0.0.0.0 (SGLang launcher does)" — **false for this launcher**.
- The infra repo already contains the designed fix for exactly this topology:
  `scripts/73-setup-vllm-forwarder.sh` + `scripts/vllm-pub-forwarder.py` (binds the Podman
  gateway addresses, forwards to `127.0.0.1:30000`; the alert description even tells operators
  to run `./scripts/73-setup-vllm-forwarder.sh --check`) — but
  `llm-vllm-forwarder.service` is **not installed** on this host.
- Smallest fix: run `scripts/73-setup-vllm-forwarder.sh` once (installs a user unit), keep the
  engine on loopback; correct the misleading prometheus.yml comment. Do **not** "fix" this by
  binding the engine to 0.0.0.0 (see P0-4/safety below).

### P0-3 — Engine logs reach Loki only via Docker discovery; the journal route is dead and Alloy is down

- `config/monitoring/alloy.alloy` ships two routes. (a) `loki.source.docker` over the
  Podman socket tails every discovered container — I verified the Podman Docker-compatible
  logs endpoint does return SGLang log lines for the journald-driven `speedy-prod`
  (`GET /containers/<id>/logs?stdout=true` → HTTP 200 with real `Prefill batch …` lines), so
  the historical "journald containers cannot be tailed" comment is stale.
  (b) `loki.source.journal` keeps only
  `CONTAINER_NAME=qwen38-rc2|flash-next-v3` — neither exists anymore; the current engine is
  `speedy-prod` and U2 scratch containers get random names (`jovial_murdock`, …). That block
  is dead code: no journald route captures the engine.
- Today the only working log viewer is **Dozzle** (up), which reads the same Docker-API log
  stream and therefore *can* show speedy-prod logs — acceptable stopgap, but Dozzle has no
  retention/query/alerting and dies with the user session.
- Smallest fix: after restoring Alloy, verify `{container="speedy-prod",job="containerlogs"}`
  appears in Loki; delete or repoint the two journal blocks (or switch the engine container to a
  Quadlet so the unit name — and a stable `container` label — stops rotating with random names).

### P0-4 — Port 30000 exposure: safe today, one config change away from unsafe

- Engine listens on **127.0.0.1 only** → nothing is reachable from the LAN today; the UFW rule
  `30000/tcp ALLOW IN 192.168.0.0/24` is vacuous. `/generate` answered 200 **without any API
  key**, so the engine is unauthenticated by design.
- The naive "make Prometheus happy" fix (`--host 0.0.0.0`) would put an unauthenticated GPU
  inference endpoint on the whole home LAN (queue hijacking, benchmark poisoning from peer
  traffic, wasted GPU during measurement windows). That violates the measurement-quiet rule of
  the operating cycle.
- Recommendation: keep the loopback bind, publish metrics only through the gateway-address
  forwarder (P0-2), and either remove the 30000/tcp UFW rule or annotate it as
  "intentionally not bound — forwarder carries metrics only".

## P1 findings

### P1-1 — runtime-compat rules: three semantic defects

1. The header claims `vllm:inter_token_latency_seconds_*` is "not mappable"; live `/metrics`
   shows `# TYPE sglang:inter_token_latency_seconds histogram` — it **is** mappable. Dashboard
   `01-llm-betrieb.json` queries `vllm:inter_token_latency_seconds_bucket` (p50/p95/p99) →
   permanently "no data" panels, indistinguishable from a quiet engine.
   Smallest fix — add to `config/monitoring/runtime-compat.yml`:
   ```yaml
   - { record: "vllm:inter_token_latency_seconds_bucket", expr: "sglang:inter_token_latency_seconds_bucket" }
   - { record: "vllm:inter_token_latency_seconds_sum",    expr: "sglang:inter_token_latency_seconds_sum" }
   - { record: "vllm:inter_token_latency_seconds_count",  expr: "sglang:inter_token_latency_seconds_count" }
   ```
2. Dashboard 01 and alerts.yml use `vllm:spec_decode_num_accepted_tokens_total` /
   `vllm:spec_decode_num_drafts_total`; alerts.yml has an `sglang:spec_accept_length` fallback
   (line 187–189) but the **dashboard panel has none** → speculative-decoding panel is empty
   under SGLang — exactly the metric U2 cares most about. Smallest fix: record
   `vllm:spec_decode_num_accepted_tokens_total` from `sglang:realtime_tokens_total`-adjacent
   spec series is not exact; cheapest honest fix is one extra panel/query on dashboard 01
   (or the 05 observatorium panel) using `sglang:spec_accept_rate` / `sglang:spec_accept_length`
   directly, mirroring the alerts.yml fallback.
3. Dashboard 01 queries `vllm:external_prefix_cache_hits_total` which **no rule ever records**
   → permanent no-data panel; drop the panel or record it from `sglang:cached_tokens_total`
   (same source as `prompt_tokens_cached_total`) if an external-tier view is really wanted.
4. What is semantically *correct* and should be kept as-is: running/waiting/KV usage/token
   counters, prefix-cache hits↔queries (`cached_tokens_total`/`prompt_tokens_total` — token
   counts on both sides, matches vLLM semantics, and cross-checks against the native
   `sglang:cache_hit_rate` gauge), the TTFT/e2e histogram copies, and the `sglang:kv_pool_usage`
   used+evictable/max rule (matches the Radix-reserve explanation in the file header).
   Note `sglang:queue_time_seconds` and `sglang:generation_tokens_histogram_*` are already
   consumed natively by dashboard 06 — no vLLM-name copies needed.

### P1-2 — Benchmark ↔ engine identity is provable at bench time but invisible in Prometheus

- `tools/bench-run.sh` gates are solid: live `podman inspect` provenance (tag/id/**digest**),
  `--expect-sha` vs engine-mount HEAD, dirty check, StartedAt-vs-commit-time check, checkpoint
  `.source` file. For `speedy-prod` all fields are currently satisfiable
  (ImageDigest `sha256:d5f6…`, mount `/opt/sglang ← /srv/community-repos/speedy-wt/A05`).
- Gaps found:
  - The only runtime identity string, `/server_info` `version=0.0.0+speedy.f33ec83960e1`, is
    **baked at image build time** (image created 2026-12-02, commit `f33ec83`), while the live
    mount is `071fe46a3c54`. Nothing cross-checks the two; a container booted from a stale
    mount (or a `:latest` tag rebuilt under a running peer) passes every current gate.
    Smallest fix: in `bench-run.sh` fetch `/server_info` and store
    `server_info_version` in `benchmark-identity.json`; hard-fail if its `speedy.<sha>` prefix
    is neither an ancestor of nor equal to `expect_sha` — one HTTP call, no infra change.
  - No Prometheus series carries the SHA/image: a Grafana window cannot be attributed to an
    engine build. Smallest infra-side fix: give the `vllm` job a `file_sd` source
    (`/etc/prometheus/conf/engine-sd/vllm.json`) that the boot procedure rewrites per boot with
    `labels: {engine_sha, image_tag, image_digest, container}` — ~10 lines of config, dashboards
    can then expose a SHA annotation variable. A zero-infra alternative: keep Prometheus dumb and
    record `[start,end]` windows + identity in the bench manifest (already partially there).
  - cAdvisor keep-filter (`prometheus.yml` regex
    `.*/app\.slice/([^/]+)\.service/libpod-payload-[^/]+$`) only matches **Quadlet-managed**
    containers; `speedy-prod` is `podman run` → no cgroup path under `*.service/` → the engine
    container's own CPU/RAM/net series are dropped from the `cadvisor` job. Fix by running the
    engine as a Quadlet (also gives the stable log container name of P0-3) or by widening the
    regex to `app.slice/(libpod-[^/]+|[^/]+\.service/libpod-payload-[^/]+)$` — cadvisor is
    crash-looping now (P0-1), so verify live once restored before changing.

### P1-3 — Dispatch-gate metrics are on the critical path (2026-12-05 AGENTS rules)

The new operating rules gate new dispatch on live `num_queue_reqs > 2`,
`mamba_available_tokens <= 3 && mamba_usage >= 0.8`, and tiered cache-hit evidence. All three
series exist in the engine's `/metrics` (verified today), but they currently flow **nowhere**
(P0-1 + P0-2). Any dispatcher reading them today reads staleness = zero. Until the pipeline is
fixed, dispatchers must poll `curl :30000/metrics` directly on the host (loopback), which is
also the honest way to feed the "eviction/prefill/cache-hit evidence must be retained" rule:
scrape `sglang:evicted_tokens_total`, `sglang:prefill_effective_tokens_total`,
`sglang:cached_tokens_total`, `sglang:mamba_*` into the bundle manifest per boot window.
The `sglang:` metric set itself needs no infra change to serve this purpose. Note per the
2026-12-05 clarification: agent queue depth is **not** capacity proof — until the fork proves
hybrid radix + HiCache/NIXL tiering with device/host/storage hit selection, the recompute
evidence (`evicted_tokens_total`, `prefill_effective_tokens_total` growth against
`cached_tokens_total`, `queue_time_seconds` p95) is the primary series the orchestrator must
keep per boot window, and it currently exists only at `:30000/metrics` (host loopback).

## P2 / notes

- Grafana provisioning (datasource UIDs, dashboards 01/02/05/06 with both vocabularies) is in
  good shape for the moment the stack returns; retention 30 d on Prometheus and Loki matches the
  measurement cadence. Alert coverage (`up{job="vllm"}`, TTFT p95, tok/s floor, KV>95 %) is
  appropriate; the commented-out `litellm-liveliness` job leaves gateway liveness only via the
  `llm_unit_active` textfile collector — acceptable.
- Alloy's `max_age = "2h"` on journal sources: if the journal blocks are repointed instead of
  removed, a >2 h stack outage (like today's) silently truncates engine logs.
- `docs/GRAFANA-DRIFT-AUDIT-2026-10-08.md` and `AGENTS.md` are being touched by the concurrent
  restoration (`M AGENTS.md` in the infra repo); this review did not modify anything there.

## Ordered minimal fix list (for the infra restorer)

1. Re-render quadlets from `/srv/luni-repos/llm-infra-setup` (installer or path sed) → restart
   the 9 crash-looped units. (P0-1)
2. Install/enable `llm-vllm-forwarder.service` (script exists); leave engine on 127.0.0.1;
   fix the false 0.0.0.0 comment in prometheus.yml. (P0-2, P0-4)
3. Verify in Prometheus: `up{job="vllm"}==1` and `sglang:num_running_reqs` non-empty; verify in
   Loki: `{container="speedy-prod"}`; prune stale journal matches in alloy.alloy. (P0-3)
4. Add the three ITL recording rules + fix the two dead dashboard-01 panels (ITL works via the
   rules; spec-decode needs a native `sglang:spec_accept_*` query; drop or record
   `external_prefix_cache_hits`). (P1-1)
5. Add `/server_info` version capture to `bench-run.sh`; then consider file_sd labels for the
   `vllm` job and a Quadlet for the engine container. (P1-2)
