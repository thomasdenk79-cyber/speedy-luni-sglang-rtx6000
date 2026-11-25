# HiCache readiness — backend decision and gated plan (2026-11-25)

Status: **PREPARED, not activated, screen plan is a draft**. The binding work
order parks HiCache; an independent review found concrete launch blockers,
which are recorded here instead of being hidden. No queue activation and no
change to the `:8001` release lane.

## Contents
1. Backend decision
2. Host-RAM constraint
3. CPU validation already done
4. Verified flag/launch constraints (blockers)
5. Gated GPU screen — draft, still needs a direct-launch path
6. Gates, rollback, open items

## 1. Backend decision: `file`, not `nixl` — with corrected rationale

An earlier draft claimed `nixl` was absent. That was wrong: the compiled
**`nixl-cu13 1.4.0`** wheel is installed in the LKG venv, with `_api.py`,
`_bindings.so` and POSIX/LIBFABRIC/UCX/GDS/GPUNETIO plugins; it matches the
venv's torch 2.13.0+cu130. What is missing is the pure-Python namespace meta
wheel `nixl-1.4.0-py3-none-any.whl` that `megaboobs-fork-kv/.../build-nixl.sh`
installs alongside it. `configs/pennyroyal/nixl-posix.toml` is documented as
qualified on this box, so NIXL is *nearly* usable, not unavailable.

Decision still favours **file** for this single-GPU lab: it is built into
SGLang (`HiCacheFile`), needs no extra namespace wheel or transport tuning,
and is deterministic. NIXL remains a valid future option if a peer node or
RDMA path is introduced; do not reject it on the false "not installed" claim.

## 2. Host-RAM constraint (why HiCache is off today)

- `MemTotal` ≈ 61.9 GiB (`free -h` shows 61 GiB; deploy README rounds to 62).
- Pinned PLE table holds ~47.7 GiB; the allocator setting
  `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True,pinned_max_round_threshold_mb:1024`
  prevents a 64 GiB round-up.
- Latest snapshot: ~55 GiB used, **590 MiB free / 6.6 GiB available**, 8.4 GiB
  swap used. The published 32 GB host pool plus PLE needs ~100 GiB, hence
  `FLASH_NEXT_HICACHE_GB=0` in `deploy/README.md:78`.
- With `FLASH_NEXT_HICACHE_GB=2`, `serve-fast.sh` injects `--hicache-size 2`
  and `SGLANG_HICACHE_PREPIN_BYTES≈2.05 GiB`; 47.7 + 2.05 + ~7 OS ≈ 57 GiB of
  62 — it fits marginally. 32 GB does not. Always watch RSS.

## 3. CPU validation (done, no GPU)

```
PYTHONPATH=<clean-run>/python .venv/bin/python
  from sglang.srt.mem_cache.hicache_storage import HiCacheStorageConfig
  from sglang.srt.mem_cache.storage.backend_factory import StorageBackendFactory
  b = StorageBackendFactory.create_backend('file', cfg, None)
```
Result: `HiCacheFile` at `/srv/llm-cache/kv-ssd/nvfp4-hicache-probe-evidence`,
directory created, `PROBE: PASS`. Reproducible script
`/tmp/opencode/hicache-probe-evidence.py`; saved transcript
`evidence/hicache-file-probe-20261125.txt` in this repo. An independent
governance audit found the earlier unsaved transcript unverifiable; this file
is the backing artifact. `backend_factory.py` registers `file → HiCacheFile`.
`MAX_SIZE=200G` parses via `lru_file_evictor.py:39-50`. Storage path
`/srv/llm-cache/kv-ssd` is canonical (`luni-base/config/storage/layout.yaml:11`),
exists (750, z000g9hu), 364 GiB free on `/dev/nvme0n1p2`. A 200G cap would
raise filesystem occupancy from 76 % to ~87 % — acceptable but note the cap
is directory-scoped, not filesystem-wide.

Additional env knobs present: `SGLANG_HICACHE_FILE_BACKEND_METADATA_TTL=5.0`
and `SGLANG_HICACHE_NIXL_USE_DIRECT_IO=True`.

## 4. Verified flag/launch constraints (blockers)

Review of `serve-fast.sh` and `hb-checkpoint.sh` found that the earlier
proposed arm **would not start**:

