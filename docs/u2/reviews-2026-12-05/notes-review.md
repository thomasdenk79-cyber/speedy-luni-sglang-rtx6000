# Notes/plans repo review — 2026-12-05 (read-only)

Repos: main tree `/srv/community-repos/speedy-luni-sglang-rtx6000` (HEAD `4ca310f`), handover worktree `speedy-wt/handover` (`wip/handover-20261205`, HEAD `e6ac992`, clean).
Owner decision used as yardstick: **T1 (A05 `071fe46` → `t1/next`) is the only runtime base**; v3/Penny/upstream/FI/Triton/Lesilva = idea mines; keep NVFP4-KV + own NVFP4 kernels; HiCache/NIXL only after device-only speed+stability.

## 1. Planning docs

| Doc | Where | Date | Decides | Status under owner decision |
|---|---|---|---|---|
| docs/architecture-2026-12.md | main | 12-03 | "binding" architecture, T2 upstream-nightly route, datacenter ckpt in §2/4 | **Superseded** (handover marks it deprecated as production route); internal ckpt contradiction (datacenter vs FP4-Local, astra-review) |
| docs/plan-2026-12-p16-rebuild.md | main | 12-02 | P16 rebuild phases, executor = mai-code-2-flash | Historical; phases done/obsolete |
| docs/agent-taskpack-2026-12.md | main | 12-02 | Lanes H/M/E for executors | Stale; points to deprecated architecture |
| docs/hb-family-map.md | main | 12-03 | HB donor families + T2 port order | Useful idea map; T2 port order obsolete |
| docs/PATCHES.md | main | 11-19 | generated patch register | Stale (generated 11-19, predates families.yaml) |
| patches/families.yaml | main | 12-04 | QFN family register (gate input) | Valid gate; families keyed to U1/T2/v3 need T1 re-keying |
| reviews-2026-12-04/astra-review.md | main | 12-04 | **Keep T2, HOLD-REWORK U1**, R01 = budget reconciliation | Base verdict contradicted (T2 → T1); technical findings still valid |
| reviews-2026-12-04/review-u1.md | main | 12-04 | U1 HOLD-REWORK, not PR-form | Valid (U1 = idea source) |
| reviews-2026-12-04/judge-findings.md | main | 12-04 | J1 SM120 MoE never measured (mislabelled runs); J2 `10b8195` regression | Valid; drives bench flags below |
| reviews-2026-12-04/dropped-ideas.md | main | 12-04 | Negative ≠ drop; HOLD list | Valid, good mining list |
| reviews-2026-12-04/upstream-research.md | main | 12-04 | Ranked upstream PRs (FI #10402, SGL #55420/#55385 …) | Valid idea list (partly corrected by upstream-gap-v3) |
| docs/plan-v3-2026-12.md | handover only | 12-04 | **Engine base = donor v3 `6398fe0`**, run-v3.sh, HiCache L2/L3/NIXL in plan | **Contradicted** by plan-t1-next/strategy (12-05) |
| docs/concept-v3-detail.md | handover only | 12-04 | F-V3-* family contracts | Base part superseded; contracts (exactness classes, identity, fail-closed) reusable |
| tasks/v3-tasklist.md | handover only | 12-04 | V01–V24 order; says "do not use main tree"; V IDs collide with T IDs in gen_tasks | Superseded as order; gate tickets V01–V06 still relevant |
| reviews-2026-12-05/astra-v3-review.md | handover | 12-04 | GO-WITH-CHANGES for donor route; protect `speedy/v3`; HiCache after device-only | Base verdict superseded; gate fixes (protect measured ref, finish_done verifies engine remote) still open |
| reviews-2026-12-05/upstream-gap-v3.md | handover | 12-04 | v3 upstream base 2026-08-27, FI 0.6.17; gap table | Valid idea list (FI #10113/#10149/#10373 apply to T1 too) |
| reviews-2026-12-05/tommy-fork-comparison.txt | handover | 12-05 | German web summary (Penny 3.2, HyperPro claims) | Unverified, non-evidence |
| docs/handover-2026-12-05.md | handover | 12-05 (early) | "Production plan = plan-v3", run-v3.sh; later line 84 "v3 is idea source, not a base" | **Internally inconsistent** (State table still v3-as-base) |
| docs/plan-t1-next-2026-12-05.md | handover | 12-05 | T1 base, order speed → exact patches → HiCache+NIXL; U1/rc2/v3 not bases | **Current** |
| docs/strategy-t1-next-2026-12-05.md | handover | 12-05 | T1 only base; mining policy; paused WIP; no pure-v3 bench | **Current, binding** |
| docs/profile-t1-2026-12-05.md | handover | 12-05 | Static trace analysis C1/C8, ranked exact levers | Current; note it reads config of `Qwen3.8-Flash-Next-NVFP4` not FP4-Local (verify same geometry) |

Explicit contradictions:
- **Base:** architecture (T2) → astra-review (keep T2) → plan-v3/concept/v3-tasklist/handover State (v3 donor) → plan-t1-next/strategy (T1 only). Last wins; none of the older docs carry a "superseded" banner.
- **U1:** HOLD-REWORK (review-u1, astra, plan-t1-next) — consistent, not dropped; but plan.yaml T130/T133/T134 still schedule U1 work as mainline.
- **HiCache order:** plan-v3 puts L2/L3/NIXL inside the v3 plan (after device-only LKG); plan.yaml T080 (P7) after RC1; plan-t1-next/strategy: strictly after device-only speed+stability. Consistent in order, but v3 HiCache tickets V12/V13/V21/V24 are moot; WIP `t1/hicache-nvfp4` paused.
- **Launcher:** handover/plan-v3 = run-v3.sh (not present in main tree; astra notes it was untracked); T1 = container/run-fast.sh.
- **"Exact" reference:** handover says T1 never exact (PRUNE_TAU 0.08); ref-t1-exact run still used 0.08 (see §5).
- Handover docs live only on `wip/handover-20261205`, not on main → main tree readers still see architecture-2026-12 as "binding".

## 2. tasks/plan.yaml

Counts: todo 46, **no status 34**, done 15, blocked 8, hold-rework 6, work 1 (110 total). No `awaiting_review` currently.

| Task(s) | Status | Still relevant? |
|---|---|---|
| T130 freeze identities, split U1 into families | todo | Partly: identity freeze yes; U1 split only as idea mining |
| T131 T1 boot fix + T028/T022 profile | todo | **Yes, core** (profile doc partially delivers it) |
| T132 R01 mem accounting (QFN-R01-MEMACCT) | todo | Yes (T1 KV capacity) |
| T133 wide-M dense (QFN-U1-DENSE-WIDE) | todo | Re-scope to T1 or idea-only |
| T134 SM120 MoE SwiGLU qualification | todo | Yes as T1 A/B vs v3 LOWM MoE |
| T135 hybrid state F03/F04/F09 | todo | Yes if re-keyed to T1 |
| T136 revive F04 MTP stack | todo | Yes (speed, exact trims) |
| T028 profile / T022 ledger / T016 T1 reference | blocked/none | Yes — superseded by T131 + today's refs; close/merge |
| T034 accuracy harness v2, T011 launch profiles | blocked | Yes (exactness gate needs it) |
| T030 T2 base worktree (`work`) | work | **No** (T2 not a base) → park; stale claim |
| T031/T032/T040–T056 (T2 F01–F16) | none | Not as T2; families F03/F04/F06/F07/F09/F10/F13 are valid idea families for T1 — re-key |
| T060–T062 RC1, T090 RC2 | none | Re-define on t1/next |
| T070 native NVFP4 + own kernels | none | **Yes** (owner) |
| T080 HiCache, last | none | Yes, last |
| T012–T015 MTP/h4/A24 on donor | none | Idea-level; donor-branch targeting obsolete |
| T097–T101 patch watch | blocked | Mostly no (H200/ROCm/miles); T100/T099 swap-AB revert pair = idea only |
| T102–T129, T137–T153 patch watch | todo | Triage: relevant = T104 (SM120 FA4 verify), T107, T114, T117/T138 (FI bump), T118 Cake, T121 Penny, T122/T127/T128/T129 (FI SM120 NVFP4/GDN), T124/T125 (SM12x NVFP4 MoE), T144/T145 (NVFP4 KV QSA), T150, T153; rest (SM90/SM100/ROCm/miles/CI/style: T105, T110, T113, T115, T116, T119, T120, T143, T146, T149, T151, T152) → park |
| T106/T108 GDN SM100 default | hold-rework | Low (SM100) |

Gap: 34 tasks without `status` field — dispatcher behaviour undefined; no tasks yet for plan-t1-next candidate rows (Penny32 grp, qfuse, mxfp8-smallm, wide-verify, hc-exact).

## 3. Main tree dirty state (not touched)

- Staged (index): `D tasks/reports/task_008{,.review}.md, task_099.md, task_100.md` — files still exist on disk → this is a `git rm --cached` (untrack) not deletion; plus staged M of task_099/100/106/108/115/116/119/120, tasks/README.md, patch-watch/2026-12-03.md. Pattern = patch-watch/dispatcher reconciliation (commits 4f87358/6864c7f/63ccf57 "T100 report provenance") or a run using the shared index instead of a private one.
- Unstaged M: plan.yaml, many task_*.md, reports 007/096-098, acc_eval.py (+742 lines), acc-run.sh, ACCURACY.md, container/run.sh, README → probably accuracy-harness (T034) work + dispatcher status writes.
- Untracked: dozens of bench/runs (12-03..12-05), bench/profiles/*, bench/T2-STOCK-P16.md — **all benchmark evidence of 12-04/05 is uncommitted**.
- Risk: any peer's bare `git commit` lands the staged untrack of reports (evidence loss from history); `git checkout/clean` would destroy acc_eval.py work and all run evidence; plan.yaml edits may conflict with `4ca310f` T130–T136.
- Should happen: owner/agent that staged it identifies itself via `log/actions.log`; diff each against `origin/main`; commit bench/runs evidence + acc tooling from a private index on a wip/* branch; decide explicitly whether reports 008/099/100 are moved (not just untracked); unstage otherwise. Nothing changed here.

## 4. Gates / tools

| Tool | Works | Gaps |
|---|---|---|
| tools/dispatch.py | review-before-done, `awaiting_review`, reviewer upgrade | finish_done merge/push verifies notes `main`, not engine remote (astra-v3 #3); V-IDs collide with T-IDs in gen_tasks; 34 status-less tasks |
| tools/bench-run.sh | `--expect-sha` identity, refuses reused run root, writes identity/podman provenance | Prepends `DATE-` to label → labels containing a date give `2026-12-05-2026-12-05-…` (two such dirs, one empty); killed runs leave dirs without summary/identity (mxfp8, chunked-wide); env-only knobs (PRUNE_TAU) not part of label/qualification check |
| scripts/family_gate.py | DROP/HOLD/ACCEPT rules, tests | families keyed to U1/T2/v3; need T1 entries |
| scripts/engine-pre-push | guards speedy/next, speedy/main (handover: also v3*) | `t1/next` and `t1/f-*` branches **not protected** — current integration ref ungated |
| scripts/pushguard | core refs + LKG tags, log | hook not in clones; re-arm needed per worktree clone |
| container/run-fast.sh | T1 launcher | Does not prepare git-ignored artifacts (flashinfer-vt overlay, rust_extensions `_*.so`) in fresh worktrees → T1-next/T1-penny32 boot fragility (T131 "boot fix"); only prebuild.sh checks `.so` presence |
| serve-fast.sh (engine A05) | | line 273 default `SGLANG_MOE_PRUNE_SINGLETON_TAU=${PRUNE_TAU:-0.08}` → "normal/exact" is **not exact** unless `PRUNE_TAU=0` set explicitly |
| container/run-v3.sh | — | not in main tree (handover branch only) |
| container/prebuild.sh | lists rust .so | check-only, no build |
| admin key | — | handling not visible in run-fast.sh; ensure key comes from credentials.env, never logged in wrapper.env/provenance (check bench wrapper.env before committing runs) |

## 5. Benchmark evidence (12-04 / 12-05), aggregate tok/s, 48 req/level, FP4-Local

| Run | Engine SHA | C1 | C4 | C8 | Flag |
|---|---|---|---|---|---|
| 12-04-guard-retest | mock-engine | 230.6 | – | – | mock, not evidence |
| 12-04-hb-baseline-c1-c4-graph124 | (no SHA) | – | – | – | identity incomplete |
| 12-04-hb-c1-c4-{cutedsl,expandable,lazy64,native-draft,sm120-grid1/kunit16/noop/repeat/swiglu/workspace} | 96024f9 | 160–163 | 407–418 | – | T2 C1–C4 only; all ≈ noise; "sm120-*" share SHA → knob runs, not kernel identity |
| 12-04-hb-c1-c4-{graph124,skiplock} | 96024f9 | 150 | 390–393 | – | slower variants |
| 12-04-hb-c1-c4-sm120-nstg5 | 96024f9 | 0 | 0 | – | failed |
| 12-04-hb-ref-a05-c1-c8 | 071fe46 | 298.0 | 614.4 | 750.8 | T1 prod cfg (PRUNE 0.08); older/lower than 12-05 ref |
| 12-04-u1-sm120-c1-c8 / -repeat / -nstg5 | dab27e4 | 326–330 | 695–701 | 815–827 | **Mislabelled** (J1: no SM120 kernel at that SHA) |
| 12-04-u1-gdn-nvfp4-c1-c8 / -repeat | dab27e4 | 328–332 | 680–695 | 822 | U1 (HOLD) |
| 12-04-u1-hb-c1-c8 | 5638d61 | 0 | 0 | 0 | failed |
| 12-04-u1-hb2-c1-c8 | bcb8608 | 314.1 | 604.8 | 812.9 | U1 |
| 12-04-u1-hc-{fused,fused-repeat} | 090dc4e | 315–318 | 680 | 819–832 | U1 |
| 12-04-u1-hc-{combine-fused,full-fused,full-fused-repeat2} | 36e6a81 | 312–320 | 680–686 | 831–842 | U1; full-fused-repeat = 0 (failed) |
| 12-04-u1-sm120-real-c1-c8 | dddafd3 | 0 | 0 | 0 | only real SM120 run, OOM |
| 12-04-u1-sm120-real-repeat, *-quality-* | – | – | – | – | no identity/summary (quality runs separate format) |
| 12-05-2026-12-05-ref-t1-prodcfg-c1-c8 | 071fe46 | 309.0 | 662.7 | 815.3 | qualified; double-date label; T1 prod (PRUNE 0.08, GDN NVFP4) |
| 12-05-ref-t1-exact-c1-c8 | 071fe46 | 308.0 | 666.9 | 805.6 | **Mislabelled "exact"**: PRUNE_TAU still 0.08 via serve-fast default → effectively a prod-cfg repeat |
| 12-05-2026-12-05-ref-t1-exact-c1-c8 | – | – | – | – | empty dir (aborted double-date attempt) |
| 12-05-ab-penny32-grp-c1-c8 | 8230dfb (t1/f-penny32-qsa, clean) | 312.4 | 673.6 | 808.2 | qualified; vs ref = noise-level (+1%/+1%/−1%); needs ABBA; baseline not exact |
| 12-05-ab-qfuse-tc12-c1-c8 | 35214f1 | 307.6 | 655.1 | 806.5 | qualified; neutral/slightly negative → HOLD-REWORK, not drop |
| 12-05-ab-mxfp8-smallm-c1-c8-b1 | – | – | – | – | killed; no summary/identity — unusable |
| 12-05-u1-sm120-chunked-wide-c1-c8 | – | – | – | – | empty |
| 12-05-u1-sm120-chunked-wide-r1-c1-c8 | 54268da | 0 | 0 | 0 | failed (qualification unknown) |

Comparability: 12-04 hb-* (T2, C1–C4) vs u1/T1 C1–C8 not comparable; no true exact T1 reference exists yet — all 12-05 A/Bs ride on PRUNE_TAU=0.08 and must be re-run against an explicit `PRUNE_TAU=0 GDN_QKVZ_NVFP4=0` reference. Single runs only; T1 run-to-run spread (~1–2%) exceeds all 12-05 deltas.

## Top actions
1. Land plan-t1-next/strategy on main; add "superseded" banners to architecture-2026-12, plan-v3, concept-v3, v3-tasklist, handover State table.
2. Re-run ref-t1-exact with explicit `PRUNE_TAU=0` (and fix serve-fast default or bench-run env capture); fix double-date label.
3. Extend engine pre-push to `t1/next`, `t1/f-*`; make run-fast.sh prepare/verify ignored artifacts.
4. Triage plan.yaml: park T030/T031–T056 T2 scaffolding, status for 34 status-less tasks, add t1 family tasks.
5. Resolve main-tree staged state + commit uncommitted bench evidence via private index.
