# U2-A10 fraction review — one-source verdict for the test fraction (read-only, 2026-12-05)

Independent local-`qwen3.8` review of `reports/U2-A10-parallel-preflight.md` against the
**live** launcher/container state, the A10 card (`tasks.md` §U2-A10), `plan.md`, the family
ledger, and the 2026-12-05 review round. No edits, no GPU work, no commit. Reviewer inputs
verified, not guessed (tasks rule 9).

Identities: repo `/srv/community-repos/speedy-wt/U2` (`u2/wip`, head `0e434486a6d` = A05 GDN
commit — the preflight's "GDN still uncommitted" note is stale); live control `071fe46a3c5`
mounted `/srv/community-repos/speedy-wt/A05 -> /opt/sglang`, container `speedy-prod`,
image `localhost/speedy-sglang-base:latest`, started 2026-12-05 13:31 CET; REF `0bacb363cf5`.

## 1. Live facts (measured this review)

Container env (full `podman inspect`): only launch-relevant overrides are
`CONC=8`, `DISPLAY_RESERVE_GB=4.2`, `FLASH_NEXT_HICACHE_GB=0`, `TARGET_MODEL=/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local`.
**No `MEM_FRACTION`, no `WA_MEM_FRACTION`, no `GPU_MEMORY_GB`, no `WA_LONG_MEM_FRACTION` are set**
in the container env, and `/opt/speedy/entrypoint.sh` contains none. Entry command:
`bash /opt/sglang/serve-fast.sh wa --language-model-only --enable-metrics --served-model-name
qwen3.8-flash-next --qwen4-exp-dense-fp8 shared_expert,attn,linear_attn,lm_head,mtp_dense`.

Live worker argv (`/proc/<scheduler pid>/cmdline`, read via `podman exec`) contains **two**
fraction flags, exactly as the A10 preflight §3 predicted:

```
… --mem-fraction-static 0.96 … --mem-fraction-static 0.916066945607 …
```

The first is `serve-local.sh` L24 (`MEM_FRACTION="${MEM_FRACTION:-0.96}"`) emitted at L67;
the second is `serve-fast.sh` L483 (wa branch) appending `"$WA_EFFECTIVE_MEM_FRACTION"`.
argparse last-wins → **the live control's effective fraction is 0.916066945607**, and the
0.96 occurrence is dead weight that an identity check must not read as "the" fraction.
`--context-length 262144` is present, so the L426 long-context reassignment
(`CONTEXT_LENGTH > 262144 → WA_LONG_MEM_FRACTION`) does **not** fire (not `>`-equal);
`WA_MEM_FRACTION` stays 0.96 (defaults L63/L181; L426 gate verified false).

GPU constant verified: `nvidia-smi` reports the serving GPU as RTX PRO 6000 Blackwell,
97887 MiB = **95.59 GiB** → the launcher constant `GPU_MEMORY_GB=95.6` (serve-fast L62)
matches the real device. (A second, irrelevant RTX 3500 Ada 12 GiB GPU is present on this host.)

## 2. Arithmetic (single subtraction, `fraction = base − DISPLAY_RESERVE_GB / GPU_MEMORY_GB`, serve-fast L429–441)

`4.2 / 95.6 = 0.04393305439330544`

| Scenario (base − reserve/total) | Resolved fraction | Source of the input |
|---|---|---|
| 0.96 − 4.2/95.6 (live control, defaults + env reserve) | **0.916066945607** | measured live argv, matches `.12g` of `0.96 − 4.2/95.6` bit-for-bit |
| 0.96 − 7/95.6 (pure REF defaults, no container env) | 0.886778242678 | serve-fast L62 default `DISPLAY_RESERVE_GB=7` |
| **0.85 − 4.2/95.6 (Astra provisional base)** | **0.806066945607** | `reviews-2026-12-05/astra-u2-review.md` item 6 ("input 0.85 becomes ~0.8061") |
| 0.844 − 4.2/95.6 (preflight OQ1 candidate) | 0.800066945607 | `reports/U2-A10-parallel-preflight.md` §3/§9 — **undocumented invention, not cited anywhere else** |
| base needed for exactly 0.80 | 0.843933054393 | derived |
| reserve needed to hit 0.80 at base 0.96 | 15.296 GB | derived (contradicts the fixed 4.2 the task mandates) |

Conclusion: with `DISPLAY_RESERVE_GB=4.2` and `GPU_MEMORY_GB=95.6` fixed, **no default path
produces ≈0.80**. The only documented way to ≈0.80 is base **0.85** → **0.8061**.

## 3. One-source requirement (traced, with citations)

1. **Canonical numeric source = Astra review** `docs/u2/reviews-2026-12-05/astra-u2-review.md`
   item 6 (binding review round, adopted into tasks.md A10/C01/G2): "0.85 is a provisional
   **effective** fraction… REF subtracts `DISPLAY_RESERVE_GB/GPU_MEMORY_GB`: with run-fast's
   4.2/95.6, **input 0.85 becomes ~0.8061**". Mechanism: pass the **resolved** value once via
   `MEM_FRACTION` into `serve-local.sh` (which already emits the flag at L67); refuse extra WA
   CLI overrides; assert exactly one flag; on frozen T1 assert the identical **parsed** value and
   record its duplicate legacy flags.
2. `tasks.md` L130 "resolved effective fraction ≈ 0.80" and `reports/U2-C01-parallel-preflight.md`
   §4 "resolved effective ≈ 0.80" are **rounded restatements of the Astra 0.8061**, not independent
   numbers. The A10 card text quotes only the reserve pair (4.2/95.6) but never the base 0.85 —
   this omission is why the preflight called the value an arithmetic gap.
3. The A10 preflight itself (OQ1, §3) proposes base **≈0.844** (→0.8001) as one option **without
   citing the Astra review**, which already pins the provisional base at 0.85. The preflight
   therefore (a) correctly proves the live value is 0.9161, but (b) missed the existing
   documented source and offered a competing candidate. Its "live control runs 4.2 ⇒ 0.9161" and
   the double-flag mechanism are confirmed correct by this review.
4. `plan.md` L14 gives the **policy** ("reduced fixed `--mem-fraction-static`, same value for all
   A/B arms, record in bench identity; capacity work deferred to `QFN-R01-MEMACCT` after U2-4")
   but deliberately **no number**; families `QFN-R01-MEMACCT` (families.yaml L48) and
   `QFN-U2-MEMACCT` (L138) are HOLD-REWORK and forbid launch-flag tuning as a fix — so the
   0.85/0.8061 is a **test-release headroom constant**, not capacity tuning, and must be recorded
   per row (plan.md L48 evidence fields) and in the G2 bench identity (runbook L109 "single
   `--mem-fraction-static` source").
5. Container side: `container/run.sh` carries a literal extra `--mem-fraction-static 0.96`
   (C01 preflight §4) — must not be copied into `run-u2.sh`; the C01 env array must carry
   `DISPLAY_RESERVE_GB=4.2 GPU_MEMORY_GB=95.6` and the base, and `serve-local.sh`'s print whitelist
   (L92–98) already exports `MEM_FRACTION`, `WA_MEM_FRACTION`, `DISPLAY_RESERVE_GB`, `GPU_MEMORY_GB`
   so the `--print` JSON can assert all four plus exactly one flag in argv.

**Verdict:** the correct test assertion for the A10 exact profile is
`resolved = 0.85 − 4.2/95.6 = 0.806066945607` (assert as `≈ 0.806`, never a bare `0.80`), with
`MEM_FRACTION`/`WA_MEM_FRACTION` base pinned to **0.85** explicitly in the exact profile. For the
frozen T1 arm: keep its double-flag legacy (do not edit frozen `071fe46a3c5`), boot it with the
same `WA_MEM_FRACTION=0.85` env so its parsed effective value equals 0.8061, and record the
duplicate `--mem-fraction-static` flags verbatim in the bench identity (per Astra item 6).

## 4. Conflicts found

| # | Conflict | Evidence | Severity for A10 |
|---|---|---|---|
| C1 | Card/C01 "≈0.80" vs live 0.9161: no documented path from REF defaults + 4.2/95.6 to 0.80 | tasks.md L130; live argv | blocking Done-gate only; resolved by pinning base 0.85 |
| C2 | Preflight OQ1 base **0.844** (undocumented) vs Astra-provisional **0.85** (documented, review-round binding) — different resolved values (0.8001 vs 0.8061) for the same "≈0.80" text | preflight §3/§9 vs astra review item 6 | owner must pick one; 0.85 is the only sourced candidate |
| C3 | Control-arm legacy double flag (`0.96` dead, `0.916…` wins) — an identity check reading the first flag records the wrong fraction | live worker argv | must record **parsed/resolved** value, per Astra |
| C4 | Preflight §3 fix direction (serve-fast exports `MEM_FRACTION="$WA_EFFECTIVE_MEM_FRACTION"`, drops CLI flag, refuses caller override with exit 2) is **consistent** with Astra item 6 — no conflict, but the preflight must also pin the **base**, else the rework ships with 0.9161 silently | both sources | none if owner confirms 0.85 |
| C5 | Long-context reassignment (serve-fast L426, `WA_LONG_MEM_FRACTION`) can silently re-replace the base above 262144 ctx — Astra flags "long-context code can replace it again" | script L426, live ctx = 262144 (gate false) | exact profile must pin `WA_LONG_MEM_FRACTION=0.85` too, or assert `CONTEXT_LENGTH ≤ 262144` |
| C6 | W4/W16 branches (L480/L482) keep their own hard-coded fractions (0.935/0.93) — out of A10 scope, do not "fix" them (Astra: do not edit unrelated profiles) | serve-fast L480–483 | scope guard |
| C7 | Live control env currently runs with base **0.96** (no override) — its current 0.9161 ≠ 0.8061; G2 "same fraction, both arms" therefore needs an explicit control re-boot with `WA_MEM_FRACTION=0.85`, not just a U2-side change | `podman inspect` env | orchestrator scheduling decision |

## 5. Owner decision needed (orchestrator / mai-code-2, one line each)

- **D1 (base):** adopt Astra's provisional **0.85** → assert resolved **0.8061** (recommended; only
  documented source), **or** order the un-sourced 0.844/0.8001 (preflight OQ1), **or** rebase the
  card text to the measured control value 0.9161 (not recommended: contradicts plan.md "reduced"
  headroom rule and Astra).
- **D2 (test wording):** replace "≈0.80" in tasks.md A10 and C01 preflight with the exact 12-digit
  resolved value of the chosen base, asserted from the `--print` JSON (`env` carries the four
  fraction inputs; argv carries exactly one flag).
- **D3 (control arm):** confirm re-boot of frozen T1 with `WA_MEM_FRACTION=0.85` for G2 and the
  recording of its legacy duplicate flags as identity evidence (no edits to `071fe46a3c5`).
- **D4 (guard):** exact profile pins `WA_LONG_MEM_FRACTION` (or asserts `CONTEXT_LENGTH ≤ 262144`)
  so the L426 branch cannot re-replace the base; W4/W16 untouched.

Single-fraction rework itself (serve-local sole emitter, WA export + exit-2 refusal, assert test)
is target-independent and can land before D1 is answered — as the preflight correctly says.

## 6. Corrections to the reviewed preflight

1. §3/§9 OQ1: "≈0.80 does not follow from anything" → it follows from the **documented** Astra
   provisional 0.85 (item 6); cite it. The 0.844 candidate should be dropped or explicitly ordered.
2. §7 step 4 mentions `GPU_MEMORY_GB=95.6` but not the base — add the base pin (`WA_MEM_FRACTION=0.85`
   → exported `MEM_FRACTION`) to the exact-profile commit.
3. Preflight header: A05 GDN commit **has landed** since preflight (`0e434486a6d`); A05 row state
   should be re-checked at card start (head moved again).
4. §9 OQ5 (front-timing split) and OQ1's alternative mechanisms are otherwise sound; the double-flag
   mechanism, last-wins direction, print-whitelist and CPU-test plan were all re-verified against
   scripts at `071fe46a3c5`/`0bacb363cf5` (byte-identical for these lines) and the live process.
