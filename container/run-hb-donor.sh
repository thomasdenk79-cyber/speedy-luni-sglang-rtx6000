#!/usr/bin/env bash
# Launch the unmodified HyperBurst donor (flash-next-fast) as the U2-DONOR-AB
# control arm: container speedy-prod, port 30000, same GPU/device/lock rules as
# run-u2.sh. Venv from tools/hb-donor-build.sh. Edition and CONC per owner
# review: normal (strict lossless), CONC=4. DISPLAY_RESERVE_GB=0 like Speedy.
# Usage (caller holds gpu.lock and removed the old container):
#   HB_HICACHE_GB=32 container/run-hb-donor.sh
set -euo pipefail
TREE=${HB_TREE:-/srv/community-repos/speedy-wt/HB-31d982ca}
DONOR_SHA=31d982ca5e5252ea49348dabae8688f663aa30fb
IMAGE_ID=13a05020f335f5633be2da5b59b53bf73af6f111d4444e2909019ae0e6ebffc8
IMAGE_DIGEST=sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a
LOCK_SHA=383b913503e90574242dfa347b66c226a75fec6e1186a6e46aed29a7ee107f96
SHA=$(git -C "$TREE" rev-parse HEAD)
[ "$SHA" = "$DONOR_SHA" ] || { echo "donor SHA must equal $DONOR_SHA, got $SHA" >&2; exit 2; }
if [ -n "${HB_EXPECT_SHA:-}" ] && [ "$HB_EXPECT_SHA" != "$SHA" ]; then
  echo "HB_EXPECT_SHA must equal $SHA" >&2; exit 2
fi
[ -z "$(git -C "$TREE" status --porcelain --untracked-files=no)" ] || { echo "donor tree modified" >&2; exit 2; }
[ -z "${HB_EXTRA_ARGS:-}" ] || { echo "HB_EXTRA_ARGS is not allowed for the controlled donor profile" >&2; exit 2; }
HICACHE_GB=${HB_HICACHE_GB:-32}
[ "$HICACHE_GB" = 32 ] || { echo "HB_HICACHE_GB must equal 32" >&2; exit 2; }
[ -z "${HB_WA_MEM_FRACTION:-}" ] || [ "$HB_WA_MEM_FRACTION" = 0.99 ] || {
  echo "HB_WA_MEM_FRACTION must equal 0.99" >&2; exit 2;
}
ROOT=/srv/llm-cache/speedy/hb-donor/${SHA:0:12}-clean
VENV=$ROOT/venv
SOURCE=$ROOT/source
[ "$(cat "$ROOT/source.donor-sha" 2>/dev/null)" = "$SHA" ] || {
  echo "clean donor build missing or source SHA mismatch: run tools/hb-donor-build.sh" >&2; exit 2;
}
MODEL=/srv/llm-models/Qwen3.8-Flash-Next-NVFP4-7b719225
[ -z "${HB_MODEL:-}" ] || [ "$HB_MODEL" = "$MODEL" ] || {
  echo "HB_MODEL must equal $MODEL" >&2; exit 2;
}
MODEL_REV=7b719225242aacd3dbd3f9407468c2ee9a9d2594
MODEL_FILE_COUNT=419
MODEL_BYTES=135253622894
MODEL_MANIFEST_SHA=114a76dd33f6f5ba1f7422df0ec31c3a1b6b1e0acb577a63e8d9193030b441e8
[ -z "${HB_MODEL_REV:-}" ] || [ "$HB_MODEL_REV" = "$MODEL_REV" ] || {
  echo "HB_MODEL_REV must equal $MODEL_REV" >&2; exit 2;
}
[ -d "$MODEL" ] || { echo "donor model missing: $MODEL" >&2; exit 2; }
NAME=speedy-prod; PORT=30000; IMAGE=13a05020f335
[ "$(podman image inspect "$IMAGE" --format '{{.Id}}')" = "$IMAGE_ID" ] || {
  echo "image ID mismatch for $IMAGE" >&2; exit 2;
}
[ "$(podman image inspect "$IMAGE" --format '{{index .RepoDigests 0}}' 2>/dev/null)" = "localhost/speedy-nightly-base@${IMAGE_DIGEST}" ] || {
  echo "image digest mismatch for $IMAGE" >&2; exit 2;
}
# uv records the base image's interpreter as an absolute /root symlink. It is
# intentionally unresolved on the host and becomes valid inside the pinned image;
# the resolved-profile dry run below is the authoritative executability check.
[ -L "$VENV/bin/python" ] && [ -L "$VENV/bin/python3" ] || {
  echo "donor venv interpreter links missing: $VENV" >&2; exit 2;
}
[ "$(sha256sum "$ROOT/hb-donor-requirements.lock" 2>/dev/null | cut -d' ' -f1)" = "$LOCK_SHA" ] || {
  echo "donor requirements lock mismatch" >&2; exit 2;
}
[ "$(cut -d' ' -f1 "$ROOT/requirements-lock.sha256" 2>/dev/null)" = "$LOCK_SHA" ] || {
  echo "donor build did not record the approved requirements lock" >&2; exit 2;
}
[ -s "$ROOT/requirements.lock" ] || { echo "donor resolved package manifest missing" >&2; exit 2; }
DEVICE=${SPEEDY_DEVICE:-nvidia.com/gpu=GPU-780d3589-9811-40ec-db66-93a9146697f3}
# The advisory GPU lock only coordinates launchers that honour it. Fail closed
# when another engine or tool already owns a compute context, so a controlled
# donor boot cannot silently share the single RTX PRO 6000. Check once before
# expensive checkpoint work and again after acquiring the lock: a non-locking
# local engine can start during the first window. Scope the busy check to the
# target GPU: a compute context on another GPU (for example the review server)
# must not block the donor. An unparsable device spec keeps the strict global
# check, and any nvidia-smi failure stays fail-closed.
TARGET_GPU_UUID=${DEVICE#nvidia.com/gpu=}
case $TARGET_GPU_UUID in
  GPU-*) ;;
  *) TARGET_GPU_UUID="" ;;
