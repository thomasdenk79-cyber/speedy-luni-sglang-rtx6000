# U2-A08 preflight — FlashInfer nightly contract (read-only, no code, no GPU)

- Executor/model: subagent, `local/qwen3.8` (OpenCode), 2026-12-05.
- Scope: tasks A08/A02 card text, image lock, REF `tools/assemble_flashinfer.py` +
  `flashinfer-overlays/MANIFEST.json` vs the FlashInfer installed in image `13a05020f335`
  (`localhost/speedy-nightly-base:47c790c8`). CPU `podman run --network none` only. No commits.
- Contents: 1 image facts · 2 REF toolchain and its exact failure · 3 per-file verdicts ·
  4 why U1 ran anyway · 5 Opus decision list (assembler redesign, artifact key) ·
  6 commands/verification · 7 GPU-pending for G1 · 8 open questions.

## 1. Image facts (verified in-container, `13a05020f335`)

| Item | Value |
|---|---|
| dist | `flashinfer-python==0.7.5.post1`, dist-info at `/opt/speedy/venv/lib/python3.12/site-packages/flashinfer_python-0.7.5.post1.dist-info` |
| build meta | `__version__=0.7.5.post1`, `__git_commit__=61f84d72101563f78f51598dc4d9d82c24197055` |
| RECORD | 17,607 files under `flashinfer/` (with SHA-256 + size, urlsafe-b64) |
| lock | `container/lock-nightly.txt`: `flashinfer-python==0.7.5.post1`, torch 2.14.1, triton 3.8.0 (base nightly `base-20261203`) |
| old base | `localhost/speedy-sglang-base:latest` = `3a2902d67e7d` has FlashInfer **0.6.17** — the era the pinned tooling targets; A05/T1 control boots there (explains the G2 "A05 image differs" label) |

## 2. REF toolchain and the exact incompatibility

REF = `u1/merge-20261205` @ `0bacb363cf5` (repo `/srv/community-repos/speedy-sglang`).

- `tools/assemble_flashinfer.py`: hard `VERSION = "0.6.17"`; gates in order:
  1. `installed_distribution()`: refuses unless the *installed* `flashinfer-python`
     dist version == 0.6.17 → in `13a05020f335` it fails immediately with
     `flashinfer-python version must be 0.6.17, found 0.7.5.post1` (exit 1).
  2. `read_manifest()`: `MANIFEST.json "version": "0.6.17"` must match the constant → second refusal.
  3. manifest/RECORD cross-check: every `wheel_sha256` must equal the installed RECORD hash →
     would refuse on **all** 11 (vt) / 13 (vtoea) entries: verified that not one of the
     0.6.17 wheel hashes matches the 0.7.5.post1 RECORD hash (all-differ, §6 table).
  4. content gate: overlay files carry 0.6.17-era sources; if gates 1–3 were "loosened" and this
     content were assembled onto 0.7.5, it would graft stale 0.6.17 `fused_moe/core.py`,
     `jit/core.py`, `jit/fused_moe.py`, cutlass `.cuh/.cu/.h` and GDN files over 0.7.5 stock
     (APIs drifted) — the U1 live trees prove the working content is *different* (§3).
- `serve-fast.sh` (line 16): **exit 2** unless `$REPO/flashinfer-vt/flashinfer` and
  `$REPO/flashinfer-vtoea/flashinfer` both exist; it does *not* run the assembler.
  `PYTHONPATH="$REPO/flashinfer-vt:$REPO/python"` shadows the venv FlashInfer; with `OEA=1`
  (hyperpro) `flashinfer-vtoea` is substituted. So the whole contract is "directory exists" —
  no version or hash check at boot.
- U2 worktree `/srv/community-repos/speedy-wt/U2`: **no** `flashinfer-*` trees, **no**
  `flashinfer-overlays/`, no assembler, no port scripts. A U2 boot through the REF launcher chain
  dies at the directory gate; a U2 boot that borrows the A05/T1 trees (0.6.17 `_build_meta.py`)
  onto this image would shadow a 0.7.5 wheel with 0.6.17 Python — ABI-mixing, refused by card A08
  ("do not borrow ignored trees") and by the family gate.

## 3. Per-file verdict (stock 0.7.5 vs REF overlay vs U1 live tree)

