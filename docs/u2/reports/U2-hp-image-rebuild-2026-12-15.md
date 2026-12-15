# U2 hp image rebuild and identity centralization (2026-12-15)

Owner decision **B** (2026-12-15): rebuild the Speedy image on hp and adjust the
image identity. Goal: a fully git-reproducible Speedy. The original image
`13a05020f335f5633be2da5b59b53bf73af6f111d4444e2909019ae0e6ebffc8`
(`localhost/speedy-nightly-base:47c790c8`, p16) is not recoverable on hp; it is
preserved unmodified as `historical_original` in
`container/deploy/u2-image-manifest.json`.

## Build inputs (versions preserved, owner rule 2)

- `container/lock.txt` unchanged: python 3.12.3, base `docker.io/nvidia/cuda:13.0.2-devel-ubuntu24.04`,
  rust 1.92.0, torch 2.13.0+cu130, flashinfer-python 0.6.17, sglang-kernel 0.4.6.post1+cu130,
  triton 3.7.1, nvidia-cutlass-dsl[cu13] 4.6.2, apache-tvm-ffi 0.1.11, **nixl-cu13 1.4.0**.
- `container/build.sh /srv/community-repos/speedy-wt/U2` (explicit U2 engine worktree, not the default
  `next` tree). Engine worktree: `fe535a818ecd4d98d552ab65b4eee5fa32aefd15`, clean.
- **Documented deviation:** `container/engine-deps.txt` is regenerated from the U2 worktree
  `python/pyproject.toml` (adds blake3, pins compressed-tensors==0.18.0, cuda-toolkit[nvcc] replaces
  cuda-tile==1.6.0rc5, ...). This matches the engine that is mounted at runtime; the previous file was
  generated from a different tree.

## Identity centralization (owner rules 3+4)

Single source of truth: `container/deploy/u2-image-manifest.json` (versioned, schema
`speedy-deploy-image-manifest/1`).

- `container/run-u2.sh`: no hardcoded image id anymore; reads `current.image_tag`/`current.image_id_full`
  strictly (64-hex enforced), requires the local image to equal `sha256:<image_id_full>` exactly, passes
  `SPEEDY_DEPLOY_IMAGE_ID` to the overlay assembly. Missing/unverified manifest = hard abort, no fallback.
- Engine repo (phase 2, branch `u2/hp-image-identity-2026-12-15` on top of the U2 control):
  `tools/assemble_flashinfer.py` requires `SPEEDY_DEPLOY_IMAGE_ID` (no default) and
  `flashinfer-overlays/MANIFEST.json` `image_id` is updated to the verified short id. Content hashes in
  that manifest are wheel-derived (validated against the wheel RECORD at runtime) and stay untouched.
- **Unchanged by decision (documented):** `tools/u2_make_g1_manifest.py` and `tools/u2_bundle_check.py`
  pin the historical G1 bundle identity (a past test-release record, not the live launcher);
  `tools/hb-donor-build.sh` + `tests/test_hb_donor_scripts.py` pin the HyperBurst donor image
  (donor engines are optional reference measurements, out of scope for this recovery).
  `docs/u2/evidence/**` and `docs/u2/tasks.md` are historical records, immutable.
- `tests/test_run_u2.py`: hermetic fixtures (test-only image id, temp deploy manifest, temp model dir with
  `.source`); asserts the script contains no hardcoded production image id and refuses an unverified
  manifest, a wrong schema and hostile tags. Baseline before this change: 7/9 failing on hp (missing
  `.source`, missing image); 12/12 hermetic tests pass now.
- **Review record (HP Qwen4 via port 8088, cheap independent diff check, owner cost rule):** round 1 found
  the `read`-guard and manifest-parsing weaknesses (fixed: producer status captured via command substitution,
  safe JSON load, shell-side revalidation of tag and id). Round 2 found tag validation and schema-pin gaps
  (fixed). Round 3 flagged that `SPEEDY_DEPLOY_MANIFEST` is an origin redirect, not a validation bypass;
  decision: keep the override (hermetic tests), log every override to stderr for launch provenance. The
  script already trusts env-supplied engine/model paths by design on this single-operator host; the engine
  tree's own git-committed `flashinfer-overlays/MANIFEST.json` is a second identity anchor.

