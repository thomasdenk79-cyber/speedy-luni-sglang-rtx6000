# U2 R1 inventory and rollback record (2026-12-15)

- Host: t15 (hp migration target), time: 2026-12-15T05:27:38Z, owner directive: Speedy restore = top priority.
- GPU: index 1, UUID GPU-780d3589-9811-40ec-db66-93a9146697f3, RTX PRO 6000 Blackwell Workstation,
  driver 620.85.02, 78 MiB used / 97887 MiB, 0 % util -> free for Speedy. CDI nvidia.yaml present
  (/etc/cdi, /var/run/cdi). GPU 0 (RTX PRO 4000 Laptop, Qwen port 8088) left untouched per R1.
- Port 30000: nothing listening. No speedy container in podman. No running requests.
- Last verified manifest (U2-closeout-2026-12-12.md): engine fe535a818ecd4d98d552ab65b4eee5fa32aefd15
  (1M NVFP4 KV, FP8 draft KV, LOWM/persistent off), image 13a05020f335, checkpoint
  nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300,
  alias qwen3.8-flash-next, C1 233.7 / C4 487.1 t/s median (best qualified 242.5 / 499.5 at 1.16M,
  c883073484e8). Rollback pointer unchanged; rollback settings = closeout profile + launch-checklist
  1M control env (SPEEDY_MAX_TOTAL_TOKENS=1000000, PREFILL_CHUNK=4096, MTP_EMBED_TABLE=0,
  WA_MEM_FRACTION=0.92, CONC=4, SM120 LOWM/PERSISTENT/V3=0), served alias preserved.

## Restored / staged this run
- Engine worktree: /srv/community-repos/speedy-wt/U2 created at fe535a818ecd4d98d552ab65b4eee5fa32aefd15, clean.
- FlashInfer: /srv/community-repos/flashinfer restored at pinned CAKE_FI_REV 77039051b0be921788dc2784ec41423b558878ec
  (upstream flashinfer-ai/flashinfer, reachable-SHA fetch).
- Checkpoint: pinned revision NOT on hp and NOT on external SSD (SSD variants have different config/index
  sizes; nvidia-Qwen3.8-Flash-Next-NVFP4 = different variant, kept separate). Fresh download of
  nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6 (33 files, 102.3 GB) running to
  /srv/llm-models/Qwen3.8-Flash-Next-FP4-Local (log /srv/llm-cache/dl-2026-12-15/logs/ckpt.log).
- SSD copy Qwen3.8-Flash-Next-NVFP4 -> /srv/llm-models/Qwen3.8-Flash-Next-NVFP4: SHA-256 audit PASS
  (25 files, sizes identical to source), but it is a different variant than the pinned FP4-Local revision.

## Blocker for R2 (owner decision required)
- Image 13a05020f335 missing on hp (podman storage has no match; not in any tag). run-u2.sh hard-checks the
  image ID and assemble_flashinfer.py pins IMAGE_ID=13a05020f335; a rebuild via container/build.sh yields a
  new ID and would fail both checks ("no fallback is allowed"). Options: (a) recover the original image from
  p16/Windows recovery tar (manual, owner), (b) owner-approved rebuild + identity adjustment in launcher.
  Rust prebuild (container/prebuild.sh) and FlashInfer overlay assembly additionally require the image.

## DL status (parallel, owner directive)
- DL-1 done: Hy4 aria2 stopped gracefully (SIGINT), 118.4 GB partial kept (resumable via .aria2),
  automation hy4-blackwell-complete deleted, no pipeline processes/lock.
- DL-2 running-paused: DeepSeek-V4.1-Flash-1214-NVFP4@adb2e4d0 (48 shards, 429.0 GB) to
  /srv/llm-models/DeepSeek-V4.1-Flash-1214-NVFP4; SIGSTOPped while checkpoint download has priority
  (Speedy first), resume after checkpoint completes.
- DL-3 running: ERNIE-5.5-Flash-Preview-STQ-2.500bpw-FullLDLQ.basalt (108.1 GB) @82a4a99a to
  /srv/llm-models/ERNIE-5.5-Flash-Preview-STQ-Basalt, public .sha256 sidecar for verification.
- State file: /srv/llm-cache/dl-2026-12-15/state.json, state-ckpt.json.

## Checkpoint verification (2026-12-15T08:40Z, watcher speedy-watch.sh)

- Target: `nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300`
- Size check: **SIZES-OK 33** (all 33 API siblings exact, int-size comparison after string-size fix)
- Content check: **HASHES-OK 23** LFS files via `sha256sum -c` against tree-API `lfs.oid` map
  (`ckpt-lfs.json`); marker `.hashes-verified` set, no re-hash on later runs.
- `.source` written 2026-12-15T08:40:04Z -> provenance gate for R2 satisfied.
- Note: `du -sh` reports ~93G (< 102 GB) because aria2 preallocates sparse files; the exact
  per-file size check is authoritative.

## Rollback record 2026-12-15 (R2 deadline event)

- 16:40Z: r2-watchdog fired "R2-DEADLINE: 30 Minuten ohne Readiness -> Rollback-Verfahren"
  (boot started 16:08Z; image 443937ab / engine 08b5da5cf451).
- Rollback asset check: saved healthy image `13a05020f335` (speedy-nightly-base:47c790c8)
  NOT present on host (`podman images -a` - pruned during rebuild rounds); old engine commit
  fe535a818ecd still reachable in git. Rollback to the saved manifest NOT executable.
- Per owner rule ("If none works, capture the failing step, keep HP Qwen4 available and fix
  the blocker. No restart loop."): failing step captured, GPU 0 / Qwen4 :8088 untouched,
  the single running boot continued - it was actively progressing, not stuck:
  cc1plus/ptxas/ninja at ~100% CPU, 105 JIT-cache files written in <5 min, sglang scheduler
  alive 32 min, 0 real errors in boot log (2 TileLang data-race-check compile warnings,
  non-fatal analysis output).
- ~16:43Z: boot reached READY (health 200, first completions served) - 35 min total,
  ~5 min over the deadline. JIT compile time of the new stack (triton 3.8.0,
  flashinfer 0.7.5.post1, kernel 0.4.11+cu130) explains the overrun; no restart, no loop.
- R3 executed after readiness: route fix (litellm.env backup .bak-20261215T164753Z,
  FLASH_NEXT_API_BASE=127.0.0.1:30000/v1, one restart) + smoke 6/6 PASS.
