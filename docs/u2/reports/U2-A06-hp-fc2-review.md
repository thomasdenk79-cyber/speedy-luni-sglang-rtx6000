# U2-A06 FC-2 HP Basalt review

- Reviewer: `hp/qwen4-35b` (`Qwen4-35B-A3B`, Basalt 0.6.2)
- Immutable producer: `38e3fde2113`
- Method: direct read-only OpenAI reviews, 2,419 and 2,645 prompt tokens; HP output 70–85 tok/s.

## Verdict

**HOLD-REVIEW until the deferred test lands.** No production defect was proven by the code-only
review; four hypotheses remain coverage gaps that the executor must resolve before FC-2 ACCEPT:

1. Add or document the PP invariant for none-mode scratch. The unit currently uses `pp_size=1`;
   prove that `max_stage_mamba_layers` is already stage-local or apply explicit PP scaling.
2. Add an adaptive-vs-nonadaptive comparison at the same launch width; adaptive maximum use is
   only compared between two adaptive launch widths today.
3. Add an explicit divisibility assertion if `conv` shape products must be integral multiples of
   `conv_kernel - 1`; otherwise retain the exact REF formula with the invariant documented.
4. Confirm `temporal[0]` is the intended recovery width; the fixed 48/128/128 fixture exercises
   it but no varying-shape test proves the source contract.

The fixture `adaptive/w16_mc.json` is untracked at review time but present in the executor tree;
its existence must be proven by the immutable test commit. HP does not recommend changing the
REF algorithm solely from these hypotheses. The following QSA-KV test commit and its full
`test_mamba_none_mode_sizing` result decide PASS/REWORK.

Independent static recheck of `38e3fde2113`: Ruff F821/F401/F811/F841 and `py_compile` PASS;
`git diff --check` PASS; protected QSA files byte-identical to U2 baseline.
