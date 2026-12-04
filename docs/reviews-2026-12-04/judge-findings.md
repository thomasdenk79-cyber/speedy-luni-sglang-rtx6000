# Judge findings (Opus 5.5, self-verified 2026-12-04)

## J1 SM120 MoE kernel never measured
`bench/runs/2026-12-04-u1-sm120-c1-c8`, `-repeat`, `-nstg5`: benchmark-identity says
`sha dab27e4`, path `speedy-wt/U1` (no SM120 kernel, no NSTG5). Only real SM120 run
`u1-sm120-real-c1-c8` at `dddafd3` = 0/48 (cause: wide GDN dequant OOM, then MoE >512 fallback OOM).
U1 without SM120: C1/C4/C8 ~330/697/826 tok/s vs T1 donor 347/694/825 -> C1 at ~95 %.

## J2 `10b8195` is a regression disguised as a concept fix
Removed bounded row-chunk dequant + torch.mm for wide M; now loops W4A16 GEMV over M in
`_m_limit()` slices -> for 8192-row prefill the packed weight is re-read ~512x per GDN layer.
Old comment explicitly warned against this. Real defect was only the 160 MiB chunk size.
Short fix: bounded small chunk (e.g. 16 MiB). Target: native NVFP4 W4A16 large-M GEMM (P0.2c line).

## J3 Root cause = forgotten R01 memory-accounting blocker
OOM chain (GDN 160 MiB, MoE 840 MiB) at `--mem-fraction-static 0.91`, KV ~1.32 M is the same
issue as `speedy-sm120-engine-refs/verdicts.md` R01 (2026-11-26): static budget does not reserve
prefill activation/workspace; draft weights + Mamba reserve share it. Verdict then: stop launch
tuning, port donor memory accounting. Agent now patches symptoms kernel by kernel.

## J4 Uncommitted MoE >512 chunking (U1-sm120 worktree)
Row-local chunking is semantically exact (per-row routing + finalize). 2/6 unit tests fail on
pointer-offset expectations (mock). Cost: expert weights re-read per 512-row chunk; for prefill
CUTLASS grouped GEMM may be faster once workspace is accounted (J3). Decide after J3.

## J5 Process not followed (plan != practice)
No QFN register cards for U1, 17 mixed commits incl. 5 diagnostic ones, no ABBA C1-C12,
`git diff --check` fails (5638d61, 16k-line FlashInfer port artifacts), T041-T056 family tasks
untouched, T028 PRIORITY profile blocked, patch-watch queue full of irrelevant items
(sglang-miles T115/T116/T119/T120, Hopper T097, ROCm T098, SM100 T106/T108).
U1 branches were unpushed until judge pushed them 2026-12-04.

## Inputs
- /tmp/opencode/review-u1.md (commit review)
- /tmp/opencode/dropped-ideas.md (35 dropped/held ideas, top-10 revive)
- /tmp/opencode/upstream-research.md (new upstream/fork patches)
