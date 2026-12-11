#!/usr/bin/env bash
# Launch the unmodified HyperBurst donor (flash-next-fast) as the U2-DONOR-AB
# control arm: container speedy-prod, port 30000, same GPU/device/lock rules as
# run-u2.sh. Venv from tools/hb-donor-build.sh. Edition and CONC per owner
# review: normal (strict lossless), CONC=4. DISPLAY_RESERVE_GB=0 like Speedy.
# Usage (caller holds gpu.lock and removed the old container):
#   HB_HICACHE_GB=32 container/run-hb-donor.sh
set -euo pipefail
TREE=${HB_TREE:-/srv/community-repos/speedy-wt/HB-31d982ca}
SHA=$(git -C "$TREE" rev-parse HEAD)
[ "${HB_EXPECT_SHA:-}" = "$SHA" ] || { echo "HB_EXPECT_SHA must equal $SHA" >&2; exit 2; }
[ -z "$(git -C "$TREE" status --porcelain --untracked-files=no)" ] || { echo "donor tree modified" >&2; exit 2; }
ROOT=/srv/llm-cache/speedy/hb-donor/${SHA:0:12}
VENV=$ROOT/venv
MODEL=${HB_MODEL:-/srv/llm-models/Qwen3.8-Flash-Next-NVFP4}
NAME=speedy-prod; PORT=30000; IMAGE=13a05020f335
DEVICE=${SPEEDY_DEVICE:-nvidia.com/gpu=GPU-780d3589-9811-40ec-db66-93a9146697f3}
CACHE=$ROOT/cache
RUNDIR=/srv/llm-cache/speedy/u2-logs/run-hb-${SHA:0:12}-$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p "$RUNDIR" "$CACHE"/{home,tmp,jit,fi,triton,inductor,cuda,xdg}
podman container exists "$NAME" && { echo "$NAME exists" >&2; exit 2; }
printf 'launch_time=%s\ndonor_sha=%s\nmodel=%s\nedition=normal\nconc=4\nhicache_gb=%s\nimage=%s\n' \
  "$(date -u +%FT%TZ)" "$SHA" "$MODEL" "${HB_HICACHE_GB:-32}" "$IMAGE" > "$RUNDIR/launch.env"
cp "$ROOT/build-identity.txt" "$RUNDIR/" 2>/dev/null || true
podman run --name "$NAME" -d 9>&- -w "$TREE" --network host --security-opt label=disable \
  --device "$DEVICE" -v "$TREE:$TREE:ro" -v "$VENV:$VENV:ro" -v "$MODEL:$MODEL:ro" -v "$CACHE:$CACHE:rw" \
  -e PATH="$VENV/bin:/usr/local/cuda/bin:/usr/bin:/bin" -e VIRTUAL_ENV="$VENV" -e UV_PYTHON="$VENV/bin/python" \
  -e HOME="$CACHE/home" -e TMPDIR="$CACHE/tmp" -e XDG_CACHE_HOME="$CACHE/xdg" \
  -e SGLANG_JIT_CACHE_DIR="$CACHE/jit" -e FLASHINFER_WORKSPACE_BASE="$CACHE/fi" \
  -e TRITON_CACHE_DIR="$CACHE/triton" -e TORCHINDUCTOR_CACHE_DIR="$CACHE/inductor" -e CUDA_CACHE_PATH="$CACHE/cuda" \
  -e TARGET_MODEL="$MODEL" -e PORT="$PORT" -e CONC=4 -e FLASH_NEXT_EDITION=normal \
  -e DISPLAY_RESERVE_GB=0 -e FLASH_NEXT_HICACHE_GB="${HB_HICACHE_GB:-32}" -e MAX_JOBS=8 \
  "$IMAGE" bash "$TREE/serve-fast.sh" wa > "$RUNDIR/container.id"
nohup podman logs --timestamps -f "$NAME" 9>&- >> "$RUNDIR/server.log" 2>&1 &
ok=0; t0=$(date +%s)
while :; do
  curl -sf "http://127.0.0.1:$PORT/health" >/dev/null 2>&1 && { ok=1; break; }
  podman inspect "$NAME" --format '{{.State.Running}}' 2>/dev/null | grep -q true || break
  [ $(( $(date +%s) - t0 )) -le "${HB_BOOT_TIMEOUT:-5400}" ] || break
  sleep 2
done
podman inspect "$NAME" > "$RUNDIR/inspect.json" 2>/dev/null || true
grep -m2 'KV Cache is allocated\|max_total_num_tokens' "$RUNDIR/server.log" || true
echo "$NAME run=$RUNDIR boot=$([ $ok = 1 ] && echo ok || echo FAILED)"
[ $ok = 1 ]