esac
gpu_compute_apps() {
  if [ -n "$TARGET_GPU_UUID" ]; then
    local query
    query=$(nvidia-smi --query-compute-apps=gpu_uuid,pid,process_name,used_memory \
      --format=csv,noheader,nounits 2>/dev/null) || return $?
    printf '%s\n' "$query" | awk -F', *' -v target="$TARGET_GPU_UUID" '$1 == target'
    return
  fi
  nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader,nounits 2>/dev/null
}
require_idle_gpu() {
  local stage="$1"
  local gpu_apps
  if ! gpu_apps=$(gpu_compute_apps); then
    echo "cannot query GPU compute processes at $stage" >&2
    exit 2
  fi
  if [ -n "$gpu_apps" ]; then
    echo "GPU has active compute processes at $stage; refusing donor launch:" >&2
    printf '%s\n' "$gpu_apps" >&2
    exit 2
  fi
}
require_idle_gpu pre-launch
CACHE=$ROOT/cache
RUNDIR=/srv/llm-cache/speedy/u2-logs/run-hb-${SHA:0:12}-$(date -u +%Y%m%dT%H%M%SZ)
SCRIPT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$RUNDIR" "$CACHE"/{home,tmp,jit,fi,triton,inductor,cuda,xdg}
LOG_FID=""
KEEPER_PID=""
BOOT_COMPLETE=0
cleanup_donor_background() {
  local status=$?
  # A successful launch intentionally leaves the lock holder and log follower
  # alive for the container lifetime. On any early or failed exit, remove the
  # container first; release the lock only after it is gone, so another launcher
  # cannot start on the same GPU while this donor still owns a compute context.
  if [ "$BOOT_COMPLETE" != 1 ]; then
    if [ -n "$LOG_FID" ] && kill -0 "$LOG_FID" 2>/dev/null; then
      kill "$LOG_FID" 2>/dev/null || true
    fi
    podman stop -t 30 "$NAME" >/dev/null 2>&1 || true
    if podman rm -f "$NAME" >/dev/null 2>&1; then
      if [ -n "$KEEPER_PID" ] && kill -0 "$KEEPER_PID" 2>/dev/null; then
        kill "$KEEPER_PID" 2>/dev/null || true
      fi
    fi
  fi
  return "$status"
}
trap cleanup_donor_background EXIT
python3 "$SCRIPT_ROOT/tools/hb-donor-checkpoint.py" \
  --model "$MODEL" --revision "$MODEL_REV" \
  --expected-count "$MODEL_FILE_COUNT" --expected-bytes "$MODEL_BYTES" \
  --expected-manifest-sha256 "$MODEL_MANIFEST_SHA" \
  --output "$RUNDIR/checkpoint-manifest.json"
exec 8>/srv/llm-cache/speedy/gpu.lock
flock -n 8 || { echo "GPU lock is busy" >&2; exit 2; }
require_idle_gpu post-lock
podman container exists "$NAME" && { echo "$NAME exists" >&2; exit 2; }
if ss -ltnH "sport = :$PORT" | grep -q .; then
  echo "port $PORT is already listening" >&2; exit 2
