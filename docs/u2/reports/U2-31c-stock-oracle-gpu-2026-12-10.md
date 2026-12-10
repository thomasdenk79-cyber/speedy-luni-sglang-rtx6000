# U2-31c stock-oracle GPU gate (2026-12-10)

## Verdict

**HOLD-REWORK.** The stock-oracle benchmark is now operational, but no custom path qualifies for serving or speed promotion.

## Engine identity

- Candidate: `86cb21f27f9`, branch `u2/u31c`
- GPU: NVIDIA RTX PRO 6000 Blackwell Workstation Edition
- Stock path: FlashInfer `fp4_quantize` + deployed `_run_flashinfer_cutlass/cutlass_fused_moe`
- Stock configuration: `LOWM=0`, `prune_tau=0`, uniform routing over all 512 experts
- Comparison fix: activation-global `a1`/`a2` use scalar views for FlashInfer; custom inputs are unchanged

## Executed gates

```text
python3 test/registered/unit/layers/moe/test_sm120_lowm_moe_stock_oracle_bench.py
Ran 3 tests in 0.001s
OK
```

The M=1 stock gate produced `stock-m1.json`; eager/warm stock sweep produced 8 rows with 100 samples per M. Custom comparison produced 16 eligible rows with 30 samples per side.

## Stock oracle

| M | median ms | CV |
|---:|---:|---:|
| 1 | 0.200624 | 0.0874 |
| 2 | 0.219840 | 0.0284 |
| 4 | 0.240976 | 0.0231 |
| 8 | 0.342720 | 0.0156 |
| 16 | 0.476496 | 0.0164 |
| 32 | 0.668704 | 0.0129 |
| 52 | 0.824432 | 0.0162 |
| 64 | 0.902992 | 0.0245 |

All rows passed the schema, checksum, finite-timing and arithmetic-label contracts. The first M=1 minimal sample was 0.307296 ms; the full warm sweep is the reported baseline.

## Custom versus stock

| M | Path | Arithmetic | custom/stock | cosine | max relative error |
|---:|---|---|---:|---:|---:|
| 1 | v2 | W4A16 | 2.206 | 0.986551 | 95.1 |
| 1 | persistent | W4A16 | 2.272 | 0.986551 | 95.1 |
| 2 | v2 | W4A16 | 3.696 | 0.988615 | 527 |
| 2 | persistent | W4A16 | 0.469 | 0.988615 | 527 |
| 4 | v2 | W4A16 | 5.946 | 0.986278 | 5338 |
| 4 | persistent | W4A16 | 0.800 | 0.986278 | 5338 |
| 8 | v2 | W4A16 | 8.554 | 0.986911 | 1063 |
| 8 | persistent | W4A16 | 1.072 | 0.986911 | 1063 |
| 16 | v2 | W4A16 | 11.929 | 0.987010 | 2824 |
| 16 | v3 | FP4xFP4 | 11.775 | 0.987979 | 2824 |
| 32 | v2 | W4A16 | 14.812 | 0.986173 | 56914 |
| 32 | v3 | FP4xFP4 | 14.081 | 0.988385 | 56914 |
| 52 | v2 | W4A16 | 15.970 | 0.986674 | 51302 |
| 52 | v3 | FP4xFP4 | 13.984 | 0.990063 | 31278 |
| 64 | v2 | W4A16 | 16.321 | 0.986817 | 24829 |
| 64 | v3 | FP4xFP4 | 13.525 | 0.990989 | 20352 |

## Findings

- Cosine similarity is not stock parity: every custom row has very large elementwise relative error.
- Static v3 (`v3_variant=3`) fails exactness despite carrying the same nominal FP4xFP4 arithmetic label.
- v2 and persistent are `different-arithmetic` W4A16 versus stock FP4xFP4 and cannot support a same-work speed claim.
- v2 is 2.2x to 16.3x slower than stock over its measured band.
- v3 is 11.8x to 14.1x slower than stock at M=16..64.
- Persistent is faster than stock at M=2/4 only, but stock parity fails and persistent grid/barrier safety remains unqualified.
- No evict/graph or PDL promotion follows from this result because the correctness gate failed first.

## Next proof

1. Isolate and fix the stock-output divergence, beginning with per-stage v3 quantization, FC1 scale/activation layout, FC2 reduction and finalizer against tensor-level stock fixtures.
2. Replace persistent grid spin synchronization with guaranteed-progress launch semantics; then run bounded concurrent eager/graph stress before timing.
3. Re-run exact stock parity at every M and threshold boundary, including sparse/hot experts and tails.
4. Only after parity passes, repeat graph/warm/evict timing and require custom/stock <= 0.90 throughout the enabled band.

Until those proofs pass, serving remains stock-only with `SGLANG_SM120_LOWM_MOE=0`.

## Evidence files

- `docs/u2/evidence/u2-31c-86cb21f/stock-m1.json`
- `docs/u2/evidence/u2-31c-86cb21f/stock-sweep-eager-warm.json`
- `docs/u2/evidence/u2-31c-86cb21f/custom-eligible-eager-warm.json`
