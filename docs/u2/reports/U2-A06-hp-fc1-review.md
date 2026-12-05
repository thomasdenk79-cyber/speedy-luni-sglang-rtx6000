# U2-A06 FC-1 HP Basalt review

- Reviewer: `hp/qwen4-35b` (`Qwen4-35B-A3B`, Basalt 0.6.2)
- Immutable tip reviewed: `52c6066cf1511212adfb144c21d563eacb40e03f`
- Method: read-only direct OpenAI request containing the exact four-path net diff; 1,537 prompt
  tokens, 6.1 s prompt, 70.3 predicted tok/s. A second focused 430-token validator review completed.

## Findings

1. **Actionable: `speculative_eagle_topk=0` is accepted.** The FC-1 expression
   `(self.speculative_eagle_topk or 1) > 1` treats 0 as unset/1, while the A05-landed contract only
   permits `None` or `1`. A06 must use explicit `is not None and != 1` semantics and add 0/negative
   cases while preserving the ReplaySSM-first error.
2. **Rejected false positive: positional tuple location.** HP initially assumed insertion order must
   match declaration locality. The existing gate `test_builtin_fields_have_explicit_positional_slots`
   proves the complete flattened `ServerArgs` field tuple equals `POSITIONAL_FIELD_ORDER` exactly at
   the landed tip; that test passed. Do not move the names.
3. **Rejected false positive: unrelated dense-FP8 field.** `qwen4_exp_dense_fp8` exists in A05-landed
   `fields/model.py`; the FC-1 tuple append repairs a pre-existing positional-slot gate red since
   A05. It is justified by the same CPU gate, not scope smuggling.
4. **Not actionable without evidence: bare ReplaySSM attributes.** `ServerArgs` is fully constructed
   before `check_server_args()` and the test builds all attributes. Defensive `getattr` is not added
   without a partial-construction reproducer because it could mask initialization defects.

## Verdict

FC-1 initial review: **REWORK** for the 0/negative `eagle_topk` hole. All other HP concerns were
resolved by existing evidence. Follow-up `02bf06016fc` changed the guard to accept exactly
`None`/`1`, added 0/negative tests, and landed on `origin/u2/wip`.

Focused re-review of immutable `02bf06016fc` plus the `f0bb89a0c02` sizing-test commit returned
**PASS** (no blockers). Combined focused execution ran 27 tests in 0.052 s, `OK`; protected U2
blobs stayed identical to `09ce273be2d`, and `git diff --check` passed. Append-only history was
retained.