fi
printf 'launch_time=%s\ndonor_sha=%s\nmodel=%s\nmodel_revision=%s\nedition=normal\nconc=4\nhicache_gb=%s\nmax_total_tokens=1000000\nwa_mem_fraction=0.99\nimage=%s\nimage_id=%s\nimage_digest=%s\n' \
  "$(date -u +%FT%TZ)" "$SHA" "$MODEL" "$MODEL_REV" "$HICACHE_GB" \
  "$IMAGE" "$IMAGE_ID" "$IMAGE_DIGEST" > "$RUNDIR/launch.env"
cp "$ROOT/build-identity.txt" "$RUNDIR/" 2>/dev/null || true

podman run --rm --network none --security-opt label=disable \
  -v "$SOURCE:$SOURCE:ro" -v "$VENV:$VENV:ro" -v "$MODEL:$MODEL:ro" -v "$CACHE:$CACHE:rw" \
  -e PATH="$VENV/bin:/usr/local/cuda/bin:/usr/bin:/bin" -e VIRTUAL_ENV="$VENV" \
  -e HOME="$CACHE/home" -e TMPDIR="$CACHE/tmp" -e XDG_CACHE_HOME="$CACHE/xdg" \
  -e TARGET_MODEL="$MODEL" -e PORT="$PORT" -e CONC=4 -e FLASH_NEXT_EDITION=normal \
  -e DISPLAY_RESERVE_GB=0 -e FLASH_NEXT_HICACHE_GB="$HICACHE_GB" \
  -e WA_MEM_FRACTION=0.99 -e MEM_FRACTION=0.99 \
  -e MAX_TOTAL_TOKENS=1000000 "$IMAGE" \
  bash "$SOURCE/serve-fast.sh" wa --print > "$RUNDIR/resolved-print.json"
python3 - "$RUNDIR/resolved-print.json" <<'PY'
import json
import sys

resolved = json.load(open(sys.argv[1], encoding="utf-8"))
argv = resolved.get("argv") or []
env = resolved.get("env") or {}
expected = {
    "--max-total-tokens": "1000000",
    "--max-running-requests": "4",
    "--hicache-size": "32",
    "--mem-fraction-static": "0.99",
}
for flag, value in expected.items():
    values = [argv[index + 1] for index, item in enumerate(argv[:-1]) if item == flag]
    if not values or any(item != value for item in values):
        raise SystemExit(f"donor resolved profile mismatch: {flag}={values} expected {value}")
if env.get("CONC") != "4" or env.get("FLASH_NEXT_EDITION") != "normal":
    raise SystemExit("donor resolved edition/concurrency mismatch")
PY
podman run --name "$NAME" -d 8>&- -w "$SOURCE" --network host --security-opt label=disable \
  --device "$DEVICE" -v "$SOURCE:$SOURCE:ro" -v "$VENV:$VENV:ro" -v "$MODEL:$MODEL:ro" -v "$CACHE:$CACHE:rw" \
  -e PATH="$VENV/bin:/usr/local/cuda/bin:/usr/bin:/bin" -e VIRTUAL_ENV="$VENV" -e UV_PYTHON="$VENV/bin/python" \
  -e HOME="$CACHE/home" -e TMPDIR="$CACHE/tmp" -e XDG_CACHE_HOME="$CACHE/xdg" \
  -e SGLANG_JIT_CACHE_DIR="$CACHE/jit" -e FLASHINFER_WORKSPACE_BASE="$CACHE/fi" \
  -e TRITON_CACHE_DIR="$CACHE/triton" -e TORCHINDUCTOR_CACHE_DIR="$CACHE/inductor" -e CUDA_CACHE_PATH="$CACHE/cuda" \
  -e TARGET_MODEL="$MODEL" -e PORT="$PORT" -e CONC=4 -e FLASH_NEXT_EDITION=normal \
  -e DISPLAY_RESERVE_GB=0 -e FLASH_NEXT_HICACHE_GB="$HICACHE_GB" \
  -e WA_MEM_FRACTION=0.99 -e MEM_FRACTION=0.99 \
  -e MAX_TOTAL_TOKENS=1000000 -e MAX_JOBS=8 \
  "$IMAGE" bash "$SOURCE/serve-fast.sh" wa > "$RUNDIR/container.id"
