# HiCache readiness — backend decision and gated plan (2026-11-25)

Status: **PREPARED, not activated**. The binding work order parks HiCache; an
independent review found concrete launch blockers, which are recorded here
instead of being hidden. The gated screen is implemented, not a draft, and was
hardened after a second CPU-only safety review (2026-11-26). No queue
activation and no change to the `:8001` release lane.

## Contents
1. Backend decision
2. Host-RAM constraint
3. CPU validation already done
4. Verified flag/launch constraints (blockers)
5. Gated GPU screen — implemented direct-launch path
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
   2, `--hicache-storage-backend file` is rejected outright. **Path qualifier:**
   this check is in the *deployed* `/srv/community-repos/sglang-rtxpro6000/
   serve-fast.sh`; the thin `/srv/community-repos/hyperburst-rtxpro6000/launch/
   serve-fast.sh` (146 lines) has no such check. The screen pins `SGLANG_DIR`
   to the qualified engine tree so `hb-checkpoint plan` cannot silently fall
   back to the deployed fork (whose `serve-local.sh:53` hardcodes FP8 KV).
2. With `FLASH_NEXT_HICACHE_GB` set, `serve-fast.sh:201-212` forces
   `write_through`, `kernel`, `page_first`, `cache`, `--hicache-size=2`.
   `write_back` and the `buffer_only` fallback are both rejected.
   `server_args.py:8182-8195` independently rejects `buffer_only+write_back`
   and `buffer_only` on decode instances. Drop that fallback.
3. `hb-checkpoint.sh:189-220` launches `serve-fast.sh` with **env assignments
   only**; there is no env default for `hicache_storage_backend`, so the
   normal `start` path cannot select the storage backend at all.
4. `deploy/README.md:65-67` requires `gpu-handover.sh take` before any
   hyperpro server (stops flash-next-v3 on **`:30000`**, per
   `gpu-handover.sh:11` and `deploy/README.md:59`) — the screen needs this
   staging step acknowledged. The HiCache candidate itself uses `:8001`.
5. `server_args.py:8201-8208` rejects storage backends when `--dcp-size > 1`;
   confirm the baseline uses `dcp_size=1` before the screen.
6. `NO_FALLBACK=1` is enforced by the harness wrapper (`abba-arm.sh` →
   `donor-arm-test.sh`), not by `serve-fast.sh` or the bench scripts.

## 5. Gated GPU screen — direct-launch path (implemented)

Prerequisite: ABBA ≥3, full paired quality and R01 complete; one candidate on
`:8001`, no other benchmark. Because of blocker 3,
`/tmp/opencode/hicache-screen.sh` obtains the exact qualified argv/env from
`hb-checkpoint plan` (CPU only), asserts NVFP4 KV / hicache flags / `dcp_size=1`,
appends only `--hicache-storage-backend file` plus a fresh admin key, and
launches that argv directly. No `serve-fast.sh` change is needed.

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

Open: (a) owner decision to arm with `HICACHE_ARM_OK=1` after all gates pass;
(b) add the missing `nixl` meta wheel only if NIXL is later preferred;
(c) `dcp_size=1` is asserted from plan argv at screen runtime.

Closed: (d) `/tmp/opencode/hicache-screen.sh` now starts a read-only 1 Hz
sampler after the startup smoke and stops it after the bench. It writes
`<evidence>/hicache-continuous.csv` with `ts_utc, pid_rss_kib,
mem_available_kib, storage_dir_bytes, storage_file_count, gpu_temp_c,
gpu_power_w, sm_mhz, throttle_active`; the EXIT trap always kills it. Field
name is `clocks_throttle_reasons.active` (this driver rejects
`throttle_reasons.raw`/`throttle_reasons`). `bash -n`, `check` mode and a 3 s
live sampler smoke all pass; ungated run still refuses with rc=2.

### Second CPU-only safety review (2026-11-26) — fixes applied

An independent review rated the screen `NEEDS_FIX`. The following were fixed
in `/tmp/opencode/hicache-screen.sh` (still gated, still OFF by default):

- `hb-checkpoint plan` now runs with `SGLANG_DIR=$ENGINE_DIR`; the argv/env
  helper asserts the python, server path and absence of `sglang-rtxpro6000`
  (the deployed fork would force FP8 KV and fail the plan assert **after**
  stopping the live arm).
- Private `$root/state`, `$root/logs`, `$root/caches` and `$STORAGE_DIR` are
  created before use; `$root/stopped-arm-current.json` preserves the stopped
  arm's identity record that `hb-checkpoint stop` deletes.
- On any failure the EXIT trap now stops the whole `setsid` process group of
  the candidate, so `:8001` is left empty; `INT/TERM/HUP` route into the same
  trap. Success (`arm_ok=1`) deliberately leaves the qualified candidate up.
- The bench harness is copied privately into `$root/bench` with a
  `hb-agent-sim.py → agent-sim.py` compatibility symlink: the luni-base
  `prefill-stress.py` otherwise cannot import its helper and the prefix probe
  can never report. Protected core and the running campaign are untouched.
- The sampler disables `errexit`/`pipefail` internally and its output is
  asserted (≥10 rows and a live pid RSS) after the bench, so it cannot die
  silently on a missing storage dir or `nvidia-smi` hiccup.
- The prefix verdict now asserts the hit counter field is present and compares
  candidate vs baseline `acc.jsonl` item by item; a cache must be lossless.
  A hardcoded PASS is no longer possible.

Read-only revalidation after the fixes: `bash -n` rc=0, `check` rc=0, ungated
run rc=2 with the refusal message. No GPU, port, server or campaign was touched.

## 7. Reload-under-pressure test (PREPARED design, not executed)

Owner clarification (2026-11-26): plain radix-cache eviction is a tail case
because the device pool is 932,288 tokens while agent sessions are typically
100k-500k tokens and capacity is planned for the median. The meaningful
eviction/reload test belongs here, to HiCache (device -> host -> file), where
reload quality under pressure is the actual risk.

Test scenario (design only, keep `HICACHE_ARM_OK=1` OFF until owner approval):
- **Tail, not median:** concurrent sessions sized 100k-500k tokens (4-15 agents);
  specifically two large architect sessions near the device limit at the same
  time, so device capacity is genuinely exceeded and tiering must engage.
- **Same prompts/seed/thermal** for candidate and FP8 comparator; ABBA >=3;
  one arm at a time on :8001; NO_FALLBACK; no `:8002`/`:30000`.
- **Signals to capture:** `/metrics` `sglang:cached_tokens_total{cache_source=...}`
  per tier, `sglang:evicted_tokens_total`, `sglang:prefill_effective_tokens_total`
  by mode, host-RSS and file-backend directory size, plus TTFT/ITL/decode/E2E
  and exact text/token equality on reload probes.
- **Fail-closed criteria:** reload must be observed (positive tier-hit signal),
  outputs must match the cold reference, and no OOM/NaN/corruption/hidden
  fallback is allowed. No threshold is invented here; existing frozen gates
  and acceptance rules apply unchanged.
- **Host-RAM limit still applies:** marginal fit at `FLASH_NEXT_HICACHE_GB=2`;
  always watch RSS before running this design.

This section does not activate HiCache, alter the direct-launch path, or issue
any operator gate. It only records what the future gated screen must prove.
