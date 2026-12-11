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
[ -z "${HB_MODEL_REV:-}" ] || [ "$HB_MODEL_REV" = "$MODEL_REV" ] || {
  echo "HB_MODEL_REV must equal $MODEL_REV" >&2; exit 2;
}
[ -d "$MODEL" ] || { echo "donor model missing: $MODEL" >&2; exit 2; }
[ -z "$(find "$MODEL/.cache/huggingface/download" -type f -name '*.incomplete' -print -quit 2>/dev/null)" ] || {
  echo "donor model download is incomplete: $MODEL" >&2; exit 2;
}
[ -z "$(find "$MODEL" -xtype l -print -quit)" ] || {
  echo "donor model has broken symlinks: $MODEL" >&2; exit 2;
}
mapfile -t MODEL_REVS < <(find "$MODEL/.cache/huggingface/download" -type f -name '*.metadata' -exec head -qn1 {} + 2>/dev/null | sort -u)
[ "${#MODEL_REVS[@]}" -eq 1 ] && [ "${MODEL_REVS[0]}" = "$MODEL_REV" ] || {
  echo "donor model revision mismatch: expected $MODEL_REV found ${MODEL_REVS[*]:-none}" >&2
  exit 2
}
NAME=speedy-prod; PORT=30000; IMAGE=13a05020f335
[ "$(podman image inspect "$IMAGE" --format '{{.Id}}')" = "$IMAGE_ID" ] || {
  echo "image ID mismatch for $IMAGE" >&2; exit 2;
}
[ "$(podman image inspect "$IMAGE" --format '{{index .RepoDigests 0}}' 2>/dev/null)" = "localhost/speedy-nightly-base@${IMAGE_DIGEST}" ] || {
  echo "image digest mismatch for $IMAGE" >&2; exit 2;
}
[ -x "$VENV/bin/python" ] || { echo "donor venv missing: $VENV" >&2; exit 2; }
[ "$(sha256sum "$ROOT/hb-donor-requirements.lock" 2>/dev/null | cut -d' ' -f1)" = "$LOCK_SHA" ] || {
  echo "donor requirements lock mismatch" >&2; exit 2;
}
[ "$(cut -d' ' -f1 "$ROOT/requirements-lock.sha256" 2>/dev/null)" = "$LOCK_SHA" ] || {
  echo "donor build did not record the approved requirements lock" >&2; exit 2;
}
[ -s "$ROOT/requirements.lock" ] || { echo "donor resolved package manifest missing" >&2; exit 2; }
DEVICE=${SPEEDY_DEVICE:-nvidia.com/gpu=GPU-780d3589-9811-40ec-db66-93a9146697f3}
CACHE=$ROOT/cache
RUNDIR=/srv/llm-cache/speedy/u2-logs/run-hb-${SHA:0:12}-$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p "$RUNDIR" "$CACHE"/{home,tmp,jit,fi,triton,inductor,cuda,xdg}
exec 8>/srv/llm-cache/speedy/gpu.lock
flock -n 8 || { echo "GPU lock is busy" >&2; exit 2; }
podman container exists "$NAME" && { echo "$NAME exists" >&2; exit 2; }
if ss -ltnH "sport = :$PORT" | grep -q .; then
  echo "port $PORT is already listening" >&2; exit 2
fi
printf 'launch_time=%s\ndonor_sha=%s\nmodel=%s\nmodel_revision=%s\nedition=normal\nconc=4\nhicache_gb=%s\nmax_total_tokens=1000000\nimage=%s\nimage_id=%s\nimage_digest=%s\n' \
  "$(date -u +%FT%TZ)" "$SHA" "$MODEL" "$MODEL_REV" "$HICACHE_GB" \
  "$IMAGE" "$IMAGE_ID" "$IMAGE_DIGEST" > "$RUNDIR/launch.env"
cp "$ROOT/build-identity.txt" "$RUNDIR/" 2>/dev/null || true

podman run --rm --network none --security-opt label=disable \
  -v "$SOURCE:$SOURCE:ro" -v "$VENV:$VENV:ro" -v "$MODEL:$MODEL:ro" -v "$CACHE:$CACHE:rw" \
  -e PATH="$VENV/bin:/usr/local/cuda/bin:/usr/bin:/bin" -e VIRTUAL_ENV="$VENV" \
  -e HOME="$CACHE/home" -e TMPDIR="$CACHE/tmp" -e XDG_CACHE_HOME="$CACHE/xdg" \
  -e TARGET_MODEL="$MODEL" -e PORT="$PORT" -e CONC=4 -e FLASH_NEXT_EDITION=normal \
  -e DISPLAY_RESERVE_GB=0 -e FLASH_NEXT_HICACHE_GB="$HICACHE_GB" \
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
  -e MAX_TOTAL_TOKENS=1000000 -e MAX_JOBS=8 \
  "$IMAGE" bash "$SOURCE/serve-fast.sh" wa > "$RUNDIR/container.id"
nohup podman logs --timestamps -f "$NAME" 8>&- >> "$RUNDIR/server.log" 2>&1 &
# The keepalive deliberately inherits fd 8 and therefore the advisory flock. Closing
# fd 8 in the container is required; duplicating 8 into this process is what keeps
# the lock alive after the launcher exits. Record the PID for post-boot diagnosis.
nohup bash -c 'printf "%s\n" "$$" > "$2"; while podman inspect "$1" --format "{{.State.Running}}" 2>/dev/null | grep -qx true; do sleep 10; done' _ "$NAME" "$RUNDIR/lock-keeper.pid" 8>&8 >/dev/null 2>&1 &
ok=0; t0=$(date +%s)
while :; do
  curl -sf "http://127.0.0.1:$PORT/health" >/dev/null 2>&1 && { ok=1; break; }
  podman inspect "$NAME" --format '{{.State.Running}}' 2>/dev/null | grep -q true || break
  [ $(( $(date +%s) - t0 )) -le "${HB_BOOT_TIMEOUT:-5400}" ] || break
  sleep 2
done
podman inspect "$NAME" > "$RUNDIR/inspect.json" 2>/dev/null || true
if [ "$ok" = 1 ]; then
  deadline=$(( $(date +%s) + 300 )); min_kv=""
  while [ "$(date +%s)" -lt "$deadline" ]; do
    min_kv=$(sed -n 's/.*KV Cache is allocated.*#tokens: \([0-9][0-9]*\).*/\1/p' \
      "$RUNDIR/server.log" 2>/dev/null | sort -n | head -1)
    [ -n "$min_kv" ] && break
    podman inspect "$NAME" --format '{{.State.Running}}' 2>/dev/null | grep -q true || break
    sleep 2
  done
  grep -m2 'KV Cache is allocated\|max_total_num_tokens' "$RUNDIR/server.log" 2>/dev/null || true
  [ -n "$min_kv" ] && [ "$min_kv" -ge 1000000 ] || {
    echo "donor KV gate below 1000000 tokens or log marker missing: ${min_kv:-missing}" >&2
    ok=0
  }
fi
if [ "$ok" = 1 ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/.."
  python3 "$SCRIPT_DIR/tools/hb-donor-warmup.py" \
    --output "$RUNDIR/warmup.json" --timeout "${HB_WARMUP_TIMEOUT:-1800}" || ok=0
fi
echo "$NAME run=$RUNDIR boot=$([ $ok = 1 ] && echo ok || echo FAILED)"
if [ "$ok" != 1 ]; then
  podman stop -t 30 "$NAME" >/dev/null 2>&1 || true
  podman rm -f "$NAME" >/dev/null 2>&1 || true
  exit 1
fi