Method: REF overlay files extracted from `0bacb363cf5`, hashed; stock hashes taken from the
image's own RECORD; U1 trees hashed in-place (`/srv/community-repos/speedy-wt/U1/flashinfer-vt|vtoea`).
12 of 13 modified REF overlay files hash-differ from the U1 live trees; only
`vt/fused_moe/tactic_rows_policy.py` and `vtoea/_pinned_workspace.py` are byte-identical
helper files. **No modified overlay file is stock-equivalent** (stock ≠ REF and stock ≠ U1-live
in every case) — every one carries a real patch delta.

| variant / path | stock 0.7.5 | REF 0.6.17-era overlay | U1 live (0.7.5-adapted) | preflight verdict |
|---|---|---|---|---|
| vt+vtoea `data/csrc/fused_moe/cutlass_backend/cutlass_fused_moe_kernels.cuh` | 12d66a1e… | vt 1920458c… / vtoea 9077805… | bce686b9… / 72b253b8… | required port (A3 ForExpert refactor, H40 S2, fused-routing prologue) |
| vt+vtoea `.../flashinfer_cutlass_fused_moe_binding.cu` | 60726759… | dfd4a9d2… / f8c1f937… | 2056941d… / f100e823… | required port (OEA input checks, vt_lens plumbing) |
| vt+vtoea `.../cutlass_kernels/include/moe_kernels.h` | 1a993e3b… | f39228a7… / 6ea1fc21… | 1035b636… / 7d995ef9… | required port (paired header) |
| vt+vtoea `fused_moe/core.py` | c1170d47… | 53c5a2b6… / 24239543… | 72e6bf6f… / b78ea651… | required port (tactic-rows verify_runtime, mutates_args, vt_lens/oea kwargs) |
| vt `fused_moe/tactic_rows_policy.py` | ABSENT | 93bd1d13… | 93bd1d13… (=REF) | required add (digest-pinned N policy, pure add) |
| vt+vtoea `gdn_kernels/delta_rule_dsl/custom_compile_cache.py` | 5efa2006… | 30e78c5e… (both) | 916c0dcb… (both) | required port (custom CuTe-DSL compile cache) |
| vt+vtoea `gdn_kernels/gdn_aot_cache.py` | ABSENT | 5cda2fef… (both) | 9c81a0fc… (both) | required add (C03 GDN WY AOT depends on it) |
| vt+vtoea `gdn_kernels/gdn_decode_bf16_state.py` | 81b2ce5e… | 56929560… (both) | 8070928c… (both) | required port |
| vt+vtoea `gdn_kernels/gdn_decode_bf16_wy_output_only.py` | bb8a676e… | 92aed98b… (both) | b84f1a0f… (both) | required port (feeds `FLASHINFER_GDN_WY_STRIDED_QKV`, C03) |
| vt+vtoea `jit/core.py` | 52e45cf2… | 67111915… (both) | 605c6f07… (both) | required port (prebuilt-library load path used by tactic-rows) |
| vt+vtoea `jit/fused_moe.py` | 6923f4f8… | 7b29e2c0… / 97d022e6… | 3ffc3685… / c9f9ddea… | required port (`get_library_path` contract) |
| vtoea `_pinned_workspace.py` | ABSENT | 81869a3a… | 81869a3a… (=REF) | required add (OEA only → LOSSY opt-in scope) |
| vtoea `decode.py` | a5d973bf… | 2a7134ec… | 41d0f153… | Opus: only needed for OEA/hyperpro; exact profile is `OEA=0` |
| vtoea `prefill.py` | 6106a841… | 44530f0e… | 83d462b6… | Opus: same OEA scoping question |

"Added" files do **not** exist in stock 0.7.5 (`tactic_rows_policy.py`, `gdn_aot_cache.py`,
`_pinned_workspace.py` are MISSING in RECORD) — the `wheel_sha256: "added"` semantics carry over.

## 4. Why U1 ran on this image (the card's open fact — answered)

U1 never ran the pinned assembler against the nightly image:

1. Commit `5638d618f1e` ("U1: runtime fixes so HyperBoost wa profile boots on new upstream",
   2026-12-04) added **`tools/flashinfer-0.7.5-port/`**: anchor-asserted rewriter scripts
   (`core.py`, `binding.py`, `cuh.py`) that transform *stock 0.7.5.post1 wheel files* into the
   patched overlay content, donor diffs `cuh_vt.diff`/`cuh_vtoea.diff`/`vt2vtoea.diff`,
   `imports.json`+`check_imports.py` (import-surface check against `python/sglang` consumers),
   and nvcc `compile.sh`/`compile_binding.sh` (hardcoded `/fi`, `/ws`, `/port`, sm_120a).
   The `*_patched_backup` files in that commit are diagnostic (DROP per §2 dispositions).
