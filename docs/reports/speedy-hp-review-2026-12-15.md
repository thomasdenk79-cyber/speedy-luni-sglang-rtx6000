# Speedy HP recovery and DeepSeek peer review · 2026-12-15

Operational priority is a usable Qwen3.8 Flash-Next endpoint. This review covers the notes repository
at e50eaa9, the operator's HP report and [Basalt aaec0942](https://github.com/jesdga95/basalt/tree/aaec0942c50a7c5877833cab6fc7a8b99df29564).
Treat the Siemens working tree as authoritative for host status. Preserve existing reports, branch history
and local edits. No permanent remote, reverse sync or export of host evidence to GitHub.

## R2-B · Rebuild on the HP

- The host report records R1 and DL-1 complete. Verify changes since that report. Check for an already
  qualified HP image first. The historical image 13a05020f335 was missing. A saved environment without a
  loadable image is not a working rollback. Continue independently of the Qwen3.8 endpoint using
  HP Qwen4 with its gate or the configured inexpensive MAI fallback. Consolidate architecture reviews
  at most once per 12 hours. Routine tests and independent diff checks stay in place.
- While NVIDIA FP4-Local downloads, resolve the clean engine worktree at fe535a818ecd and FlashInfer at
  77039051b0be921788dc2784ec41423b558878ec. Preserve the runtime lock. Use a separate notes build
  worktree and run `container/build.sh /srv/community-repos/speedy-wt/U2` after confirming the engine SHA.
  The default engine path points elsewhere. The script regenerates engine-deps.txt and retags latest.
  Record previous tag targets, isolate the candidate tag and avoid changing a live alias. Record the
  resolved base registry digest, Containerfile, dependency and lock hashes, toolchain and final full
  Podman image ID separately. Never use a mutable tag as the identity.
- Add a versioned HP candidate manifest. Trace actual consumers in both repos including run-u2.sh,
  tools/assemble_flashinfer.py in the engine, u2_bundle_check.py and u2_make_g1_manifest.py.
  Keep historical validation intact. Only update active paths that require it. Derive expected identity
  from the reviewed manifest independently of the observed running image. Reject missing or mismatched
  IDs. Test both negative cases and a known match. Any engine change gets a new SHA and matching
  SPEEDY_EXPECT_SHA. Keep the original control distinct. No blanket prefix replacement.
- Check CUDA, SM120, Torch, Triton, FlashInfer, NIXL and a kernel smoke test. Verify the pinned NVIDIA
  revision, index, shard contents and PLE layout. A different 141 GB copy cannot substitute by size.
  Follow [launch checklist and R3–R4](../tasks-2026-12-12.md#launch-checklist). Report actual health,
  route, full identities, tests and rollback availability. If R2 fails, preserve the HP Swift service.
  Defer model research until R4. Do not mark the candidate as promoted on smoke results.

## Transfers and storage

1. Give the pinned NVIDIA checkpoint first use of the download link. Preserve Hy4 and Xylolabs NVFP4
   partials. Check the command and destination of suspended jobs before acting on them.
2. Finish ERNIE-5.5-Flash-Preview-STQ-2.500bpw-FullLDLQ.basalt (~108 GB), then DL-4.
3. For DL-4 use [mixture88 STQ 2.5](https://huggingface.co/mixture88/DeepSeek-V4.1-Flash-1214-STQ-2.5-Basalt).
   Resolve a fixed revision, inspect assemble1214.py and its index, check the selected Basalt build for
   deepseek41 PAIR1 v8, MXFP8 Engram and DSpark. Verify the revision used for the parts as well as the
   script. Stream into one resumable file and validate all part and section hashes. Record final SHA-256.
   Avoid snapshot plus second assembled copy. Budget ~392 GB plus working space on a healthy writable
   volume. Do not use the reported dirty force-mounted NTFS volume for new writes. If blocked, record
   the reason and continue Speedy. No unrequested alternative model downloads.

## Review findings

The working hypothesis is that the external 6000 holds frequently reused experts and the internal 4000
handles a larger fraction of host reads. The busiest expert benefits from staying resident even on a
slow link. A cold read only benefits from the faster link if the return path and synchronization fit.

- [STQ prefill](https://github.com/jesdga95/basalt/blob/aaec0942c50a7c5877833cab6fc7a8b99df29564/src/models/deepseek41/prefill_ffn_stq.cpp)
  considers peer execution at T >= 64 per chunk. The [planner](https://github.com/jesdga95/basalt/blob/aaec0942c50a7c5877833cab6fc7a8b99df29564/src/models/deepseek41/prefill_plan.hpp)
  weighs both host links, compute rates and activation traffic. This is a cost model. Confirm the selected
  path, staging headroom and zero expert file spill. A GPU index or share setting does not force the split.
- [Peer transfers](https://github.com/jesdga95/basalt/blob/aaec0942c50a7c5877833cab6fc7a8b99df29564/src/models/deepseek41/stq_peer_prefill.cpp)
  can stage through host memory when direct peer access is unavailable. Test both directions.
- [Decode and memory](https://github.com/jesdga95/basalt/blob/aaec0942c50a7c5877833cab6fc7a8b99df29564/docs/models/deepseek41.md)
  use CPU execution and adaptive slots. A GPU miss does not imply a whole expert crossed Thunderbolt.
  Resident homes and evictable copies differ. Long prefill may release copies. Measure the first decode
  windows separately. No evidence that every decode miss goes to the 4000.
- The reported STQ file has ~176 GiB outside Engram. Runtime buffers, duplicate copies and active services
  change actual residency. Do not infer a DeepSeek hit rate from Qwen4 or treat Linux swap as an expert tier.

## HP-1 to HP-3 · Bounded experiment

Keep the existing single-engine lock and reserved windows. Defer when either card is serving users.
Never evict Swift or reduce its allocation for this experiment. If no compatible window exists, report
deferred and leave Speedy running. Keep the two-GPU test distinct from the Flash-Next P0-15 comparison.

1. Map host UUIDs to container indices. Measure sustained pinned H2D and D2H for each GPU, peer bandwidth
   and latency both ways, P2P support and negotiated links under load. Record any host staging.
   Run the selected build's --gpu-plan with the same model, FP8 KV, direct Engram, auto expert cache,
   32K context and actual available memory, first solo then peer. Verify live placement at launch.
2. A = 6000 alone. B = 6000 first and 4000 second with --gpu-mode peer. Use actual indices.
   Keep the same build, pack, KV, DSpark settings, seed and synthetic coding/tool prompts.
   Start at C1. Screen 4K and 16K cold prefill, warm continuation and 512 generated tokens if possible.
   Only then test C4 with four distinct requests. Schedule separate windows if needed. No forced routing
   bias. Defer reverse order unless link evidence justifies a follow-up.
3. Separate time to first token, prefill tok/s, decode total and per-request tok/s, p95 inter-token latency,
   accepted tokens per verification and correct tool arguments. Record per-card H2D/D2H and PCIe RX/TX
   with idle baseline, bytes per output token, CPU load, RAM bandwidth where available, homes per layer,
   CPU routes, cache hits, expert file reads and Engram waits. Keep unavailable metrics explicitly unknown.
   PCIe RX includes other traffic. Use route counters or a short trace to attribute expert transfers.
4. Stop on OOM, driver errors, bad outputs or user demand. Restore the verified Speedy manifest and retest
   the route after each window. Confirm Swift health. Compare three matched repeats for a promising result.
   Report prefill and decode separately. Recommend peer mode only for a repeatable user-visible gain with
   acceptable tail latency, correct outputs and a viable Swift resource budget. No production change here.
