# Atomic patch groups — what belongs together (2026-11-25)

Binding basis: `/tmp/opencode/handover/00-ARBEITSAUFTRAG.md` §§2–8 and the
verified evidence in `/tmp/opencode/u01-verify/`. Research/review subagents
must receive this file: **test and port by group, not by individual commit**.
A single patch may look neutral or harmful in isolation; only the assembled
group plus its switches and runtime conditions shows whether it works.
**A partial group is screening only, never qualification**: if a patch depends
on other members or influences them, the remaining members must be built in
and the assembled stack tested together before any verdict is meaningful.

### Why single patches are still tested

Two complementary test types, never confused:

1. **Isolation (single variable)** answers *what causes an effect*. Without
   it, a failing group only says "something is wrong", not which member to
   fix. The native ON/OFF control on the same binary did exactly this:
   OFF → 2 min `acc`, ON → 15 min, so the cause is attributable and fixable.
2. **Group test** answers *whether the assembled stack works and is worth
   promoting*. A group can fail even when each member is individually sound
   (interaction), and a member can help solo but hurt in the group.

Therefore: isolate first, then assemble the minimal required group and test
it; if the group fails, decompose, replace the offending member, and retest
both the solo variant and the group. A negative group verdict never
automatically rejects every member, and a positive solo result never
automatically promotes it. This is why P0.2c is `HOLD-NOT-PROMOTABLE`, not a
final rejection: a fixed variant (backend / MIN-M) may still win solo or in
the group.

**When the chain test can be skipped:** always a judgment call, never a
blanket rule — it depends on whether later members can recover the deficit on
the *same axis*:

- A member that is 20 % slower is **not** grounds to abort if later members
  each recover 40 % on the same metric; the sum can still be a net win.
- A member that wrecks a metric no later member touches **is** grounds to
  abort: what follows cannot fix that axis (e.g. prefill destroyed while the
  remaining patches only affect decode).

So assess (1) the size of the deficit and (2) whether the remaining members
act on the same mechanism/metric with enough headroom. Only abort when the
answer to (2) is no. An incomplete member whose fixable partners are not yet
built is case (1), not a decisive breakage.

**Default to measuring when uncertain.** Extra wall time is cheaper than
discarding a good patch early and then living with a degraded fork. A sound
SGLang fork is the foundation of good agent work; bias toward another test
over a premature rejection.

**P0.2c does not meet that precondition.** Its evidence is mixed, not
decisively bad: cold-prefill gains +21–28 % vs its own control (11892→15213
at 8K, 12808→15715 at 64K), the 7x `acc` slowdown is plausibly caused by the
missing G-DENSE members (explicit backend, Phase-A MIN-M gate) rather than an
inherent flaw, and C1–C8 are at parity. Since the fixable partners are not yet
built, we cannot yet attribute the slowdown to the patch as it will actually
ship. Therefore no short-circuit: assemble the minimal G-DENSE group and test
it before any verdict. Owner rule (2026-11-25): reject the chain early only
when a member is provably unsalvageable; otherwise build and measure the
group.

