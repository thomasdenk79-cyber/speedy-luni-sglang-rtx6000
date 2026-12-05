# U2 model routing evidence

## Scope

Model selection must use exact identities, measured task evidence, and cost. An OpenCode alias,
product name, or model role is not evidence of a capability ranking.

## Verified identities in this workstation

| OpenCode route | Exact configured endpoint model | Verified properties | Cost in config | Evidence |
|---|---|---|---:|---|
| `local/qwen3.8` | `qwen3.8-flash-next` | 176B MoE, 6B active; reasoning; 256k context; Artificial Analysis Intelligence Index 28 | input/output 0 | `~/.config/opencode/opencode.jsonc`; local `/v1/models`; Artificial Analysis model page |
| `github-copilot/mai-code-2#medium` | `mai-code-2` | orchestrator session identity; no published Artificial Analysis Intelligence Index value found | not established in local config | OpenCode session record; Artificial Analysis MAI searches returned no numeric index |

The model used for local work is **not** Qwen3 8B or a general 8B model. The `qwen3.8` token is
an OpenCode alias.

## Routing rules

1. Do not rank models by alias, parameter-name fragments, vendor, or claimed reasoning ability.
2. Use an exact model ID and record the source of its identity before assigning work.
3. Prefer the zero-cost local endpoint for bounded, reproducible implementation and review tasks
   when the server is healthy and no measurement/GPU-quiet window is active.
4. Use the runbook-mandated MAI orchestrator for DAG decisions, status, independent verification,
   and final acceptance. This is a separation-of-responsibility rule, not proof that MAI has a
   higher intelligence index.
5. A delegated model must have explicit paths, tests, stop conditions, and no overlapping writer.
6. Judge task suitability from observed outcomes on this workload: scope violations, gate failures,
   independent review findings, correction count, latency, and cost per accepted commit.
7. Escalate only after the documented trigger, because a larger or costlier model is not presumed
   to be correct.
8. Record unknown benchmark values as `unknown`; never infer zero, a ranking, or superiority.

## Immediate U2 policy

- A06 implementation: `local/qwen3.8` (`qwen3.8-flash-next`), one writer, CPU only.
- A06 acceptance: MAI reruns gates and independent review; local reviewer does not self-approve.
- GPU release: MAI + local PASS/PASS on the same immutable bundle, as required by the runbook.
- If benchmark identity is uncertain, stop routing by that benchmark and use task evidence until
  an exact comparable score is available.