nohup podman logs --timestamps -f "$NAME" 8>&- >> "$RUNDIR/server.log" 2>&1 &
LOG_FID=$!
container_state() {
  local state
  if state=$(podman inspect "$NAME" --format '{{.State.Running}}' 2>"$RUNDIR/container-inspect.err"); then
    printf '%s\n' "$state"
  else
    printf 'inspect-error\n'
  fi
}
# The keepalive deliberately inherits fd 8 and therefore the advisory flock. Closing
# fd 8 in the container is required; duplicating 8 into this process is what keeps
# the lock alive after the launcher exits. Record the PID for post-boot diagnosis.
# A transient podman inspect failure is not evidence that the container exited;
# only an explicit false state ends the keepalive.
nohup bash -c '
  printf "%s\n" "$$" > "$2"
  while :; do
    state=$(podman inspect "$1" --format "{{.State.Running}}" 2>/dev/null || printf "inspect-error\n")
    [ "$state" = false ] && break
    sleep 10
  done
' _ "$NAME" "$RUNDIR/lock-keeper.pid" 8>&8 >/dev/null 2>&1 &
KEEPER_PID=$!
ok=0; t0=$(date +%s); boot_reason=""; last_state=""
while :; do
  if curl -sf "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
    ok=1
    break
  fi
  state=$(container_state)
  if [ "$state" != "$last_state" ]; then
    printf '%s state=%s\n' "$(date -u +%FT%TZ)" "$state" >> "$RUNDIR/boot-health.log"
    last_state=$state
  fi
  case "$state" in
    true) ;;
    false) boot_reason="container-not-running"; break ;;
    *) boot_reason="container-state-unknown" ;;
  esac
  elapsed=$(( $(date +%s) - t0 ))
  [ "$elapsed" -le "${HB_BOOT_TIMEOUT:-5400}" ] || { boot_reason="boot-timeout"; break; }
  sleep 2
done
printf '%s\n' "$(container_state)" > "$RUNDIR/container.state"
podman inspect "$NAME" > "$RUNDIR/inspect.json" 2>/dev/null || true
if [ "$ok" = 1 ]; then
  deadline=$(( $(date +%s) + 300 )); min_kv=""
  while [ "$(date +%s)" -lt "$deadline" ]; do
    min_kv=$(sed -n 's/.*KV Cache is allocated.*#tokens: \([0-9][0-9]*\).*/\1/p' \
      "$RUNDIR/server.log" 2>/dev/null | sort -n | head -1)
    [ -n "$min_kv" ] && break
    if [ "$(container_state)" = false ]; then
      boot_reason="kv-gate-container-not-running"
      break
    fi
    sleep 2
  done
  grep -m2 'KV Cache is allocated\|max_total_num_tokens' "$RUNDIR/server.log" 2>/dev/null || true
  [ -n "$min_kv" ] && [ "$min_kv" -ge 1000000 ] || {
    echo "donor KV gate below 1000000 tokens or log marker missing: ${min_kv:-missing}" >&2
    ok=0
    [ -n "$boot_reason" ] || boot_reason="kv-gate-failed"
  }
fi
if [ "$ok" = 1 ]; then
  if ! python3 "$SCRIPT_ROOT/tools/hb-donor-warmup.py" \
    --expect-model flash-next \
    --output "$RUNDIR/warmup.json" --timeout "${HB_WARMUP_TIMEOUT:-1800}" \
    >"$RUNDIR/warmup.log" 2>&1; then
    ok=0
    boot_reason="warmup-failed"
    tail -80 "$RUNDIR/warmup.log" >&2 || true
  fi
fi
echo "$NAME run=$RUNDIR boot=$([ $ok = 1 ] && echo ok || echo FAILED)"
if [ "$ok" = 1 ]; then
  BOOT_COMPLETE=1
fi
if [ "$ok" != 1 ]; then
  {
    printf 'boot_reason=%s\n' "${boot_reason:-unknown}"
    printf 'elapsed_seconds=%s\n' "$(( $(date +%s) - t0 ))"
    printf 'boot_timeout=%s\n' "${HB_BOOT_TIMEOUT:-5400}"
    printf 'container_state=%s\n' "$(cat "$RUNDIR/container.state" 2>/dev/null || printf unknown)"
    printf '\n--- container-inspect.err ---\n'
    tail -40 "$RUNDIR/container-inspect.err" 2>/dev/null || true
    printf '\n--- warmup.log tail ---\n'
    tail -80 "$RUNDIR/warmup.log" 2>/dev/null || true
    printf '\n--- server.log tail ---\n'
    tail -160 "$RUNDIR/server.log" 2>/dev/null || true
  } > "$RUNDIR/boot-failure.txt"
  echo "donor boot diagnostics: $RUNDIR/boot-failure.txt" >&2
  podman stop -t 30 "$NAME" >/dev/null 2>&1 || true
  podman rm -f "$NAME" >/dev/null 2>&1 || true
  exit 1
fi
