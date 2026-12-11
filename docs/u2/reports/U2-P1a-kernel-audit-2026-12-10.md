# U2 P1a kernel audit (2026-12-10)

## Verdict

**HOLD ports; measure the stock B54 arm first.** The local P1a source audit found no safe reason to import Hyperboost, Lesilva Wide Verify, Penny Grouped QSA, or custom low-M MoE wholesale. Several paths are already present under a different name or are excluded by the active profile. Performance must be established at the same checkpoint and 32K C1/C4 workload before one missing factor is enabled.

## Reference and live profile

- Serving candidate: engine `b54ab2ad8b6d` at `/srv/community-repos/speedy-wt/U2-u31c`.
- Current donor ref audited: `donor/flash-next-fast` at `31d982ca5e5`.
- Model: `nvidia/Qwen3.8-Flash-Next-FP4-Local` revision `b9ce18a6887e18c089fdea8509a33e63429a3300`.
- Launch qualification override: fraction `0.92`, display/runtime reserve `0`, target and draft cap `1400000`, page size `64`, custom low-M MoE `0`.
- Runtime log already proves NVFP4 target KV and FP8 draft KV, each at 1,400,000 tokens. The active boot is still compiling FlashInfer SM120 MoE before `/health` becomes available; it is inside the 3600-second boot budget.
- Historical Hyperboost C4 `710 tok/s` and C1 `>300 tok/s` remain the bar. Hyperburst `docs/updates/2026-10-27.md` identifies the exact published result as `flash-next-fast normal`, BetterBench 0.6.0, `369.9` c1 and `710.2` c4, with public token maps and stock checkpoint MTP head, `CONC=4`, screen off, 32K prefill and 101 ms c1 TTFT. The documentation says the inference path was from the 2026-10-27 release and explicitly notes that no complete raw run files for that comparison are published. A local image digest is still unavailable, so this report does not claim local reproduction.

## P1a matrix

| Factor | Source / identity | B54 / Speedy state | Active dispatch in this profile | Classification | Port decision |
|---|---|---|---|---|---|
| Lesilva/Penny Wide Verify dense FP8 | `226930aa9de`, `1e968ca96f1`; `hillclimb_wide_gemm.py`; tags `QWEN_J_WIDE_FP8LIN` / `QWEN_I_WIDE_LMHEAD` | Symbols and call sites are absent from `b54ab2ad8b6`; launcher exposes neither flag | B54 falls through to existing rowwise W8A16 for small rows or stock wider FP8/CUTLASS path | **missing for 17–128 verify rows** | Arm C candidate, but port only after B C1/C4 profile and exact tensor checks |
| Wide hyper-connection MIX2 | `226930aa9de`; `hc_mix2_triton.py` plus `hillclimb_hc_wide.py` | Symbols absent; current launcher sets `SGLANG_HC_MIX2=0`, `SGLANG_HC_MIX2_FP8=0` | inactive | **missing but off-profile** | no C1/C4 port benefit is expected while HC MIX2 is disabled |
| Fused GDN verify | B54 `qwen4_exp.py` fused verify eligibility; boot log `GDN kernel dispatcher ... verify=FlashInferGDNKernel (none-mode WY output-only)` | Present in B54 and active through FlashInfer GDN | runtime-selected verify backend, `packed_decode=False` | **present / not interchangeable with Wide Verify** | do not import a donor path merely because it is named fused verify |
| Grouped QSA scorer | upstream `49b9657aba9`, Penny `aae809debbf1`; B54 `mqa.py:912-951` | Core grouped kernel is present in B54 and is an ancestor import | guard requires page size `16` or SM107 `10.7`; qualification launch uses page size `64` and SM120 `12.0`, so grouped scorer is **not selected** | **present but inactive** | Arm D candidate. First inspect a page-64/SM120 allow patch (`0e0db602754f`) against current B54 rather than re-port the Penny kernel |
| Hyperboost current QSA decode | donor `31d982ca5e5`, `mqa.py:614-691`, `:1012-1029` | Not present in B54 under the same implementation | donor currently chooses a persistent strided-K decoder and has no active grouped-verify function equivalent to Penny's W4 scorer | **different implementation / not additive with grouped QSA** | separate candidate after the stock B baseline; do not call it "grouped QSA" |
| Custom low-M MoE | B54 `sm120_lowm_moe.cu`; donor current variants and v3/persistent dispatches | Present, but B54 launcher keeps `SGLANG_SM120_LOWM_MOE=0` and `SGLANG_SM120_MOE_V3=0` | runtime stock FlashInfer SM12x CUTLASS MoE compiled/used | **present but disabled** | no promotion: U2-31c exactness failed and persistent safety is unproven |
| FlashInfer stock MoE | current B54 overlays, `fused_moe_120_u2_vt` build | Runtime log enters the FlashInfer stock SM12x MoE build and target weights are FP4-Local | active stock path | **present / serving baseline** | retain as stock oracle; keep donor Low-M/PDL changes behind one-factor flags |
| MTP acceptance / rollback | B54 COR work, `speculative-num-steps=15`, adaptive width config; `NEXTN` | Existing stack retained, with B04 confidence/rollback CPU gate | active at verify width 16 | **present** | B/C/D runs must preserve accepted-token, rollback and sampling semantics |
| Penny 3.2.1 scale packing | `916224dea76`, `accd7dd028c`, `fb193a23832`, final selector `81385579d00` | Not present in B54. Requires the complete `sm12x_csf.py`, runner plumbing, FlashInfer source patch and startup scratch contract | not active | **missing / high compatibility cost** | Arm E only; TP1, no pdmux/overlap/cache/offload/a2a, and target exactness gates are mandatory |