1. `serve-fast.sh:213-215` rejects every `--hicache-storage-*` /
   `--hicache-prefetch-*` flag with `conflicts with RAM-only HiCache` whenever
   edition=normal or `FLASH_NEXT_HICACHE_GB` is set. Since the arm sets it to
   2, `--hicache-storage-backend file` is rejected outright.
2. With `FLASH_NEXT_HICACHE_GB` set, `serve-fast.sh:201-212` forces
   `write_through`, `kernel`, `page_first`, `cache`, `--hicache-size=2`.
   `write_back` and the `buffer_only` fallback are both rejected.
   `server_args.py:8182-8195` independently rejects `buffer_only+write_back`
   and `buffer_only` on decode instances. Drop that fallback.
3. `hb-checkpoint.sh:189-220` launches `serve-fast.sh` with **env assignments
   only**; there is no env default for `hicache_storage_backend`, so the
   normal `start` path cannot select the storage backend at all.
4. `deploy/README.md:65-67` requires `gpu-handover.sh take` before any
   hyperpro server (stops flash-next-v3 on `:8001`) — the screen needs this
   staging step acknowledged.
5. `server_args.py:8201-8208` rejects storage backends when `--dcp-size > 1`;
   confirm the baseline uses `dcp_size=1` before the screen.
6. `NO_FALLBACK=1` is enforced by the harness wrapper (`abba-arm.sh` →
   `donor-arm-test.sh`), not by `serve-fast.sh` or the bench scripts.

## 5. Gated GPU screen — draft, needs a direct-launch path

Prerequisite: ABBA ≥3, full paired quality and R01 complete; one candidate on
`:8001`, no other benchmark. Because of blocker 3, the arm needs a dedicated
direct-launch script modelled on `configs/pennyroyal/serve-flash-next.sh`
(explicit `.venv/bin/sglang` flags), **or** a minimal, owner-approved change to
`serve-fast.sh` — not just flags in a registry. This is a code change and is
out of scope until approved.

Flags once the launch path exists (all others matched to the qualified arm):
`FLASH_NEXT_HICACHE_GB=2`, `--enable-hierarchical-cache` (auto-injected),
`--hicache-storage-backend file`, `--hicache-size 2`,
`--hicache-host-memory-mode cache`, `--hicache-write-policy write_through`,
`--hicache-io-backend kernel`, `--hicache-mem-layout page_first`,
`SGLANG_HICACHE_FILE_BACKEND_STORAGE_DIR=/srv/llm-cache/kv-ssd/nvfp4-hicache`,
`SGLANG_HICACHE_FILE_BACKEND_MAX_SIZE=200G`.
Modes: `doctor probe cold-prefill bb` plus a prefix-reuse probe (same long
prefix twice; second must hit). Capture host RSS and NVMe bytes.

Hybrid-state caveat: HiCache treats Mamba SSM as an auxiliary pool with a
`trailing_pages` hit policy, and usable prefix is the minimum across pools.
The probe must confirm Mamba state files are written, otherwise KV hits will
shrink; interpret "prefix-hit TTFT" with that in mind.

## 6. Gates, rollback, open items

Pass only if: no OOM/RSS blowup, KV slots unchanged, cold-prefill and C1–C8
aggregate within the frozen 2 % band, accuracy unchanged, prefix-hit TTFT
improves and miss TTFT does not regress, no hidden fallback. Report hit rate,
NVMe bytes and host RSS separately. KV slots are capacity, not concurrency.

Rollback: `FLASH_NEXT_HICACHE_GB=0` and remove the storage dir; switches-off
is byte-identical to the release lane. Never enable HiCache in the promoted
baseline without this screen and owner approval.

Open: (a) choose direct-launch vs `serve-fast.sh` change (screen already uses
the direct-launch path); (b) add the missing `nixl` meta wheel only if NIXL is
later preferred; (c) confirm `dcp_size=1`.

Closed: (d) `/tmp/opencode/hicache-screen.sh` now starts a read-only 1 Hz
sampler after the startup smoke and stops it after the bench. It writes
`<evidence>/hicache-continuous.csv` with `ts_utc, pid_rss_kib,
mem_available_kib, storage_dir_bytes, storage_file_count, gpu_temp_c,
gpu_power_w, sm_mhz, throttle_active`; the EXIT trap always kills it. Field
name is `clocks_throttle_reasons.active` (this driver rejects
`throttle_reasons.raw`/`throttle_reasons`). `bash -n`, `check` mode and a 3 s
live sampler smoke all pass; ungated run still refuses with rc=2.
