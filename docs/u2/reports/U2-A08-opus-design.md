# U2-A08 Opus design — FlashInfer 0.7.5.post1 overlay contract

- Author/judge: Opus 5.5 (subagent), 2026-12-05. Inputs: `docs/u2/tasks.md` A08 card,
  `docs/u2/reports/U2-A08-preflight.md` (notes `origin/main` 0323191+), REF `u1/merge-20261205`
  @ `0bacb363cf5`, U1 port commit `5638d618f1e` (`tools/flashinfer-0.7.5-port/`).
- Status: **design signed; executor mai-code-2 implements as written.** No engine edit, no GPU,
  no container run, no commit by this design run.
- Contents: 1 decisions · 2 source of truth · 3 assembler + manifest · 4 artifact key · 5 steps ·
  6 tests (CPU / G1) · 7 out of scope · sign-off.

## 1. Decisions (answers preflight §5 D1–D4 and §8 Q1–Q4)

| # | Decision |
|---|---|
| D1 | No file is stock-equivalent. **vt set (11 files: 9 modified + `tactic_rows_policy.py` + `gdn_aot_cache.py`) = required** for the exact profile. vtoea = vt set + `decode.py`, `prefill.py`, `_pinned_workspace.py` and the OEA hunks in the shared MoE files. |
| D1b | vtoea content is **ported now, not deferred** (cheap: same mechanism; `vt2vtoea.diff` exists). It is only *imported* when `OEA=1` (LOSSY opt-in); exact profile (`OEA=0`) never loads it. Launcher gate stays "both trees exist". No stub/stock-copy vtoea tree. |
| D2 | Version gates stay strict: `VERSION = "0.7.5.post1"` (constant replaced, not widened; no ranges, no `startswith`, no env override). Manifest regenerated from the installed RECORD of `13a05020f335`. Old 0.6.17 overlay files and MANIFEST are **replaced**, not merged. |
| D3 | Committed landing = generated 0.7.5 overlay files + new `MANIFEST.json` (reviewable diff). Generator scripts are committed alongside as the regeneration path; the assembler re-verifies at use time. |
| D4 | Artifact key = `sha256(image_id ‖ fi_version ‖ variant ‖ tree_sha256 ‖ sm)`; see §4. |
| Q3 | Extend `container/prebuild.sh` (one entry point) with a CPU **assemble** step; the nvcc/JIT build of the SM120 MoE module is GPU and happens in G1 into the same keyed dir. |
| Q4 | Tactic-rows approval stays off (`SGLANG_TACTIC_ROWS=0`, approved-sha unset). Policy-JSON distribution is a D card; not A08. |

## 2. Source of truth (no borrowed trees)

Per file, the overlay content is produced **only** from: stock 0.7.5.post1 wheel bytes (read from
the image) + committed generators/patches. U1 live trees (`speedy-wt/U1/flashinfer-{vt,vtoea}`) are
**read-only oracle**: compared by hash, never copied.

| Files | Generator |
|---|---|
| `fused_moe/core.py` | `tools/flashinfer-port/core.py` (from `5638d618f1e`, anchor-asserted) |
| `.../flashinfer_cutlass_fused_moe_binding.cu` | `tools/flashinfer-port/binding.py` |
| `.../cutlass_fused_moe_kernels.cuh` | `tools/flashinfer-port/cuh.py` + `cuh_vt.diff` / `cuh_vtoea.diff` |
| all others (`moe_kernels.h`, 4 GDN files, `jit/core.py`, `jit/fused_moe.py`, vtoea `decode.py`/`prefill.py`) | **3-way rebase**: `git merge-file <stock-0.7.5> <stock-0.6.17> <REF-overlay-0.6.17>`; stock 0.6.17 bytes come from image `3a2902d67e7d` (CPU, read-only). Clean result → committed as `tools/flashinfer-port/patches/<variant>/<path>.patch` (diff stock-0.7.5 → result). Conflict → executor resolves by hand, records the hunk in the report; conflict on a non-trivial API hunk → stop, escalate (Opus). |
| added files (`tactic_rows_policy.py`, `gdn_aot_cache.py`, `_pinned_workspace.py`) | REF overlay bytes as-is (pure adds; preflight shows REF = U1 for two of them). `gdn_aot_cache.py` differs REF vs U1 → take REF, then apply the delta needed for 0.7.5 as a patch (merge-file with empty base is meaningless; diff REF vs U1 oracle and port only hunks justified by a 0.7.5 API change, listed in report). |

Oracle check (mandatory, not a gate on equality): for each file report `generated == U1-live`
yes/no; every *no* gets a one-line explanation (e.g. U1 had a later fix → port it as a patch with
reason; or U1 diverged diagnostically → keep generated). Unexplained diffs block DONE.

Port hygiene: scripts move to `tools/flashinfer-port/` (no version in dir name; version lives in
the manifest). Parameterize every hardcoded path via argv (`--stock-root`, `--out`, `--variant`);
drop `cuh_*_patched_backup`, `cmds.py`, `compile*.sh` (GPU, replaced by G1 JIT path) — `imports.py`
and `check_imports.py` keep, with `--root` arg and output path argv. Each generator first asserts
`importlib.metadata.version("flashinfer-python") == "0.7.5.post1"` of the stock root it reads.

## 3. Assembler + manifest

`tools/assemble_flashinfer.py` keeps its mechanism (RECORD-driven stock copy, overlay substitution,
tree hash, refusal on non-empty target). Changes only:

