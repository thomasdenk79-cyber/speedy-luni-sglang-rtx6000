# U2 card status

Single source of truth for card state. Only the orchestrator edits this file (via `tools/u2-notes-commit.sh`).
States: `todo` → `running` → `review` → `ACCEPT` | `REWORK` | `ESCALATED` | `HOLD-REWORK`.

| Card | State | Model | Engine SHA | Report | Note |
|---|---|---|---|---|---|
| A00 | ACCEPT | (Opus-launched agent) | 09ce273be2d | reports/U2-A00.md | 4 hand-port commits kept; Method R overwrites, A12 restores fixes |
| A01 | todo | mai-code-2-flash | | | |
| A02 | todo | orchestrator (mai-code-2); Opus if >20 UNSURE | | | |
| A03 | todo | mai-code-2-flash | | | |
| A04 | todo | mai-code-2-flash | | | |
| A05 | todo | mai-code-2-flash | | | |
| A06 | todo | mai-code-2-flash | | | |
| A07 | todo | mai-code-2-flash | | | |
| A08 | todo | mai-code-2-flash | | | |
| A09 | todo | mai-code-2-flash | | | |
| A10 | todo | mai-code-2-flash | | | |
| A11 | todo | mai-code-2 | | | |
| A12 | todo | mai-code-2 | | | re-apply protected fixes; required before G1 |
| C01 | todo | mai-code-2-flash | | | |
| G1 | todo | orchestrator | | | first boot |
| B01–B06 | todo | mai-code-2 | | | |
| C02–C06 | todo | see tasks.md | | | |
| G2 | todo | orchestrator | | | exact ABBA gate |
| G3 | todo | orchestrator | | | bulk B+C |
| G4 | todo | owner | | | prod switch |
