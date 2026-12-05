# U2 Grafana visual review — PREREQUISITE FAILURE (no visual QA possible)

- Date: 2026-12-05 (subagent run, read-only inspection; no services started, no engine touched, nothing committed)
- Verdict: **FAIL-CLOSED — cannot open or verify any dashboard.** The Grafana/Prometheus/Loki
  stack is in a crash loop because a config worktree it mounts is missing from disk.
- Method: HTTP health probes, `systemctl --user` / `journalctl` read-only status, repo config
  inspection. No screenshots exist because no HTTP surface answered (ports 9090/3000/3100 refused).

## 1. Service status matrix (live probes, 2026-12-05 ~15:40 CET)

| Component | Endpoint | State | Evidence |
|---|---|---|---|
| Grafana | 127.0.0.1:3000 | **DOWN**, crash loop | `activating (auto-restart)`, restart counter **1953**, exit 125 |
| Prometheus | 127.0.0.1:9090 | **DOWN**, crash loop | same, restart counter **1953**, exit 125 |
| Loki | 127.0.0.1:3100 | **DOWN**, crash loop | same, exit 125 |
| Alloy (log shipper) | :12345 | **DOWN**, crash loop | exit 125 |
| Alertmanager | 127.0.0.1:9093 | **DOWN**, crash loop | exit 125 |
| cAdvisor | :8080 (container) | **DOWN**, crash loop (**different cause**) | restart counter **1455**; `Failed to start manager: open /sys/fs/cgroup/user.slice/...: permission denied` |
| node-exporter | — | up (container up 8 h) | `llm-node-exporter` running |
| GPU exporter | :9835 | up (container up 8 h) | `llm-gpu-exporter` running (but nothing scrapes it) |
| Dozzle (logs UI) | :8080 | up | HTTP 200 HTML |
| Homepage | up | container up 8 h | mounts `.wt/llm-infra-M2` (exists) |
| SGLang engine (`speedy-prod`) | :30000 | **up, healthy** | `/health_generate` 200; `/metrics` exposes **534 `sglang:*` series** |

## 2. Root cause (identified, not fixed — per task scope: report, do not start)

All Quadlet units that fail mount their config from the missing worktree
`/home/z000g9hu/srv/luni-repos/.wt/llm-infra-M`:

```
podman ... Error: statfs /home/z000g9hu/srv/luni-repos/.wt/llm-infra-M/config/monitoring: no such file or directory
```

- Only `.wt/llm-infra-M2` exists on disk (branch `wip/p16/M2`). The `wip/p16/M` **branch still
  exists** in `llm-infra-setup`; only the worktree directory is gone (deleted/unmounted).
- Affected units (all mount `.wt/llm-infra-M`): prometheus, grafana, loki, alloy, alertmanager,
  plus incident-agent, llm-proxy (Caddy), wiki.
- cAdvisor fails independently: cgroup `permission denied` under rootless podman (unrelated to
  the missing worktree; needs its own fix).
- Evidence that this is purely a transport/mount problem: `diff -rq` of
  `llm-infra-setup/config/monitoring` (main checkout) vs `.wt/llm-infra-M2/config/monitoring`
  shows **no differences**, and the main checkout (`/srv/luni-repos/llm-infra-setup`, HEAD
  `60b97c5`) contains the complete, intact monitoring config.

### Orchestrator fix options (NOT executed here)
1. `git -C ~/srv/luni-repos/llm-infra-setup worktree add .wt/llm-infra-M wip/p16/M`
   (branch exists), then `systemctl --user daemon-reload` and restart the failed units.
2. Or repoint the affected `.container` units to `.wt/llm-infra-M2`/main-checkout paths
   (contents identical per diff above).
3. cAdvisor needs a separate cgroup-permission fix (rootless delegation) — restart counter
   1455 means it has been failing since roughly boot.

## 3. Dashboard coverage vs. review checklist (from provisioning JSON, static review only)

Source: `llm-infra-setup/config/monitoring/grafana/provisioning/dashboards/` (13 dashboards,
provisioned read-only into the Grafana container). **Cannot be rendered/verified visually until
the stack is restored.** Panel counts and titles inspected statically:

| Checklist item | Dashboard | Static status |
|---|---|---|
| SGLang runtime | `06-sglang-betriebsdaten` ("SGLang-Betriebsdaten", 39 panels: scheduler, HTTP, spec decode, GPU mem, KV pool) | present, unverified |
| GPU | `02-gpu` (32 panels) | present, unverified |
| Container | `14-plattform` ("Plattform & Container", 29) + `10-stack-status` (16) | present, unverified |
| Throughput | in `06` (tok/s, Generierrate) + `01-llm-betrieb` (36) | present, unverified |
| Cache | in `06` (Cache-Trefferquote, Prefill-Cache nach Ebene, KV-Pool, Verworfene Token) | present, unverified |
| Token usage | in `06` (Token im KV-Speicher, Token-Kapazitaet/Belegung, Anteil neuer Token) | present, unverified |
| Queue | in `06` (Warteschlange, Anfragen im Scheduler, Queue-Time) | present, unverified |
| Latency | in `06` (TTFT, Token-Zwischenzeit, E2E) | present, unverified |
| Logs | `05-agent-observatorium` (30) + `11-incident-analyse` (22), Loki datasource | present, unverified |
| **Benchmark patch identity** | **no dashboard found** (no `identity`/`patch` match in any JSON) | **GAP — must be added** (cf. `tools/bench-run.sh --expect-sha` gate; no Grafana surface for bench identity) |

Prometheus scrape config (static review): engine target `host.containers.internal:30000`
(job `vllm`, 15 s interval) plus node/gpu/cadvisor/loki/grafana/alloy/alertmanager jobs —
correct in file, but Prometheus itself never starts, so **zero series are being collected**
despite the engine exposing 534 `sglang:*` series right now.

## 4. Visual QA / screenshots

- No screenshots produced: Grafana (`:3000`) and Prometheus (`:9090`) refused TCP connections;
  there was nothing to render or capture.
- Vision-model pass (local Qwen) not run: no images existed to inspect.
- Credentials: Grafana admin password is supplied via a podman secret
  (`grafana_admin_password`); no credential values were read or printed.

## 5. Impact on U2 measurement cycle

- The AGENTS.md rule "finish the complete smoke/benchmark/accuracy batch, then commit all
  measurement evidence" is degraded: Prometheus-based evidence (queue maxima, token counters,
  hit-rate deltas) is **unavailable** while Prometheus/Loki are down. Bench logs alone are being
  produced (engine healthy).
- Dozzle works, so container logs remain viewable as a stopgap.

## 6. Required follow-ups (owner/orchestrator decision)

1. Restore `.wt/llm-infra-M` (option 1 above) or repoint units; re-run this visual review once
   `:3000/api/health`, `:9090/-/ready`, `:3100/ready` answer 200.
2. Fix cAdvisor rootless cgroup permissions (independent bug, 1455 restarts).
3. Add a **benchmark patch identity** dashboard (engine SHA/branch/launch flags +
   `bench-run.sh --expect-sha` gate status) to provisioning — required by the U2 benchmark
   identity gate, currently no Grafana surface exists for it.
4. After restoration: verify engine job `vllm` target `host.containers.internal:30000` is `up`
   and dashboards 01/02/06/14 populate within one scrape interval.
