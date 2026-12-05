# Basalt/Qwen4 HP qualification and hardening

## Scope

Initial lab qualification of the new `hp/qwen4-35b` OpenCode route. This is not a production
service. Source identity: direct HP LAN endpoint `http://hp.local:8080`, Basalt 0.6.2 commit
`d3ddafb4cd`, model `Qwen4-35B-A3B`.

## Verified live facts

- `/health`: loaded, not loading, `max_context=262144`, no API key, model loaded.
- `/metrics`: one GPU; 16 GB-class RTX PRO 4000 Blackwell; KV `int8`; expert cache 5800; prompt
  caching disabled (`--prompt-cache 0`); `--max-running 1`; one batch slot.
- The endpoint is an OpenAI-compatible service in rootless Podman container `qwen4-basalt-hp`.
- Current launch is concurrent-capable at the HTTP layer, but this particular launch explicitly
  accepts one running request (`--max-running 1`); additional requests queue.
- Successful short/medium requests reached about 75–86 output tok/s with speculative acceptance.
  Prefill has high sensitivity to prompt size (about 10–47 seconds at 10k–27k prompt tokens).
- A 42,614-token OpenCode request produced repeated error/disconnect/queue behavior. The HP
  architecture review must be considered unqualified until request compatibility and lifecycle
  stability are proven.

## Hardening gates

1. API identity: `/health`, `/v1/models`, and `/metrics` must agree on model and readiness.
2. OpenAI chat: deterministic short request, stream and non-stream, UTF-8, cancellation, invalid
   model, and too-large request must return valid structured errors.
3. Tool protocol: OpenCode must complete a trivial tool-calling session with one filesystem read,
   without reconnect loops or duplicate queued requests.
4. Long context: test bounded 8k, 32k, 64k, and 128k prompts separately; record queue depth, TTFT,
   prompt speed, completion speed, finish reason, VRAM/RAM, and errors.
5. Concurrency: the current `--max-running 1` profile must be documented as a one-request engine.
   A later two-request profile requires an explicit launch/config change and evidence; never infer
   parallelism merely from the HTTP frontend.
6. Persistence: replace ad-hoc container lifecycle with a documented rootless systemd/Podman unit
   on the HP host; retain `:8080`, named cache/log mounts, restart policy, and boot recovery.
7. Network: direct LAN use is intentional for the trusted lab. Restrict the bind/firewall to the
   home subnet if the HP firewall owns that boundary; do not expose the unauthenticated API beyond
   the lab network.
8. Resource bounds: retain VRAM/RAM reserves, alert on swap, OOM, repeated prefill errors, queue
   depth, and model reload. Do not dispatch another long HP prompt while a 40k+ request is active.
9. Identity: OpenCode model context must stay conservative enough for orchestration prompts and
   outputs. A 262,144 server ceiling is not proof that a 262,144-token OpenCode request is reliable.

## Routing during qualification

- A06 implementation remains on `local/qwen3.8` and must not depend on HP availability.
- HP is used first for small read-only review/test tasks. One active HP request until the 42k-token
  error is explained and the tool-call smoke passes.
- Do not call HP a substitute for MAI orchestration or Qwen3.8 implementation yet.
- Promote it to 2 bounded parallel requests only after measured two-request evidence on the actual
  launch profile; currently `max-running=1` is the operative constraint.

## Current decision

Status: **HOLD-QUALIFY**. Connectivity and model identity PASS; OpenCode tool flow, large-prompt
stability, persistence, and network boundary are not yet qualified.