## Deduplication findings

1. `226930aa9de` is not an ancestor of B54, but this is not evidence by itself that every behavior is missing. Its model-level wide FP8 insertion is absent in B54; the generic W8A16 implementation is present and already serves qualifying small-M calls.
2. `49b9657aba9` is an ancestor of B54, so Penny commit `aae809debbf1` must be compared semantically rather than blindly cherry-picked. The B54 grouped kernel has the same four-verify-row purpose, but the active page-64/SM120 profile declines it.
3. The newer Hyperboost donor does not retain that grouped implementation. It uses a different persistent strided-K QSA scorer, so enabling Penny grouped QSA on B54 and importing donor QSA persistence are separate A/B factors, not duplicate names for one patch.
4. Fused GDN verify and fused MoE finalization are distinct from Wide Verify. The boot log proves the former GDN backend selection; `SGLANG_FLASHINFER_MOE_FUSED_FINALIZE=0` proves fused MoE finalization is not part of the current baseline.
5. Donor MoE PDL edits changed low-M/custom paths substantially, but B54's stock profile disables those paths. No performance or exactness claim carries over to stock FlashInfer MoE.

## Basalt MTP + DFlash2 feasibility

Basalt does not run MTP and DFlash2 concurrently by default on a one-card Qwen4 pack; it selects `dflash2` or `mtp`. The new 0.7.2 DMTP path is cascaded: MTP proposes T1, then `DmtpDrafter` proposes T2–T7 behind it. The implementation is specific to Basalt's native CUDA/C++ pack loader and Qwen4-35B-A3B model contract:

- `include/basalt/models/qwen4exp/decode/dmtp.hpp`
- `src/models/qwen4exp/decode/dmtp.cpp`
- `include/basalt/models/qwen4exp/decode/mtp.hpp`
- `src/models/qwen4exp/decode/mtp/{draft,forward,graphs,head}.cpp`
- `docs/changelog/0.7.2.md`

`DmtpConfig` hard-rejects models other than Qwen4-35B-A3B, uses target tap states, conditioner hidden state `h_mtp`, a full native pack section, its own CUDA graphs, K/V rings and head binding. Flash-Next's SGLang `NEXTN` worker has no corresponding loader/graph interface in this audit. There is also no evidence of an `incoai/Qwen3.8-Flash-Next-DFlash2` checkpoint revision, so a small reversible prototype is not presently justified. **P3 decision: STOP; do not port or fabricate weights.** A future feasibility task requires a published compatible Flash-Next drafter checkpoint plus an SGLang scheduler and recurrent rollback interface design.

## Penny 3.2.1 scale-packing feasibility

