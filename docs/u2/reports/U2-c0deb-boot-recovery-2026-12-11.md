# U2 c0deb cold-JIT boot recovery

## Identity

- Engine: `c0deb365275464171a988dd492faeecf9029133c`
- Profile: 1,000,000 target NVFP4 KV, LOWM=0, reserve=0, 0.92 fraction, CONC=4.
- Port/container: `30000` / `speedy-prod`.
- Initial cold run: `/srv/llm-cache/speedy/u2-logs/run-c0deb3652754-20261211T080053Z`
- Successful retry: `/srv/llm-cache/speedy/u2-logs/run-c0deb3652754-20261211T082445Z`

## Failure and recovery

The cold per-SHA FlashInfer build remained in `fused_moe_120_u2_vt` with `FLASHINFER_NINJA_JOBS=2`; the model loaded and allocated 1.0M KV, but the frontend never became ready. The engine was not OOM-killed and the scheduler continued compiling with CPU activity. The stopped container was removed, preserving its persistent per-SHA cache, and the same immutable head was relaunched with `SPEEDY_MAX_JOBS=8`.

The retry reused completed artifacts, finished the fused-MoE build, captured graphs, and reported `boot=ok` at 08:40 UTC. `/v1/models` returned `qwen3.8-flash-next`; a real completion succeeded.

## Smoke

`tools/u2_smoke.py` completed 20/20 requests, covering readiness, 6,400-token long prefill, slot reuse, verification, and repeated decode. Evidence: `smoke-20.jsonl` in the successful run directory.

## Decision

- Runtime recovery: PASS.
- No engine/config change was introduced; this was build concurrency only.
- Future cold-cache recovery at this head may use `SPEEDY_MAX_JOBS=8` to avoid an unnecessarily long unavailable window.
