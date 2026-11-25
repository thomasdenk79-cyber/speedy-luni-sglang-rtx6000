# HiCache readiness — backend decision and gated plan (2026-11-25)

Status: **PREPARED, not activated**. The binding work order parks HiCache;
this document makes it ready to screen without turning it on in the release
lane. No queue activation, no change to the `:8001` benchmark arms.

## Contents
1. Backend decision
2. Host-RAM constraint
3. CPU validation already done
4. Gated GPU screen (to run only after ABBA + quality + R01)
5. Gates and rollback

## 1. Backend decision: `file`, not `nixl`

| Criterion | file | nixl |
|---|---|---|
| Package | built into SGLang (`HiCacheFile`) | `nixl` import **absent** in both LKG and U01 venvs |
| Extra dependency | none | new wheel + matching `c10::cuda` ABI, likely RDMA transport |
| Storage here | `/srv/llm-cache/kv-ssd`, 364 GiB free on NVMe | same tier, but no working transport proven |
| Reproducibility | deterministic files, `SGLANG_HICACHE_FILE_BACKEND_STORAGE_DIR` | network/QP tuning, `SGLANG_HICACHE_NIXL_*` knobs |
| Verdict | **choose file** | defer until a real multi-node/RDMA need exists |

`nixl` is a valid upstream backend, but installing it here would add an
unvalidated ABI dependency for a single-GPU lab with no peer nodes. The file
backend is built in, already importable, and backed by the NVMe tier that the
storage layout provides.

## 2. Host-RAM constraint (why HiCache is off today)

- Host: 61 GiB total, ~55 GiB used, ~4.9 GiB free at measurement time.
- The pinned PLE table alone holds ~47.7 GiB
  (`PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True,pinned_max_round_threshold_mb:1024`
  keeps it from rounding to 64 GiB).
- The published 32 GiB HiCache host pool plus PLE needs ~100 GiB; this host
  has 61 GiB. `deploy/README.md` therefore pins `FLASH_NEXT_HICACHE_GB=0`.

Consequence: do **not** screen with the published 32 GB pool. Use either a
tiny host pool (≤2 GiB) or `hicache_host_memory_mode=buffer_only` with the
file backend, and watch RSS. A large host pool OOMs the server.

## 3. CPU validation (done, no GPU)

```
PYTHONPATH=<clean-run>/python .venv/bin/python
  from sglang.srt.mem_cache.hicache_storage import HiCacheFile, HiCacheStorageConfig
  from sglang.srt.mem_cache.storage.backend_factory import StorageBackendFactory
  b = StorageBackendFactory.create_backend('file', cfg, None)
```
Result: `backend OK: HiCacheFile path: /srv/llm-cache/kv-ssd/nvfp4-hicache-probe`,
directory created, probe cleaned up. `nixl` import check: `None` in both venvs.

Relevant knobs found in the fork:
- `--enable-hierarchical-cache`, `--hicache-storage-backend file`
- `--hicache-host-memory-mode cache|buffer_only`, `--hicache-size`,
  `--hicache-ratio`, `--hicache-write-policy`, `--hicache-io-backend`,
  `--hicache-mem-layout`, `--hicache-storage-prefetch-policy`
- `SGLANG_HICACHE_FILE_BACKEND_STORAGE_DIR`,
  `SGLANG_HICACHE_FILE_BACKEND_MAX_SIZE`,
  `SGLANG_HICACHE_FILE_BACKEND_EVICTION_RATIO` (0.9),
  `SGLANG_HICACHE_FILE_BACKEND_MIN_FREE_SPACE` (0),
  `SGLANG_HICACHE_FILE_BACKEND_ENABLE_METADATA_CACHE` (False)

## 4. Gated GPU screen (not yet run)

Prerequisite: ABBA ≥3, full paired quality and R01 all complete; one candidate
on `:8001`, `NO_FALLBACK=1`, no other benchmark running.

Proposed single arm, all other flags matched to the qualified baseline:
- `FLASH_NEXT_HICACHE_GB=2` (or `buffer_only` if RSS exceeds limit)
- `--enable-hierarchical-cache --hicache-storage-backend file`
- `--hicache-host-memory-mode cache --hicache-write-policy write_back`
- `SGLANG_HICACHE_FILE_BACKEND_STORAGE_DIR=/srv/llm-cache/kv-ssd/nvfp4-hicache`
- `SGLANG_HICACHE_FILE_BACKEND_MAX_SIZE=200G` (NVMe has 364 GiB free)

Modes: `doctor probe cold-prefill bb` plus a matched **prefix-reuse** probe
(same long prefix twice, second must hit cache). Compare against the
switches-off arm on the same binary.

## 5. Gates and rollback

Pass only if all hold: no OOM/RSS blowup, KV slots unchanged, cold-prefill and
C1–C8 aggregate within the frozen 2 % band, accuracy unchanged, prefix-hit
TTFT improves and miss TTFT does not regress, no hidden fallback. Report
cache hit rate, NVMe bytes and host RSS separately.

Rollback: `FLASH_NEXT_HICACHE_GB=0` and remove the storage dir; all flags are
off by default, so the switches-off path is byte-identical to the current
release lane. Never enable HiCache in the promoted baseline without this
screen.
