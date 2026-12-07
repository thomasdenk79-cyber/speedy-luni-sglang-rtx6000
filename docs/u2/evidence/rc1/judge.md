# RC1 switch judgement (Opus orchestrator, 2026-12-07)

Candidate `u2/parity-rc1` eeb842695b1 = 299b6b8 + U2-P01/P02/P03/P04 (P05 deferred, startup only).

| Review | Model | Verdict | Disposition |
|---|---|---|---|
| P04 PLE side stream / expert map index | siemens/kimi-k3.1-pro | PASS, P2 only (needs GPU replay) | covered by RC1 teacher-forced A/B |
| P01/P02 GEMV ports | siemens/deepseek-v4.1-flash | HOLD, P1 missing `prealloc()` before graph capture | fixed in eeb8426, test added |
| Full RC1 diff | local/qwen3.8 (on A4 engine) | HOLD | P0s rejected: stream fork/join with `wait_stream`/`record_stream` is the capture-safe pattern used unchanged by A05 and confirmed by Kimi; init-order concern is speculative (PLE status reads constructed layers). P1 `apply_into` stride check is byte-identical to A05 and the kernel takes `out.stride(0)`. Exception-path state leak only matters after a forward already crashed. P2 notes recorded |
| Orchestrator | opus-5.5 | PASS | parity env gate 0 failures (`env-rc1-eeb8426.json`) |

Decision: PASS — boot RC1 with the short suite. Hold criteria: boot failure, graph-capture error, any `MISSING` marker, tf-logprob repeat ≠ 0, GSM8K < 241/250.