## Contents
- [G-DENSE — dense NVFP4 prefill](#g-dense--dense-nvfp4-prefill)
- [G-KV — NVFP4 KV, Cake, QSA, GDN state](#g-kv--nvfp4-kv-cake-qsa-gdn-state)
- [G-MOE — SM120 MoE + SwiGLU + draft](#g-moe--sm120-moe--swiglu--draft)
- [G-FI — FlashInfer stack](#g-fi--flashinfer-stack)
- [G-UP — official upstream base](#g-up--official-upstream-base)
- [G-TMAP — tokenmap / MTP](#g-tmap--tokenmap--mtp)
- [Parked group — not to be mixed in](#parked-group--not-to-be-mixed-in)

## G-DENSE — dense NVFP4 prefill

Members: `0a38828` (P0.2 switch), `7b02bf9` (graph guard), `282bbc6`
(scale ABI), `000810f` (P0.2b FP8 cache), `3d8cc98` (P0.2c native),
`7ba3f47` (canonical flag + backend), `c3a7545` (handover flag alias),
run `e5d63e6`; target `nvfp4_dense.py::_wide_m`, GEMV cap, split stores,
front gate streams.

Why atomic: all change the same `_wide_m` decision and weight/scale ABI.
P0.2 and P0.2b stay OFF; P0.2c shares one packed weight and one swizzled
scale copy. A switches-off run on the *same binary* is the control — do not
compare to a regressed intermediate. Backend (`b12x`/`cutlass`/`cudnn`) and
MIN-M threshold are further single candidates inside this group.

## G-KV — NVFP4 KV, Cake, QSA, GDN state

Members: NVFP4 KV + Cake #6804 (`53f175d7`), QSA prefill #45791
(`642e9c14`), Penny #162 (`dfd469c3`, same mechanism — DO NOT DUPLICATE),
QFN 0197–0202 guards, GDN #50008/#50752/#50195/#50197/#49905/#50306/#50307.
REJECT: #50156 `775db052` and revert #50703 `3981de08`; local
`108c00266f` reapply is HOLD.

Why atomic: KV layout, compressed scales, graph replay and state retention
interact; e.g. cache hit volume is not a capacity/concurrency guarantee.
G01 applies each GDN patch separately with dependencies, then validates the
combined state stack; Q02/Q03/Q04 reuse #162/#45791 rather than re-port.

## G-MOE — SM120 MoE + SwiGLU + draft

Members: donor `sm120_nvfp4_moe.py`, `sm120_nvfp4_moe_swiglu.cuh`, local
`d5a4bc5a35`, open #48262 head `e5bca6d6` (compare only), FI #4255
`28ca04eb`, #6510 `3dfe81de`, Hyperflare pinned MTP docs, `FUSED_FINALIZE=0`
in both arms, packed-expert-owner for W4A16 decode + calibrated A4 prefill.

Why atomic: routing, quant, SwiGLU workspace, finalize and graph replay share
one storage contract. kUnit32→16→8 and GEMM2 stages4→5 are separate steps
inside the group; winners combined only afterwards. M04 draft M≤4 path is
reported separately from target acceptance.

## G-FI — FlashInfer stack

Members: FI `61f84d72` (0.7.5.post1) then `b37daecc` (main), b12x migration
#5767 `fc8fdc17`, FI #4253/#4255/#6510/#6804, cutlass-dsl 4.8.0, private
JIT/workspace/cache dirs, Cake csrc/AOT assembled from matching source.
Archived `local-inference-lab/b12x@2cc7f66a` is reference only.

Why atomic: ABI and JIT-cache version must match torch; never mix old wheel
with new torch `c10::cuda`. FI #9555/#9556 invalid FP8 route is rejected
before launch. No `PYTHONPATH` shadow of the installed provider.

## G-UP — official upstream base

Members: sglang `0fde0356` with exact deps torch 2.14.1 / FI[cu13] 0.7.4 /
cutlass-dsl[cu13] 4.8.0 / kernel 0.4.11 / tvm-ffi 0.1.11 / cuda-python>=13.0;
selective semantic ports of #38121, #48295, #50008, #50684 etc.; no
wholesale fork merge (empty merge-base with donor).

Why atomic: upstream already contains many GDN/loader changes — verify
presence per symbol/content before porting, then boot/correctness/KV parity
vs LKG before any release promotion.

## G-TMAP — tokenmap / MTP

Members: donor static 49152 + 256 FIFO + adaptive `w16_c4`, Penny #118 width
policy, #48295 draft loader only if needed, draft head H1024/R22, C1–C10
existing data, FR-Spec/DynaSpec as references only.

Why atomic: map size, head width, global scale and policy A/B must be
normalized together; T00 offline oracle comes first. Same-size LRU does not
speed GEMV directly — only acceptance/verify cycles.

## Parked group — not to be mixed in

HiCache / NIXL / SSD offload / DFlash2 stay parked; PLE stays pinned RAM.
Do not bind parked 2026-11-21 HiCache/NIXL cards to G02/G03/S02. No operator
gate, no queue activation, no push main/dev, no `git add -A`.