The chain is complete and lossless in Penny's own design: 4-bit range/window codes plus literal E4M3 outliers, gate/up tile ordering, exact down ordering, bit-exact expansion, release of prepared copies before KV sizing, and startup-only shared scratch. However, the implementation is tightly coupled to Penny's packaged FlashInfer patch (`w_scale_csf`, `blob`, `desc`, `capture`, `parts`) and its TP1 launch contract. B54's stock FlashInfer source must be proven to expose the same entry points before any loader flag is connected. Packing therefore remains a separate Arm E/memory profile, not part of the baseline or a Wide Verify patch.

## A/B sequence and next proof

1. Finish B54 readiness and one inference probe; record effective `/proc` argv, NVFP4 KV, loaded module digests and health.
2. Arm A is the documented 2026-10-27 `flash-next-fast normal` public-components configuration: public token maps, stock MTP head, `CONC=4`, screen off and `369.9`/`710.2` c1/c4 BetterBench. Reproduce locally if a matching immutable image/cache can be recovered; otherwise keep the published values as the primary reference and label the Speedy comparison as non-identical-arm evidence.
3. Arm B: measure unchanged B54 C1/C4 warm at 32K, three repeats, same prompt/seed/output and no parallel GPU work.
4. Arm C: port only the wide 17–128 FP8 lines after stock profile analysis, with stock fallback and rowwise exact fixtures. Skip if C4 stays within the 1–16 W8A16 band.
5. Arm D: independently test page-64/SM120 grouped QSA only after C is stable. Verify graph capture, 4-row dispatch and decode selection. Skip Penny's full kernel if `0e0db602754f`-equivalent dispatch is enough to activate the already-present implementation.
6. Arm E: only after C/D exactness and performance, install Penny's paired loader/runner/FlashInfer compressed-scale stack behind one startup flag.

## Basalt P3 re-verification (2026-12-11, independent read-only pass)

A second independent analysis confirmed the STOP verdict with source-level evidence:

- Basalt "combo" is load-time `--drafter auto|dflash2|mtp` preference, not a runtime hybrid (`/srv/community-repos/basalt-ada` `src/models/qwen4exp/flags.cpp:62-68`, `load/qfn_run.cpp:33-52`); the two drafters are mutually exclusive at start, and Basalt itself ships Flash-Next MTP-only (`docs/models/qwen38-flash-next.md`).
- U2-u31c has no combo symbol: `DFLASH` and `FROZEN_KV_MTP` are exclusive algorithm enums with independent workers (`spec_info.py:45-58`, `dflash_worker_v2.py`, `frozen_kv_mtp_worker_v2.py`). The DFlash2 runtime (KV ring, tap capture, accepted-prefix commit, mamba commit) and target aux-hidden taps (`qwen4_exp.py:3123-3229`) are present and generic.
- Binding blocker is the checkpoint: local DFlash2 drafts (`Qwen4-35B-A3B-Dflash2`, `fc [2048, 5×2048]`, taps [19,23,27,31,35]) are hard-wired to hidden-2048 Qwen4-35B-A3B; Flash-Next is hidden-2560/48L and has no DFlash2 drafter locally. Historical measurement: DFlash2 C1 0.883×, keep-off (`docs/perf-2026-11-21/08-INTEGRATION-ROADMAP.md:44`).
- If a compatible Flash-Next DFlash2 checkpoint ever appears, a flag-gated trial is `--speculative-algorithm DFLASH --speculative-draft-model-path <ckpt>` (2–4 days); a true runtime MTP+DFlash2 combo is ~1–2 weeks of worker work with no measured payoff today.

P3 remains **STOP**; no files touched, no GPU work.

## Current blocker (updated 2026-12-11, post-qualification)

Resolved for the smoke gate: the Arm B engine now runs `c883073484e8` (in-place PLE SiLU) and passed the isolated 32K smoke. The fail-closed warm C1/C4 ×3 qualification **passed at 1.04M** (144/144 per level; C1 agg med 240.5, C4 agg med 455.7 — below the 300/710 bar). The U2-36 cap re-raise is the current exclusive GPU window: 1.08M and 1.12M smoke-gates passed; 1.16M booting, then 1.18M. No agent traffic and no engine switches during the ladder; the largest smoke-passing cap receives the same fail-closed C1/C4 ×3 before Arm C/D/E ports resume. See `docs/u2/reports/U2-36-memory-ledger-2026-12-11.md` §6.
