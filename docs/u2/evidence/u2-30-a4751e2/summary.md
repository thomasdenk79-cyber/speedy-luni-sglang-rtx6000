# U2-30 profile — a4751e2bbff

Stock path (`LOWM=0`), 4.2 GB runtime headroom, WA=0.85, 60 scheduler steps,
GPU activities, `record_shapes=1`. C1 and C8 are separate captures.

| Profile | Events | Trace span | Kernel sum |
|---|---:|---:|---:|
| C1 | 275349 | 726.47 ms | 910.89 ms |
| C8 | 324946 | 945.04 ms | 1180.59 ms |

Critical GPU time clusters (sum of major identically named/symbol families):
- C1: MXFP8 GEMM 206.4 ms; MoE CUTLASS 196.4 ms; HC 103.6 ms; W8A16 96.8 ms.
- C8: MoE CUTLASS 296.9 ms; MXFP8 GEMM 211.4 ms; remaining leaders GDN, MHA,
  routing/finalize, QSA and PLE.

Kernel sum exceeds wall span because concurrent streams overlap. It is a budget
for candidate families, not additive wall time. Next implementation order:
MoE stock-oracle microbench first, then MXFP8/HC, with GDN/C8 after those.
