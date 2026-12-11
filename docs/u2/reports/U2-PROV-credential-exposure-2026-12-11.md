# U2-PROV incident: admin-key exposure in committed bench evidence (2026-12-11)

## Summary

During the U2-PROV review (P0 card, 2026-12-11) an exhaustive scan of all
committed `bench/runs/` evidence found two distinct 64-character
`SGLANG_ADMIN_API_KEY` values committed unredacted on 2026-12-09 and pushed to
`origin/main`. Both values are **already rotated**: neither matches the
current `SPEEDY_ADMIN_KEY` in `~/.config/workstation-setup/credentials.env`
(verified by SHA-256 comparison only; no value was printed or stored here).
The current wrapper redacts by key name and was verified against the
2026-12-11 Arm B run.

## Findings

- Leaked values identified by SHA-256-8 prefixes only: `b1098e25` (run arms
  b1/b1-warmup) and `ce876bfb` (run arms b2/b2-warmup).
- Exposure window: commits landing the G2-final 38f758db evidence
  (`c4ada464ac`, `785460953f`, `664b70cdeb`, `9a5a20417f`, `247627cd27` and
  neighbours) through the 2026-12-11 sanitization.
- Files (working tree, now sanitized): the four run directories
  `bench/runs/2026-12-09-u2-g2-final-38f758db-{b1,b1-warmup,b2,b2-warmup}/`,
  each with `benchmark-identity.json` and `podman-provenance.json`
  (12 unredacted occurrences total, 8 files).
- No other tracked file contains either value (byte-level scan of the whole
  working tree, excluding `.git`).

## Why the old gate missed it

`tools/u2-notes-commit.sh` scanned staged paths for a secret pattern that was
case-sensitive and did not allow quotes around the separator, so the JSON
shape `"SGLANG_ADMIN_API_KEY": "<value>"` and the uppercase env name passed
through. The gate now:

- matches case-insensitively,
- tolerates quoting between name, separator and value,
- covers `credential` as a keyword,
- keeps fail-closed behaviour (possible match blocks the commit; a human
  inspects and sanitizes or documents the false positive).

Verified: the hardened pattern matches JSON/env/lowercase leak shapes and
does not fire on `<redacted>` markers, the sanitization marker below, empty
values, name-only argv entries, or the script's own text.

## Actions taken

1. In-place sanitization of the 8 files: both values replaced with
   `<redacted-exposed-20261209-rotated>` (byte-level replacement; JSON
   structure preserved; re-scan confirms zero remaining occurrences).
2. Hardened the pre-commit secret gate in `tools/u2-notes-commit.sh`.
3. Confirmed the runtime redaction path in `tools/bench-run.sh` (key-name
   regex over collected `sglang_env`) is active in the current tool version;
   today's Arm B identity/provenance files show `<redacted>`.
4. Rotation verification: current admin key hash differs from both leaked
   values; the leaked keys are invalid for the current engine profile.

## Evidence-integrity note

The `artifact_sha256` maps inside the four sanitized `benchmark-identity.json`
files were computed at collection time over the un-sanitized contents. After
sanitization those recorded hashes are stale for exactly the sanitized files.
This is intentional and disclosed here instead of silently re-hashing: the
runs themselves (counts, throughput, identity) are unchanged, and the
sanitization marker is greppable for any future audit.

## Residual risk and required owner decisions

1. **Git history still contains the values.** Eradication needs a history
   rewrite (filter-repo/BFG) plus force-push; `scripts/pushguard` refuses
   force-pushes by design, so this requires an explicit owner decision.
   Given rotation, the leaked values are dead credentials; the rewrite is
   hygiene, not urgency.
2. **GitHub-side copies:** check for forks, cached views or clones of
   `thomasdenk79-cyber/speedy-luni-sglang-rtx6000` that predate the
   sanitization.
3. If the admin key is ever reused across environments, rotate again and
   scope it per host.

## Card state

U2-PROV: credential-exposure item **resolved in working tree** (blocked
future publication, sanitized, rotation verified, gate hardened). Remaining
U2-PROV items (sanitize-before-hash ordering, loaded-`.so` pinning,
in-window traffic reconciliation, comparator argv/exit persistence) stay open.