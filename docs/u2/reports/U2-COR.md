# U2-COR correctness bundle report

- Base → end: `c08b7c1af70` → `a4751e2bbff` (`u2/cor`)
- Review: independent gate **PASS**; no P0/P1 blockers; diff check clean.
- Serving state at start: stock path, custom LOWM off.

## Commits

| SHA | Scope | Gates |
|---|---|---|
| `0cdc4ac6b06` | QSA partial-page ceiling in eager and graph writers | host page-tail test PASS; kernels GPU-pending |
| `2acf98cd6ec` | real NEXTN min_p consumer tests | 7/7 PASS |
| `e595779956b` | argv secret redaction | 9/9 PASS |
| `ac8f0019abb` | four flash-next-fast third-party notices | byte-equal to REF `0bacb363cf5` |
| `36459549599` | adaptive decision/activation split | superseded/reworked by following commits |
| `ea6971d426c` | retry-safe adaptive activation | covered by final suite |
| `584b1e26843` | confidence two-phase switch + EAGLE rollback | superseded/extended by following commits |
| `be54237e29a` | cancellation and exception-safe rollback | covered by final suite |
| `a4751e2bbff` | exact aggregate-QSA leaf rollback | final 67/67 CPU tests PASS |

## Final CPU proof

```text
python -m unittest registered.unit.spec.test_adaptive_confidence \
  registered.unit.spec.test_adaptive_spec_params \
  registered.unit.spec.test_adaptive_runtime_state \
  registered.unit.spec.test_adaptive_runtime_state_sizing
Ran 67 tests in 11.011s
OK
```

Additional: `git diff --check c08b7c1af70..a4751e2bbff` clean; compileall passed.

## Independent review

PASS: repeated commits do not extend grace; stale confidence pending state is replaced; grace/backoff commits only after activation; QSA leaves (including duplicate aggregate children) restore independently; rollback failures preserve the original exception as notes.

## GPU-pending

- Boot/smoke of immutable `a4751e2bbff` with LOWM=0.
- QSA graph partial-page replay at a 140-token non-page-aligned row.
- Adaptive 3↔15 runtime activation plus failed-apply/rollback stress.
- Stock C1/C8 warm control and U2-30 profile on the corrected SHA.