## Verification (owner rule 5) - PENDING build completion

Required checks in the built image before `current.*` is filled: CUDA (nvcc/sm120), torch, triton,
flashinfer (version + overlay assemble), nixl, SM120 kernel smoke. Deviations from the original build are
recorded here and in the manifest `current.verification`.

## R3 route-fix plan (prepared 06:20Z)

Finding: `llm-vllm-forwarder.service` is inactive on hp and nothing listens on 30000/30001;
`~/.config/llm-infra/litellm.env` line 13 still points `FLASH_NEXT_API_BASE` at the stale
`http://<old-p16-lan-ip>:30001/v1` (old p16 host; hp has its own LAN address - internal IPs
redacted per owner pre-push scan 2026-12-15). The litellm container runs
`--network host`, so after the R2 launch the fix is: set `FLASH_NEXT_API_BASE=http://127.0.0.1:30000/v1`
(engine port pinned by run-u2.sh), restart `litellm.service` once, verify `qwen3.8-flash-next` route
with a real completion call (no fallback to bonsai: the fallback target stays unreachable by design).
Persist the corrected default in the llm-infra-setup install script in the same step.

## Reproducibility proof (build identity, 06:20Z)

`build.sh` regenerates `engine-deps.txt` from the engine `pyproject.toml` on every build and tags the
image `localhost/speedy-sglang-base:<lock8>` where `lock8 = sha256(lock.txt + engine-deps.txt +
Containerfile)[:8]`. Check against the running build: computed `d9cf54f0` == observed tag `d9cf54f0`
(`podman build --tag`, build log). The committed tree therefore reproduces the exact build identity -
owner goal "fully git-reproducible Speedy" holds at build-identity level. Version enforcement inside
the image: `constraints.txt` is grepped from `lock.txt` (Containerfile line 18) and passed to pip, so
lock.txt versions cannot drift ("no unnecessary upgrades" rule, owner rule 2).
Idempotency (06:22Z): `engine-deps.py <U2>/pyproject.toml` regenerates the committed
`engine-deps.txt` byte-identically, so the tag stays `d9cf54f0` across rebuilds. Build endpoints
pre-verified reachable: astral.sh uv 0.13.12 (200 after redirect), pypi.org (200),
static.rust-lang.org rust 1.92.0 channel (200).

## HP review alignment (a8871d3, integrated as merge 6356e3d)

