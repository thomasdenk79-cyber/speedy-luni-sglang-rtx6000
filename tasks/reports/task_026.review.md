# T026 review

REVIEWER: github-copilot/claude-opus-5.5
STATUS: APPROVED

## Verdict

APPROVE. The corrected design matches `/srv/community-repos/speedy-sglang` at `f9bf31ad1a7` and has no remaining P0, P1, or P2 findings.

## Required rework resolved

- Gate A is described as adapting the non-speculative mixed one-token-tail path to EAGLE/NEXTN spec-v2, not as an existing working EAGLE feature.
- Spec-aware tail preparation uses the draft bonus/next token and committed sequence base, with split prefill draft-extend versus running-tail draft re-seeding.
- The contradictory donor claims in `docs/concept/sm120-architecture.md` are removed.
- Both the forced EAGLE reset and the server assertion are included in one capability-gated change.
- Runner citation, synchronous-first validation, status, and effort estimates are corrected.

## Optional P3

The A4 test wording should state that overlap is tested only when the resolved mode enables it. This correction was applied after approval.

No GPU, server, ticket, or external service was used by the reviewer.