2. The trees were (re)generated **inside this image** (nvcc lines reference
   `/ws/.cache/flashinfer/0.7.5.post1/120a/...`, uv python 3.12.3, tvm_ffi from the venv),
   then written to the gitignored worktree dirs. Verified: U1 `flashinfer-vt` = 17,609 files,
   `flashinfer-vtoea` = 17,609 files; relative to the image's RECORD, **every file except the
   9 (vt) / 11 (vtoea) modified + 2 added overlay files is byte-identical to the installed wheel**
   (missing=0, no other modifications). Build identity to `13a05020f335` is proven.
3. `serve-fast.sh` only checks the two directories exist (mtime 12-04 09:13 matches the port run);
   the committed `tools/assemble_flashinfer.py` + 0.6.17 `MANIFEST.json` are **stale carry-overs**
   from the old 0.6.17 base image era (cf. `container/E3-overlay.md`: the 4971-file donor reference
   `orapg-lab-backup/.../sglang-rtxpro6000/flashinfer-vt` is 0.6.17 — it matched the f9bf31ad1a73
   cache 0-changed under the *old* base image).
4. Hazard found: the old worktrees (`A05`, `T1-*`, `V3`) still carry 0.6.17 `_build_meta.py` trees.
   Booting any of them on `13a05020f335` would shadow the 0.7.5 wheel with 0.6.17 Python silently.
   Trees are per-image artifacts and must never cross an image lock change.

## 5. Opus decisions needed (card A08 says "Opus designs")

**D1 — overlay content truth.** No file is stock-equivalent; there is no "stock already has it"
outcome, only *required* vs *port-delta* vs *scope-cut*. Proposed card stance:
vt set (11 files) = required for the exact profile (`SGLANG_TACTIC_ROWS` off ⇒ the policy module is
imported but inert; the cutlass/GDN patches stay); vtoea extra set (`decode.py`, `prefill.py`,
`_pinned_workspace.py`) = OEA/hyperpro-only ⇒ scope to the later LOSSY opt-in card, but the
launcher gate still requires the *directory* `flashinfer-vtoea/flashinfer` to exist — either keep a
vtoea tree identical to vt + 3 OEA files, or change the launcher check (preferred: keep both trees,
vtoea byte-identical to stock where OEA=0, so the boot gate passes and exact profile never imports
the OEA patches). `vt2vtoea.diff` already describes exactly this delta.

**D2 — assembler redesign.** Keep the mechanism (RECORD-driven stock copy + overlay substitution +
tree hash + non-empty-target refusal — it is good); replace the pins:
`VERSION` becomes a per-contract constant `0.7.5.post1`; the manifest is **regenerated from the
installed RECORD** (do not loosen: version check stays, all `wheel_sha256` re-hashed against
`13a05020f335`). The committed `flashinfer-overlays/**` must be the **0.7.5-adapted content**,
i.e. the output of `tools/flashinfer-0.7.5-port` re-run cleanly (the scripts' `assert count`
anchors are the ABI proof); the old 0.6.17 overlay files are replaced, not merged. Decisions to
make explicitly: (a) commit generated 0.7.5 overlay files + new MANIFEST as the reviewable landing
(assembler re-verifies), keeping the port scripts as the regeneration path; (b) parameterize the
hardcoded paths (`/srv/community-repos/speedy-wt/U1/...`, `/fi`, `/ws`, `/port`,
`/tmp/opencode/fi/port`) and drop `*_patched_backup` (diagnostic-commit gate rejects them);
(c) bind the port scripts to a version-gated invocation so nobody can assemble against a wrong wheel.

**D3 — prebuild artifact key.** `tactic_rows_policy.verify_runtime` already pins
`{sm=(12,0), device_name, torch_version, cuda_version, sha256(core.py, tactic_rows_policy.py,
srt flashinfer_cutlass.py), library_sha256}` + `FLASHINFER_DISABLE_JIT=1` + workspace/library inside
a `.cache` root; policy approval comes via `SGLANG_TACTIC_ROWS_APPROVED_SHA256` (serve-fast
*unsets* it, and `SGLANG_TACTIC_ROWS=0` default). The A08 card wants artifacts keyed
**image ID + overlay hash + SM**: recommend the key be
`(image_id 13a05020f335, variant ∈ {vt,vtoea}, tree_sha256, sm=sm_120a, device_name,
torch 2.14.1, cuda 13.0.x)` with the built `.so` + policy JSON stored under
`/srv/llm-cache/speedy/u2/<engine-sha>/flashinfer/<key>/…` and produced by an extended
`container/prebuild.sh "$ENGINE" 13a05020f335` (today it only builds Rust extensions under
`/srv/llm-cache/speedy/<sha>/cargo-target` — no FI artifact step exists yet). Open design point:
who feeds the approved policy JSON and the approved-sha env once tactic-rows is re-enabled (D-card).