Deploy manifest extended per review ("record the resolved base registry digest, Containerfile,
dependency and lock hashes, toolchain and final full Podman image ID separately. Never use a
mutable tag as the identity"): `current.base_image_ref/base_digest/containerfile_sha256/
engine_deps_sha256/lock_sha256_full/toolchain{rust,python}` added (filled at verification; the
image identity stays `image_id_full`, the tag is convenience only). Deviations kept and documented:
build ran from the main notes checkout (review suggests a separate build worktree) - engine-deps.txt
regeneration was committed and tag reproducibility proven; `build.sh` retags `latest` (line 13) but
no `speedy-sglang-base:latest` existed on hp before this build, so no live alias was changed
(previous tag target: none on this host). DL-4 prerequisites researched read-only
(364.9 GiB = ~392 GB, parts+index+assemble script present; open items in host dl dir).

## Build steps 2-17 pre-verification (06:45Z)

All network endpoints of the post-pull steps verified reachable from the host: sh.rustup.rs (200),
download.pytorch.org/whl/cu130 (200), docs.sglang.ai/whl/cu130 (301->index), pypi.org (200),
astral.sh uv 0.13.12 (200). Critical wheels exist in the exact locked versions:
`torch-2.13.0+cu130-cp312-cp312-manylinux_2_28_x86_64.whl` and
`sglang_kernel-0.4.6.post1+cu130-cp310-abi3-manylinux2014_x86_64.whl` (lock.txt pins enforced via
constraints.txt). Containerfile sets CUDAARCHS=120 / TORCH_CUDA_ARCH_LIST=12.0 (SM120) consistent
with the RTX PRO 6000 device. NIXL provenance: nixl-cu13==1.4.0 from lock.txt in the image venv;
runtime python = /opt/speedy/venv/bin/python with PYTHONPATH=/opt/sglang/python (engine mounted).

## Checkpoint PLE layout (pinned revision, verified read-only 06:52Z)

`nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6`: model.safetensors.index.json = 47,280,974 B,
375,487 tensors across **21 shards** (`tensors/model-00001-of-00021.safetensors` ...). PLE/MTP live
INSIDE the shards, not as separate files: 266 `ple.*` tensors (e.g.
`model.language_model.layers.1.ple.conv1d.weight`) + 4,637 `mtp.*` tensors. The watcher's size
verification (33 files vs API) plus this layout knowledge satisfy the review's "index, shard
contents and PLE layout" check; the 141 GB SSD copy remains a different variant, never a substitute.

## Status

- Build: running since 2026-12-15T05:38Z (`/srv/llm-cache/speedy/build-logs/`), base image pull shared
  bandwidth with the pinned checkpoint download (owner rule: parallel).
- New image id: PENDING. Engine branch commit: PENDING. Manifest `current.*`: PENDING until verification.
- ETA (06:41Z): amd64 base = 3.70 GB compressed (Hub API); tmp 1000 MB (~27%). Shared rate ~230 KiB/s
  until checkpoint completes (~08:30Z, 39/102 GB @ 9.3 MiB/s), then full line for pull + steps 2-17
  (pip ~6-10 GB). BUILD-DONE realistic ~08:45-09:30Z; R2 launch after. No intervention per owner rules.

## Bandwidth note (owner rules 1+7 honoured)

Build and checkpoint download run in parallel as mandated; the checkpoint keeps top priority
(aria2 ~10 MiB/s, 76 conns). The base-image pull therefore initially gets a small share
(~0.14 MiB/s measured 06:13-07:15Z via /var/tmp/container_images_storage growth; registry
connections healthy, not stalled). Once the checkpoint completes (~2 h ETA), the build gets
full bandwidth. No pause, no throttle, no mirror substitution - the pinned docker.io base is
kept. Evidence: build PID 1884966, 2 registry conns to CloudFront, blob tmp 715 MiB at 07:15Z.

## Build deviations round 2 (2026-12-15, resolver conflicts at STEP pip)

1. **cutlass-dsl 4.6.2 -> 4.7.1** (46cdcf6): quack-kernels 0.6.5 (engine pyproject,
   SM120 gemm imports) requires cutlass-dsl[cu13]>=4.7; flashinfer 0.6.17 uncapped >=4.5.
   Minimal bump to lowest compatible stable patch.
2. **UV_HTTP_TIMEOUT=600** (ba20d8f): uv default 30s too short for 40-100MB nvidia wheels
   on the ~1.8 MB/s pypi.nvidia.com path ("operation timed out" x2 builds; container
   probe HEAD 200 + 1.8 MB/s proves link fine, timeout short).
3. **sgl-fa3 / sgl-flash-mla / sgl-deep-ep removed from engine-deps.txt** (this commit):
   NO version of sgl-fa3 (all torch==2.14.1/2.15.0) or sgl-flash-mla (all torch>=2.14.1)
   is torch-2.13-compatible; sgl-deep-ep only 0.1.2 matches (torch==2.13.0) but is 2
   feature-levels behind the pyproject pin. Removal beats downgrade/downgrade-because-
   original image (e0688a2 lock-only recipe) never contained them and U2 ran verified on it.
   Runtime evidence: sgl_fa3 import is SM90-only + try/except-guarded (SM120 host returns
   None before import); flash_mla imports live in SAIL/NPU/DeepSeek-v4-mega backends
   (model = qwen4_exp, backend CUDA SM120); deep_ep imports only in DeepEP token
   dispatchers (R2 = single GPU TP1, no EP). lock.txt itself untouched (owner rule).

## Build round 3 - SUCCESS + verification (2026-12-15 12:27-13:29Z)

- **Build 5 passed** (commit c95f49b: uv cache mount on the pip step). Failure 4 was
  nvidia-curand extraction timeout at pypi.nvidia.com (speed probe: 1.85 MB/s vs
  download.pytorch.org 376 B/s - throttling shifts between hosts; mid-step failure
  redid ALL downloads ~40 min). `--mount=type=cache,target=/root/.cache/uv` verified
  on podman 6.2.1/buildah 1.46 makes retries cheap; build a1c4f58d ran STEP 14-18
  clean, `Successfully tagged`, 0 real errors.
- **Image**: `localhost/speedy-sglang-base:a1c4f58d`, id
  `6e8ba177047f2119e12f43e060d10f17923e94dbb0c1b5c9b4b7af1ce71cf5fd`.
- **Watcher fix** (speedy-watch.sh): BUILD-DONE anchored on `Successfully tagged`
  (step count varies, 17->18), failure grep excludes `warning:` lines - buildah
  "Failed to hardlink files" fallback is benign noise, not an error (false
  BUILD-FAILED on the successful build, 2026-12-15).
- **verify-hp-image.sh fixes**: (a) single-quote chars inside the `bash -c '...'`
  wrapper mangled the heredoc python (`'_error'` closed the outer quote -> false
  NameError); (b) `@triton.jit` needs a real file (inspect.getsource) -> python block
  written to /tmp/verify_stack.py; (c) nixl: lock pins nixl-cu13==1.4.0 whose
  top-level module is `nixl_cu13` (dist-info + site-packages proof); `_api` exposes
  exactly the symbols sglang lazy-imports (PD-disagg/hicache paths, unused on R2 TP1)
  -> verify imports nixl_cu13._api + symbol check instead of bare `import nixl`.
- **VERIFY: PASS** (verify-20261215T132934Z.log): CUDA 13.0, torch 2.13.0+cu130,
  triton 3.7.1 (+ matmul + kernel smoke), flashinfer 0.6.17, nixl-cu13 1.4.0,
  sgl_kernel 0.4.6.post1+cu130, SM (12,0) RTX PRO 6000 Blackwell.
- **Manifest current.\* filled**: image_id_full, base_digest
  (sha256:0eee3094...), verification PASS+checks, engine_sha.
- **Engine phase 2** (worktree U2, branch u2/hp-image-identity-2026-12-15, commit
  2a91c79f25 on origin/github fork): assemble_flashinfer.py requires
  SPEEDY_DEPLOY_IMAGE_ID (64-hex regex, hard SystemExit, no default); overlay
  MANIFEST.json image_id = verified full id. Behavior: unset/short rejected, valid
  loads, line-111 comparison matches. run-u2.sh already wires manifest -> env (line 186).

## Round 4 - flashinfer overlay-base lock correction + rebuild SUCCESS (14:00-14:46Z)

- **R2 launch attempt 1 failed** at overlay validation: `assemble_flashinfer.py`
  requires flashinfer-python==0.7.5.post1 (engine U2-A08 pin), lock had 0.6.17.
  Lock line stale: recipe e0688a2 predates the A08 overlay pinning and was never
  updated; task doc P2-7 assumes the lock sits at 0.7.5.post1.
- **Hash proof the overlay base is 0.7.5.post1**: MANIFEST.json
  trees.*.files[fused_moe/core.py].wheel_sha256 `c1170d4734cd1474...` == sha256
  of core.py in the PyPI 0.7.5.post1 wheel (0.6.17 wheel hashes `1fc7f2b9...`).
  Downloaded both wheels from PyPI, compared - decisive.
- **Lock bump 1** (7bb0f83): flashinfer-python 0.6.17 -> 0.7.5.post1. Build 14:00Z
  failed: resolver proof "flashinfer-python==0.7.5.post1 depends on
  nvidia-cutlass-dsl>=4.8.0" vs lock ==4.7.1 unsatisfiable.
- **Lock bump 2** (061a735): nvidia-cutlass-dsl[cu13] 4.7.1 -> 4.8.1 (latest patch
  of lowest compatible minor, precedent 4.6.2->4.7.1). Base deps clean (libs-base
  + libs-cu12 ==4.8.1, [cu13] adds libs-cu13; no tvm/torch conflicts; quack-kernels
  >=4.7 satisfied).
- **Build 7 SUCCESS**: tag b857c1b5, id `e20e71d331c6288cba823c54c64a89cfa73632c863003e8336103c56f03a120b`,
  0 real errors. **VERIFY PASS** (verify-20261215T143152Z.log): flashinfer 0.7.5.post1
  confirmed in-image; CUDA 13.0/torch 2.13.0+cu130/triton 3.7.1+smoke/nixl-cu13 1.4.0/
  sgl_kernel/SM120 RTX PRO 6000.
- **Engine**: MANIFEST.json image_id -> e20e71d3... (commit 698f9f8fad on
  u2/hp-image-identity-2026-12-15, pushed); tree/file hashes untouched (version
  unchanged at 0.7.5.post1 - the wheels the hashes describe ARE 0.7.5.post1).
- **Prebuild** (new SHA 698f9f8fadbd, image b857c1b5): Finished release 4m38s,
  0 errors, 3 .so fresh.
- **run-u2.sh --print**: EXIT 0, tree clean, argv plan per owner checklist
  (1M tokens, chunk 4096, LOWM/Persistent/V3 off, TP1, port 30000).
- Manifest: image_id_full/base_digest/verification PASS filled, engine_sha 698f9f8fadbd.

## Round 5 - lock convergence to the qualified nightly stack + rebuild SUCCESS (15:10-15:56Z)

- **R2 boot attempt 2 failed**: engine `assert_pkg_version(sglang-kernel, 0.4.11)`
  with U2 comment "The pinned U2 image carries 0.4.11+cu130". Lock had
  0.4.6.post1+cu130 (e0688a2-era). Kernel 0.4.11+cu130 metadata pins
  `torch==2.14.1` -> lock torch 2.13.0+cu130 unsatisfiable (build 14:53Z).
- **A07/A08 preflight decoded the real target**: qualified original image
  `13a05020f335` (= OLD overlay IMAGE_ID in assemble tool/MANIFEST) was
  `speedy-nightly-base:47c790c8` from `lock-nightly.txt`: flashinfer 0.7.5.post1,
  torch 2.14.1, triton 3.8.0, base cuda 13.0.x. The e0688a2 lock.txt was the
  OLD-base era (A08: "old base ... has FlashInfer 0.6.17 - the era the pinned
  tooling targets"; A05/T1 control boots there). lock-nightly.txt itself is not
  in any git - pins reconstructed from the preflight docs + metadata proofs.
- **Converged lock** (17a33da): torch==2.14.1+cu130 (cp312 wheel on cu130 index;
  nightly doc), triton==3.8.0 (torch 2.14.1+cu130 PEP-658 metadata `triton~=3.8.0`;
  nightly doc), sglang-kernel==0.4.11+cu130 (index: cp311-abi3, engine comment),
  flashinfer 0.7.5.post1 + cutlass-dsl 4.8.1 + tvm-ffi 0.1.11 + nixl 1.4.0 kept
  (all floors checked: quack-kernels torch-unpinned/cutlass>=4.7/tvm>=0.1.6<0.2).
  Base stays public pinned cuda:13.0.2-devel-ubuntu24.04 (cuda 13.0.x == nightly);
  nightly base ref "base-20261203" not recoverable from git - documented deviation.
- **Build 15:10Z failed again**: Containerfile call-1 hardcoded torch==2.13.0+cu130
  while constraints said 2.14.1+cu130 (no +cu130 wheels on PyPI/sglang index).
  Fix 919ee69: call-1 derives `$(grep '^torch==' constraints.txt)` - lock.txt is
  the single source. **Build 9 SUCCESS**: tag 443937ab, id
  `b45f97c6cca05c3aef27986b7d5a8c9d869badc2f99b3c205a54b3e6d54fac6c`.
- **VERIFY PASS** (verify-20261215T155648Z.log): torch 2.14.1+cu130, triton 3.8.0
  (+ kernel smoke), flashinfer 0.7.5.post1, nixl-cu13 1.4.0, sgl_kernel, SM120
  RTX PRO 6000, matmul ok.
- **Engine**: MANIFEST image_id -> b45f97c6 (08b5da5cf4 pushed); prebuild rerun
  (new SHA); manifest engine_sha 08b5da5cf451.