1. `VERSION = "0.7.5.post1"`; gates 1–3 unchanged in logic.
2. New subcommand `tools/assemble_flashinfer.py manifest --write` (runs in the image): for each
   overlay path emits `{path, variant, wheel_sha256: <RECORD hash> | "added", overlay_sha256}`;
   top level `{version, fi_git_commit: "61f84d72…", image_id: "13a05020f335", generated_by}`.
   `wheel_sha256` is read from RECORD **and** recomputed from the file bytes; mismatch → refuse.
3. `--check` mode (default for prebuild): re-derive manifest in memory, byte-compare with the
   committed one; any diff → exit 1 with hint `run manifest --write and review`.
4. Assembled tree writes `flashinfer/.speedy-overlay.json` = `{version, variant, tree_sha256,
   manifest_sha256, image_id}`; `serve-fast.sh` FI gate (LAUNCHER unit) checks this file exists and
   `version` equals the installed wheel version, else exit 2 with assembler hint. (This also kills
   the preflight §4 hazard: old 0.6.17 trees lack the marker.)

## 4. Prebuild artifact key

```
key = sha256("13a05020f335|0.7.5.post1|<variant>|<tree_sha256>|sm_120a")[:16]
dir = /srv/llm-cache/speedy/u2/flashinfer/<variant>-<key>/
      flashinfer/                (assembled tree, read-only after write)
      KEY.json                   (all key inputs in clear + manifest_sha256)
      jit/                       (FLASHINFER_JIT cache; filled in G1 on GPU)
```
- Image ID = full `podman image inspect --format {{.Id}}`, prefix check against the lock `13a05020f335`.
- Engine SHA is **not** in the key (overlay is independent of the sglang tree); the U2 run dir only
  symlinks `flashinfer-vt|vtoea` → the keyed dir. Existing keyed dir with matching `KEY.json` = hit
  (no rebuild); mismatch or partial dir (no `KEY.json`) = rebuild into a fresh temp dir + atomic rename.
- `container/prebuild.sh "$ENGINE" 13a05020f335` gains step `fi-assemble` (CPU, `--network none`,
  engine + overlays mounted ro) for both variants; prints `variant key tree_sha256`.

## 5. Implementation steps (mai-code-2, U2 worktree `u2/next` family stack, `Family: QFN-U2-FI-OVERLAY`)

One commit per bullet, push to `u2/wip`:
1. Port generators to `tools/flashinfer-port/` (parameterized, version-asserted, no backups).
2. Generate 0.7.5 overlays (§2) → replace `flashinfer-overlays/{vt,vtoea}/**`; add `patches/`.
3. Assembler: version constant, `manifest --write`, `--check`, marker file; regenerate `MANIFEST.json`.
4. `container/prebuild.sh` `fi-assemble` step + keyed dir (§4); `.gitignore` keeps `flashinfer-vt*/` ignored.
5. Report `docs/u2/reports/U2-A08.md`: per-file table (generator, stock/overlay/U1 hashes,
   oracle verdict), key + tree hashes, test output.

## 6. Tests

CPU (all in `13a05020f335`, `podman run --rm --network none`, no GPU):
- `test/registered/unit/tools/test_assemble_flashinfer.py` (new, pytest):
  wrong installed version → refuse; manifest `version` ≠ constant → refuse; tampered
  `wheel_sha256` → refuse; tampered overlay byte → `--check` fails; non-empty target → refuse;
  happy path twice → identical `tree_sha256` (deterministic); marker contents correct.
- Generators: re-run on stock → byte-identical to committed overlay files (idempotence = proof
  that committed bytes come from scripts); each `rep` anchor count asserted.
- Import, per variant: `PYTHONPATH=<keyed>/<variant>:python python -c "import flashinfer, flashinfer.fused_moe, flashinfer.gdn_kernels, flashinfer.jit; print(flashinfer.__version__, flashinfer.__file__)"`
  → `0.7.5.post1`, path inside keyed dir; vtoea additionally `import flashinfer._pinned_workspace`.
- `check_imports.py --root python/sglang` per variant: `failed 0`.
- Tree diff vs RECORD: only manifest paths differ/added; everything else byte-equal (missing=0).
- Old-tree guard: pointing the launcher gate at an A05/T1 0.6.17 tree → exit 2.

G1 (GPU, list only — executed in the G1 boot):
- `serve-fast.sh wa` exact profile boots with vt keyed tree; log shows `flashinfer.__file__` in keyed dir.
- SM120 cutlass fused-MoE module JIT-builds from patched `.cuh/.cu/.h` (sm_120a) into `<key>/jit`;
  second boot = cache hit (no nvcc).
- `gen_cutlass_fused_moe_sm120_module().get_library_path()` exists and loads.
- GDN WY output-only + `FLASHINFER_GDN_WY_STRIDED_QKV=1` decode finite + parity vs non-strided (C03 hook).
- 20-request smoke per G1 card; no FI warnings about version/ABI mismatch.
- (Later, D card) tactic-rows `verify_runtime` accept/reject matrix; `OEA=1` vtoea boot (LOSSY card).

## 7. Out of scope
Tactic-rows enablement/policy distribution; OEA numerics; B03 (FI #10149) — resolved separately on
the 0.7.5 source; C03 AOT cache wiring beyond `gdn_aot_cache.py` presence.

## Sign-off
Design approved for implementation by **Opus 5.5**, 2026-12-05. Escalate back only on: 3-way
conflict in an API hunk, unexplained oracle diff, or generator anchor failure on stock 0.7.5.post1.
