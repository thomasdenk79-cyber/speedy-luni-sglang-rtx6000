# U2 model routing evidence

## Scope

Model selection must use exact identities, measured task evidence, and cost. An OpenCode alias,
product name, or model role is not evidence of a capability ranking.

## Verified identities in this workstation

| OpenCode route | Exact configured endpoint model | Verified properties | Cost in config | Evidence |
|---|---|---|---:|---|
| `local/qwen3.8` | `qwen3.8-flash-next` | 176B MoE, 6B active; reasoning; 256k context; Artificial Analysis Intelligence Index 28; owner-assigned strong local implementer/reviewer | input/output 0 | `~/.config/opencode/opencode.jsonc`; local `/v1/models`; Artificial Analysis model page; owner comparison decision |
| `hp/qwen4-35b` | `Qwen4-35B-A3B` | 35B A3B; reasoning endpoint; 262,144 context; owner reports stronger code/SWE capability than Qwen3.8 Flash Next in some tasks and lower general intelligence than the newest model | input/output 0 | HP host `basalt`, direct LAN endpoint `http://hp.local:8080/v1/models`; owner comparison decision |
| `github-copilot/mai-code-2#medium` | `mai-code-2` | owner-assigned slight advantage in broad reasoning over the local implementer; no published Artificial Analysis Intelligence Index value found | non-zero/unknown | OpenCode session record; owner comparison decision |

The model used for local work is **not** Qwen3 8B or a general 8B model. The `qwen3.8` token is
an OpenCode alias. The HP endpoint is accessed directly over the trusted lab LAN at
`http://hp.local:8080/v1`; no SSH forwarding is required.

## Routing rules

1. Do not rank models by alias, parameter-name fragments, vendor, or claimed reasoning ability.
2. Use an exact model ID and record the source of its identity before assigning work.
3. Prefer zero-cost local endpoints for bounded, reproducible implementation and review tasks
   when the servers are healthy and no measurement/GPU-quiet window is active. Use
   `local/qwen3.8` first for high-throughput implementation; use `hp/qwen4-35b` for a non-overlapping
   architecture, long-context, SWE-heavy review or second writer only when it owns distinct paths.
4. With two local zero-cost endpoints available, use 1–2 useful concurrent HP Qwen4 requests only
   when their contexts and expected output preserve available cache/KV headroom. The endpoint is
   **not serialized**, but it does not scale well: 262,144 context/KV budget is often enough for one
   implementer or two carefully scoped sessions. Prefer an implementation/review handoff unless
   parallel jobs are small, cache-friendly, and non-overlapping. Never duplicate the same task.
5. Use the runbook-mandated MAI orchestrator for DAG decisions, status, independent verification,
   and final acceptance. This is a separation-of-responsibility rule, not proof that MAI has a
   higher intelligence index.
6. A delegated model must have explicit paths, tests, stop conditions, and no overlapping writer.
7. Judge task suitability from observed outcomes on this workload: scope violations, gate failures,
   independent review findings, correction count, latency, and cost per accepted commit.
8. Escalate only after the documented trigger, because a larger or costlier model is not presumed
   to be correct.
9. Record unknown benchmark values as `unknown`; never infer zero, a ranking, or superiority.

## Immediate U2 policy

- A06 implementation: `local/qwen3.8` (`qwen3.8-flash-next`), one writer, CPU only.
- After the implementation has landed, `hp/qwen4-35b` reruns/assesses its gates and performs the
  independent code review on the immutable head; it never edits the writer's worktree.
- Subsequent cards use the same handoff: zero-cost Qwen3.8 implementer → zero-cost Qwen4-35B tester /
  reviewer → MAI gate. HP capacity/KV headroom takes precedence over parallelism; the endpoint is
  concurrent but poorly scaling, so use two sessions only for clearly bounded, non-overlapping work.
- A06 acceptance: MAI reruns gates and considers the HP review; the implementer never self-approves.
- GPU release: MAI + local PASS/PASS on the same immutable bundle, as required by the runbook.
- If benchmark identity is uncertain, stop routing by that benchmark and use task evidence until
  an exact comparable score is available.
