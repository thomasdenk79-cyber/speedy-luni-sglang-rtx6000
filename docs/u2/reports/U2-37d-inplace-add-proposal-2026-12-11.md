# U2-37d proposal: in-place `gated_value + conv_output` (not landed — waiting for cap ladder)

Date: 2026-12-11. Status: **design verified read-only; landing blocked until the
U2-36 cap ladder finishes** (the ladder keeps engine HEAD immutable at
`c883073484e8ba2d85ace97de49c872dff2febbd` so every step reuses the warm
per-SHA FlashInfer JIT cache).

## Problem

At 1.18M/chunk-4096 the PLE activation chain dies one allocation after the
in-place SiLU fix: `output = gated_value + conv_output`
(`python/sglang/srt/models/qwen4_exp.py:2189`, non-SP path; the SP twin is
`:2178`) requested 80 MiB with 51.62 MiB free
(`run-c883073484e8-20261211T000624Z`). This is the last full activation copy
in the chain and the binding allocation for the cap ceiling.

## Lifetime/safety analysis (verified 2026-12-11, `forward()` at :2062)

1. `gated_value` is produced at :2113 (fused gate reduce), :2126 (fused gate
   value) or :2130 (`gate * value.unsqueeze(-2)`); every producer returns a
   fresh tensor.
2. Its consumers before the add: norm at :2131 (`gated_value_normed`), conv
   args at :2151–2152 (fused-conv path only, which **returns early** at
   :2166), and the add itself.
3. After `output = gated_value + conv_output` the function never references
   `gated_value` again; `gate`/`value` locals are dead too. The caller only
   receives `output`.
4. `gated_value = gated_value.flatten(-2)` (:2132) may return a view of the
   same storage, so `out=` writes through to that storage — safe because no
   other live reference exists at that point.
5. `conv_output` comes from `_short_conv(gated_value_normed, …)` and cannot
   alias `gated_value` (different input tensor, fresh output).
6. Downstream `masked_fill_` and `_pad_token_rows` operate on `output`; with
   `out=` they operate on the reused storage, identical semantics.

Conclusion: replacing the out-of-place add with `torch.add(gated_value,
conv_output, out=gated_value)` removes the 80 MiB allocation with zero
semantic change — same class as the landed in-place SiLU (`c883073484e8`).

## Proposed patch (NOT applied)

Non-SP path (:2188–2189):

```python
        conv_output = self._short_conv(gated_value_normed, forward_batch, batch)
        torch.add(gated_value, conv_output, out=gated_value)
        output = gated_value
```

SP path (:2178):

```python
            torch.add(gated_value, conv_output, out=gated_value)
            output = gated_value
```

(The SP path is inactive at TP1 but kept consistent; both sites are one line.)

## Test plan (CPU gates before any GPU work)

- Extend `test/registered/unit/models/test_qwen4_ple_verify.py` with a
  pointer-reuse test mirroring `test_varlen_prefill_silu_reuses_conv_output`:
  zero-tolerance equality against the out-of-place reference **and**
  `output.data_ptr() == gated_value.data_ptr()` for the 32K/chunk-4096 PLE
  shape, plus the short-conv and decode fast-path shapes.
- Full existing PLE battery must stay green (currently 7/7).
- `git diff --check`, import/static gates.

## Landing procedure (after cap ladder)

1. One commit on `u2/u31c` via private index; trailer
   `Family: QFN-R01-MEMACCT` (activation-memory accounting, same family as
   `c883073484e8`); push to `origin HEAD:u2/u31c`.
2. New SHA ⇒ cold per-SHA JIT cache. Known failure mode: first boot may die
   at graph init (384 MiB workspace with cold-cache module loads). Plan:
   expect one failed boot that fully builds `/srv/llm-cache/speedy/u2/<newsha>/fi`,
   then retry — the exact pattern that qualified `c883073484e8`. Budget ~40 min
   nvcc for the first attempt.
3. Boot gate: full new SHA, 1.04M first (known-good baseline), 32K smoke,
   then fail-closed C1/C4 ×3 to prove no speed/exactness regression.
4. Only then resume the cap ladder above the previous maximum with the same
   32K smoke gate; the freed 80 MiB + reduced fragmentation should lift the
   ceiling above 1.18M (owner goal: largest practical NVFP4 KV).
5. Independent review (local/qwen3.8 implementer → HP review per card model)
   before the GPU switch, per the shared-tree rules.

## Expected payoff

- Removes the last known contiguous-headroom failure in the PLE chain.
- Cap ceiling becomes runtime-headroom-bound again; candidate follow-ups stay
  on the books: workspace preallocation before graph capture, and
  `SGLANG_ENABLE_POST_CAPTURE_KV_SIZING` (post-capture VMM KV backing).