**D4 — delta-map dispositions (feeds A02 families-u2.tsv, FI-OVERLAY family `QFN-U2-FI-OVERLAY`).**
`tools/assemble_flashinfer.py`, `tools/flashinfer-0.7.5-port/{binding,core,cuh,imports,check_imports}.py`,
`compile*.sh`, `*.diff` → **PORT** into U2 (parameterized, no backups);
`flashinfer-overlays/**` → regenerate for 0.7.5.post1 (**PORT**, hash-verified), never COPY from the
ignored trees (A08 rule); `cuh_*_patched_backup` → **DROP**;
launcher chain (`serve-fast.sh` FI gate lines 16–19, 113–117, 340, 383) belongs to LAUNCHER unit
(C01/A10) but its tree-existence gate must be A08-aware (fail with the assembler hint, never silent).

## 6. Verification record (CPU, `--network none`, read-only mounts)

```bash
podman run --rm --network none 13a05020f335 /opt/speedy/venv/bin/python - <<'EOF'  # dist, RECORD hashes
import importlib.metadata as md, csv, io; d = md.distribution("flashinfer-python")
# → VERSION 0.7.5.post1, RECORD_FILES 17607, target paths: 11 present, 3 MISSING (tactic_rows_policy,
#   gdn_aot_cache, _pinned_workspace), decode/prefill/jit/gdn present
EOF
podman run --rm --network none -v /srv/community-repos/speedy-wt/U1:/mnt/u1:ro -v /tmp/opencode/a08:/mnt/a08:ro 13a05020f335 \
  /opt/speedy/venv/bin/python -  # hashed U1 trees vs image RECORD: vt 9 modified + 2 added, vtoea 11 modified
                                 # + 2 added, missing=0, all other files byte-equal to wheel
```
REF inputs: `git archive 0bacb363cf5 flashinfer-overlays tools/assemble_flashinfer.py` →
`/tmp/opencode/a08/ref/` (transient analysis dir only; nothing of value lives there — this report is
the record). Old base check: `3a2902d67e7d` → `flashinfer 0.6.17`.

## 7. GPU-pending (for G1, list not execute)

- Boot `serve-fast.sh wa` exact profile (A10 env) with regenerated vt tree; `SGLANG_TACTIC_ROWS=0`.
- `check_imports.py` equivalent: `import flashinfer.fused_moe`, `.gdn_kernels`, `._pinned_workspace`,
  `.jit` attribute parity against `imports.json`.
- SM120 cutlass fused-MoE sm120 module builds/JITs from the patched `.cuh/.cu/.h` (nvcc, sm_120a);
  `gen_cutlass_fused_moe_sm120_module().get_library_path()` contract with patched `jit/fused_moe.py`.
- GDN WY output-only + `FLASHINFER_GDN_WY_STRIDED_QKV=1` decode parity (ties into C03 AOT cache).
- With tactic-rows opt-in (D card later): `verify_runtime` accept/reject matrix (wrong device, wrong
  torch, tampered library, capture-time init).

## 8. Open questions (not guessed)

1. Are `decode.py`/`prefill.py` (vtoea-only) provably OEA-scoped, so U2's exact profile can keep
   them out of the vt tree and defer the content port to the LOSSY card? (`vt2vtoea.diff` suggests
   yes; needs a hunk read by Opus.)
2. Should the 0.7.5-adapted overlay **content** be committed as-is from the U1 live trees (then
   re-hashed and re-anchored by the port scripts), or must the port scripts be re-run to regenerate
   it and the live trees only serve as the comparison oracle? (A08 says do not borrow ignored trees;
   recommend scripts-as-source, live trees as oracle, committed files as the landing.)
3. Artifact ownership: `container/prebuild.sh` extension vs a dedicated `container/prebuild-flashinfer.sh`
   (the nvcc step needs the GPU container; the hash/assemble step is CPU — A08 wording implies one
   keyed pipeline).
4. Which `SGLANG_TACTIC_ROWS_APPROVED_SHA256`/policy-JSON distribution model Opus wants once the
   route re-enables (currently the launcher deliberately unsets it).
