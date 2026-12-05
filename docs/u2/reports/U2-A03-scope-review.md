# U2-A03 scope review

**Verdict: FAIL**

The prior review's owner-set restriction was incorrect. `A04`, `A05`, `A06`, `A07`, and `A09` are valid and intended existing owner cards, as are `C02` and `A03`. The remaining-plan scope is not accepted at this gate yet because three `loader.py` functional hunks are left as `DEFER/other` rather than assigned to an owner card.

## Exact evidence

- `A04/A05/A06/A07/A09` are explicitly listed and used in `docs/u2/reports/U2-A03-remaining-plan.md:191-200`; that is valid owner coverage and is not grounds for FAIL.
- `loader.py` `@@ -1300,8 +1939,3 @@`, `@@ -1309,9 +1943,3 @@`, and `@@ -1318,0 +1947,2 @@` are marked `DEFER/other loader refactor` or `DEFER/other` at plan lines 149-151. These are functional source-resolution hunks, but no owner card is named. This leaves a no-owner gap and fails the sole required gate.
- The plan also has owner imprecision in additional mixed hunks (`weight_utils.py:68,90,93,103-104,117,119,126`; `loader.py:139,145`). Where it says `MIXED: MANUAL PATCH`, the row identifies the intended cards/symbols but does not give an exact line-delimited sub-hunk map. The gate requires an exact manual sub-hunk owner, so those rows need reconciliation rather than card-only or symbol-only assignments.
- Donor headers are correctly excluded/non-functional. Existing cards may own deferred hunks; no restriction to a four-card owner set applies.

## PASS evidence

- No GPU/container operation is part of the plan.
- No code or engine edit is required by this review.
- A03b execution remains independent and may continue.
- The plan is otherwise scoped to the five named files and explicitly separates functional A03 work from deferred C02/A04/A05/A06/A07/A09 work.

## Precise fix

Do not redesign or add engine work. Add exact owner/sub-hunk dispositions for the three unowned `loader.py` hunks at plan lines 149-151, and reconcile broad `MIXED`/`startup other` rows into exact manual sub-hunks with named owner cards (one owner per sub-hunk). Then re-run this same scope gate.
