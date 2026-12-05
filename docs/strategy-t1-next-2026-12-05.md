# T1/next integration strategy (2026-12-05)

## Contents
- [Binding order](#binding-order)
- [Source policy](#source-policy)
- [Current base](#current-base)
- [Do not revisit](#do-not-revisit)

## Binding order
1. T1 is the only runtime base. Keep `speedy-prod` on port 30000 with FP4-Local + NVFP4 KV.
2. Stabilize T1, freeze an exact A/B reference, then add one port family at a time.
3. Mine v3, Pennyroyal, upstream SGLang, FlashInfer, Triton, Lesilva and archived rc/U1 branches for tested ideas. Fork allegiance is irrelevant: take the best compatible patch.
4. Integrate only when the source fits T1's geometry, checkpoint and exact NVFP4 architecture. If a source patch does not fit, retain its proven idea and implement a T1-specific patch/kernel instead. Exact paths first; output-changing paths are separate editions/families.
5. Keep our NVFP4-KV and NVFP4-kernel concepts. A borrowed implementation is optional; retain an exact stock fallback for every candidate.
6. Qualify a family (unit exactness, CUDA graph, live smoke, repeated A/B), then merge it into `t1/next`.

## Source policy
- `normal`/exact candidate: no H22, D4 RHT, L-OEA, OCP/MXFP4 KV, output-changing pruning, or NVFP4 GDN quantization.
- A speed result below the author's claim is not a drop; record HOLD-REWORK with a route/cause hypothesis.
- Micro-tuning: repeated ABBA and paired confidence bounds; preserve repeatable 0.5-2% gains.
- A pure donor/v3 runtime is not another production candidate and need not be benchmarked here.

## Current base
- Runtime source: `/srv/community-repos/speedy-wt/A05`, engine `071fe46a3c54`.
- Integration: `t1/next` `8230dfbfb6f` (`071fe46` + Pennyroyal QSA exact/stability family).
- Reference evidence so far: T1 `C1/C4/C8 = 308/667/806` aggregate tok/s, 48/48 each; qfuse and grouped MQA were neutral live and remain separate.
- Active port: `t1/f-hyperboost-v3-exact`; source-only work must not replace `speedy-prod`.
- Paused WIP: `t1/f-mxfp8-smallm`, `t1/f-wide-verify`, `t1/f-hc-exact`, `t1/hicache-nvfp4`. Reconsider only after measured blockers on T1 justify them.

## Do not revisit
- Do not launch pure v3 as a separate throughput baseline.
- Do not debate branch lineage as a reason for selecting a patch. Select by proof, model geometry and runtime behavior.
- Do not move HiCache/NIXL before device-only speed and stability are qualified.
