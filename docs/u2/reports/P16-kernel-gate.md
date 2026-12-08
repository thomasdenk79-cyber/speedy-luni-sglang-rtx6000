# P16 kernel-parity gate hardening

## Result

The kernel inventory comparator is fail-closed and diagnostic output cannot grant
G2. A comparison now requires adjacent, trace-hash-bound identity manifests;
`--unverified` exits 3 and never prints `RESULT PASS`.

## Contract

- Parse one complete gzip JSON trace only; reject malformed events, non-finite or
  negative timing, empty inventories and ambiguous directories.
- Count exactly 60 `_qsa_draft_{steps,graph}_metadata_kernel` **kernel** events.
- Bind engine SHA, C1 phase, execution mode, shapes, work and the same named
  route set through `*.json.gz.identity.json`.
- Validate each required route call count from the trace.
- Normalize only reviewed generated families. Cake NVFP4 and two CUTLASS
  families are scoped replacements; unrelated collisions, `NEW`, `MISSING`,
  `RARER` and `SLOWER` fail.
- Keep busy time separate from trace wall span.
- Accept waivers only as `KERNEL <name> <source:line> <reason>` with an existing
  cited line. `NEW` cannot be waived.

## Tooling

Generate an identity manifest adjacent to a reviewed trace:

```bash
tools/u2_trace_identity.py TRACE.json.gz \
  --phase C1 --execution graph \
  --shapes 'C1 verify widths <= 8' --work '60 spec steps' \
  --route kernel_cake_qsa_nvfp4=720 \
  --route _mask_tail_kernel=2880
```

The qualification invocation remains:

```bash
tools/u2_kernel_parity.py A05.json.gz CANDIDATE.json.gz
```

## Verification

`python3 -m unittest -v tests.test_u2_kernel_parity` covers 17 cases, including
empty/truncated/malformed data, non-finite values, CPU step spoofing, route count
collapse, scoped normalization, paired identity, strict waivers and the
non-success diagnostic exit.

Historical A05/RC6b manifests exist beside their traces. Strict comparison
correctly holds them because their execution identities differ; unverified
comparison exits 3 and reports the real current inventory mismatch. These
historical traces are evidence, not a G2 qualification pair.
