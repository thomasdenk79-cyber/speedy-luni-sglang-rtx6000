# U2-P18 fixed-candidate evidence

## Identity

- Engine: `38f758db5c39a5b127227c6d03a8d7f749935ef5`
- Container: `speedy-prod`
- Port: `30000`
- `SPEEDY_DISPLAY_RESERVE_GB=4.2`
- `SPEEDY_WA_MEM_FRACTION=0.85`; resulting static fraction `0.806066945607`
- Cold-boot timeout: 3600 seconds
- Boot evidence: `38f758db-boot/`

## Kernel attribution and fix

A CPU+GPU stack trace attributed the remaining integer multiply to RecoverSSM boundary-index masking in `hybrid_linear_attn_backend.py`: `_rec_track_idx_buf[:B].mul_(crossed)` redirected requests that crossed no checkpoint boundary to discard slot 0.

Engine commit `38f758db5c3` fuses that mask into the existing small-copy launch while preserving the eager fallback, rejecting destination aliases, and normalizing noncanonical bool bytes.

## Strict parity

| Sample | Markers | Integer `MulFunctor` | Result |
|---|---:|---:|---|
| r1 | 60 | 0 | `PASS 0` |
| r2 | 60 | 0 | `FAIL 4` from request-dependent RARER route counts |
| r3 | 60 | 0 | `PASS 0` |

The two strict passing traces are stored under `38f758db-traces/`, with adjacent SHA-bound identity manifests. The r2 diagnostic is retained outside the qualifying evidence pair and recorded in the shared cache.

- r1: busy 915.5 ms vs 940.2 ms reference; span 769.5 ms vs 735.5 ms.
- r3: busy 909.3 ms vs 940.2 ms reference; span 984.4 ms vs 735.5 ms.

## Matched qualification

- One balanced `A1,B1,B2,A2` block completed 48/48 at C1/C2/C4/C6/C8 after mandatory C1/C2/C4/C8 warmup.
- Median B/A ratios: C1 `1.0197`, C2 `1.0365`, C4 `1.0355`, C6 `1.0164`, C8 `1.0274`; every paired ratio is also above `0.99`.
- Candidate TF repeat passed 447/447 with zero delta; A1/B1 matched the established 425/447 top-1 and log-probability floor.
- Matched 250-item accuracy was 245/250 GSM8K and 221/250 MMLU, versus control 245/250 and 222/250, with zero errors.
- Full candidate accuracy was 1282/1319 GSM8K, 862/1000 MMLU, and 3/3 at each 64K/128K/256K needle.

## Decision

P18 and streamlined G2 **PASS** for immutable engine `38f758db5c39a5b127227c6d03a8d7f749935ef5`. See `docs/u2/reports/U2-G2-38f758db.md` for the paired evidence and limits. This is not a G4 LKG claim.
