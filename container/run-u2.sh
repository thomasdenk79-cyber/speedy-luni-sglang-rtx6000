#!/usr/bin/env bash
# U2 test-release launcher. One engine, one container, port 30000.
# Usage: flock -o /srv/llm-cache/speedy/gpu.lock container/run-u2.sh [--print]
set -euo pipefail

ENGINE=${SPEEDY_ENGINE:-/srv/community-repos/speedy-wt/U2}
MODEL=${SPEEDY_MODEL:-/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local}
EXPECT_MODEL=${SPEEDY_EXPECT_MODEL:-/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local}
EXPECT_MODEL_SOURCE=${SPEEDY_EXPECT_MODEL_SOURCE:-nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300}
NAME=${SPEEDY_NAME:-speedy-prod}
PORT=30000
DEVICE=${SPEEDY_DEVICE:-nvidia.com/gpu=GPU-780d3589-9811-40ec-db66-93a9146697f3}
CAKE_FI_REPO=${SPEEDY_CAKE_FLASHINFER_REPO:-/srv/community-repos/flashinfer}
CAKE_FI_REV=${SPEEDY_CAKE_FLASHINFER_REV:-77039051b0be921788dc2784ec41423b558878ec}
ROOT=$(cd "$(dirname "$0")/.." && pwd)
# Image identity is centralized in the versioned deploy manifest (owner decision B
# 2026-12-15, hp rebuild). No hardcoded image id, no fallback: missing or unverified
# manifest identity aborts the launch.
DEPLOY_MANIFEST=${SPEEDY_DEPLOY_MANIFEST:-$ROOT/container/deploy/u2-image-manifest.json}
# The override exists for hermetic tests only. This host is a single-operator box; the
# script already trusts env-supplied engine/model paths by design. The override cannot
# bypass validation, and every use is logged for launch provenance (review 2026-12-15).
if [ -n "${SPEEDY_DEPLOY_MANIFEST:-}" ] && [ "$SPEEDY_DEPLOY_MANIFEST" != "$ROOT/container/deploy/u2-image-manifest.json" ]; then
  echo "run-u2: deploy manifest overridden via SPEEDY_DEPLOY_MANIFEST: $DEPLOY_MANIFEST" >&2
fi

[ "${SPEEDY_PORT:-30000}" = "$PORT" ] || {
  echo "run-u2: port is pinned to 30000" >&2
  exit 2
}
[ "$NAME" = speedy-prod ] || {
  echo "run-u2: container name is pinned to speedy-prod" >&2
  exit 2
}
[ "$MODEL" = "$EXPECT_MODEL" ] || {
  echo "run-u2: model path mismatch: $MODEL != $EXPECT_MODEL" >&2
  exit 2
}
[ "$(cat "$MODEL/.source" 2>/dev/null || true)" = "$EXPECT_MODEL_SOURCE" ] || {
  echo "run-u2: checkpoint provenance mismatch" >&2
  exit 2
}

[ -f "$DEPLOY_MANIFEST" ] || {
  echo "run-u2: deploy manifest missing: $DEPLOY_MANIFEST; build and verify the image first; no fallback is allowed" >&2
  exit 2
}
MANIFEST_IDS=$(python3 - "$DEPLOY_MANIFEST" <<'PY'
import json, re, sys
try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        data = json.load(handle)
except Exception:
    raise SystemExit("deploy manifest unreadable")
if not isinstance(data, dict) or data.get("schema") != "speedy-deploy-image-manifest/1":
    raise SystemExit("deploy manifest schema mismatch")
current = data.get("current")
current = current if isinstance(current, dict) else {}
tag = current.get("image_tag")
full = current.get("image_id_full")
if not isinstance(tag, str) or not tag or not isinstance(full, str) or not re.fullmatch(r"[0-9a-f]{64}", full):
    raise SystemExit("deploy manifest current.image_tag/image_id_full missing or unverified")
print(tag, full)
PY
) || {
  echo "run-u2: deploy manifest carries no verified image identity; no fallback is allowed" >&2
  exit 2
}
# Independent shell-side revalidation of the producer output (defense in depth):
# producer exit status is captured above; the parsed values are re-checked here.
read -r IMAGE IMAGE_ID_FULL <<< "$MANIFEST_IDS" || {
  echo "run-u2: deploy manifest identity invalid after read; no fallback is allowed" >&2
  exit 2
}
[[ "$IMAGE" != -* && "$IMAGE" != *[[:space:]]* && "$IMAGE_ID_FULL" =~ ^[0-9a-f]{64}$ ]] || {
  echo "run-u2: deploy manifest identity invalid after read; no fallback is allowed" >&2
  exit 2
}
IMAGE_ID=$(podman image inspect --format '{{.Id}}' "$IMAGE" 2>/dev/null) || {
  echo "run-u2: required image $IMAGE is missing; no fallback is allowed" >&2
  exit 2
}
# podman 6.x prints .Id as bare 64-hex (older builds prefixed sha256:); normalize,
# the exact 64-hex equality against the verified manifest id stays strict.
IMAGE_ID=${IMAGE_ID#sha256:}
[ "$IMAGE_ID" = "$IMAGE_ID_FULL" ] || {
  echo "run-u2: image $IMAGE has unexpected identity $IMAGE_ID != $IMAGE_ID_FULL" >&2
  exit 2
}

FULL_SHA=$(git -C "$ENGINE" rev-parse HEAD)
SHA=${FULL_SHA:0:12}
if [ "${1:-}" != --print ] && [ "${SPEEDY_EXPECT_SHA:-}" != "$FULL_SHA" ]; then
  echo "run-u2: SPEEDY_EXPECT_SHA must equal the full engine HEAD $FULL_SHA of $ENGINE" >&2
  exit 2
fi
CACHE=/srv/llm-cache/speedy/u2/$SHA
RUNDIR=/srv/llm-cache/speedy/u2-logs/run-$SHA-$(date -u +%Y%m%dT%H%M%SZ)
mkdir -p "$RUNDIR" "$CACHE"/{home,tmp,logs,cake,jit,fi,triton,triton-home,inductor,cute-dsl,cuda,extensions,numba,hf,xdg,sglang,nvfp4}
LAUNCH_TIME=$(date -u +%Y-%m-%dT%H:%M:%S%z)
printf 'launch_time=%s\nsha=%s\nfull_sha=%s\nengine=%s\nimage=%s\n' \
  "$LAUNCH_TIME" "$SHA" "$FULL_SHA" "$ENGINE" "$IMAGE_ID" > "$RUNDIR/launch.env"

ENV_ARR=(
  SPEEDY_SKIP_EXT_CHECK=0
  HOME="$CACHE/home" TMPDIR="$CACHE/tmp" TMP="$CACHE/tmp" TEMP="$CACHE/tmp"
  XDG_CACHE_HOME="$CACHE/xdg" HF_HOME="$CACHE/hf" HF_HUB_CACHE="$CACHE/hf/hub"
  HUGGINGFACE_HUB_CACHE="$CACHE/hf/hub" TRANSFORMERS_CACHE="$CACHE/hf/hub"
  SGLANG_JIT_CACHE_DIR="$CACHE/jit" FLASHINFER_WORKSPACE_BASE="$CACHE/fi"
  TRITON_CACHE_DIR="$CACHE/triton" TRITON_HOME="$CACHE/triton-home"
  TORCHINDUCTOR_CACHE_DIR="$CACHE/inductor" CUDA_CACHE_PATH="$CACHE/cuda"
  TORCH_EXTENSIONS_DIR="$CACHE/extensions" NUMBA_CACHE_DIR="$CACHE/numba"
  SGLANG_NVFP4_CACHE_DIR="$CACHE/nvfp4" SGLANG_CACHE_DIR="$CACHE/sglang"
  CUTE_DSL_CACHE_DIR="$CACHE/cute-dsl"
  SGLANG_ENGINE_SHA="$FULL_SHA"
  SGLANG_TRITON_PRELOAD_RECORD=1 SGLANG_TRITON_PRELOAD_MANIFEST="$CACHE/triton-preload.jsonl"
  TARGET_MODEL="$MODEL" PORT="$PORT" CONC="${SPEEDY_CONC:-8}" PYTHON=/opt/speedy/venv/bin/python
  MAX_TOTAL_TOKENS="${SPEEDY_MAX_TOTAL_TOKENS:-}"
  # Owner qualification profile: headless GPU, no reserved display/runtime buffer.
  # The KV cap is explicit below; any further headroom change requires a measured release.
  DISPLAY_RESERVE_GB="${SPEEDY_DISPLAY_RESERVE_GB:-0}" GPU_MEMORY_GB=95.6
  WA_MEM_FRACTION="${SPEEDY_WA_MEM_FRACTION:-0.92}" FLASH_NEXT_HICACHE_GB=0
  FLASH_NEXT_EDITION=normal OEA=0
  SGLANG_MOE_PRUNE_SINGLETON_TAU=0 SGLANG_MOE_PRUNE_IN_PROLOGUE=0
  SGLANG_GDN_QKVZ_NVFP4=0 SGLANG_HC_MIX2_FP8=0 SGLANG_HC_MIX2=0
  SGLANG_LMHEAD_NVFP4=0 SGLANG_FRONT_TIMING=1
  SGLANG_CUTE_DSL_PERSIST=1 SGLANG_DONOR_SM120_SWIGLU=0
  SGLANG_SM120_LOWM_MOE="${SPEEDY_SM120_LOWM_MOE:-0}"
  SGLANG_SM120_LOWM_MOE_SO="${SPEEDY_SM120_LOWM_MOE_SO:-}"
  SGLANG_SM120_MOE_PERSISTENT="${SPEEDY_SM120_MOE_PERSISTENT:-0}"
  SGLANG_SM120_MOE_PERSISTENT_MAX_M="${SPEEDY_SM120_MOE_PERSISTENT_MAX_M:-8}"
  SGLANG_SM120_MOE_V3="${SPEEDY_SM120_MOE_V3:-0}"
  SGLANG_SM120_MOE_V3_MIN_M="${SPEEDY_SM120_MOE_V3_MIN_M:-16}"
  SGLANG_BOOT_GC_TRACE="${SPEEDY_BOOT_GC_TRACE:-0}"
  LAB_KV_DTYPE=nvfp4 LAB_DRAFT_KV_DTYPE=fp8_e4m3
  SGLANG_QSA_NVFP4_DECODE=cake SGLANG_QSA_NVFP4_SCRATCH=bf16
  SGLANG_QSA_CAKE_PATH="$CACHE/cake" SGLANG_FLASHINFER_MOE_FUSED_FINALIZE=0
  SGLANG_RND_PLE_META=1 MAX_JOBS="${SPEEDY_MAX_JOBS:-2}"
  FLASHINFER_NINJA_JOBS="${SPEEDY_MAX_JOBS:-2}"
  FLASH_NEXT_CHUNK="${SPEEDY_PREFILL_CHUNK:-8192}"
  SGLANG_MTP_EMBED_TABLE="${SPEEDY_MTP_EMBED_TABLE:-1}"
)
PODMAN_ENV=()
for item in "${ENV_ARR[@]}"; do PODMAN_ENV+=(-e "$item"); done
LOWM_MOUNTS=()
if [ -n "${SPEEDY_SM120_LOWM_MOE_SO:-}" ]; then
  [ -f "$SPEEDY_SM120_LOWM_MOE_SO" ] || {
    echo "run-u2: low-M MoE extension is missing: $SPEEDY_SM120_LOWM_MOE_SO" >&2
    exit 2
  }
  LOWM_MOUNTS=(-v "$SPEEDY_SM120_LOWM_MOE_SO:$SPEEDY_SM120_LOWM_MOE_SO:ro")
fi
# Optional profiling access: inherit the SGLang key by name so it never appears in argv.
if [ -n "${SGLANG_ADMIN_API_KEY:-}" ]; then
  PODMAN_ENV+=(-e SGLANG_ADMIN_API_KEY)
elif [ -n "${FLASH_NEXT_ADMIN_API_KEY:-}" ]; then
  echo "run-u2: FLASH_NEXT_ADMIN_API_KEY is obsolete; export SGLANG_ADMIN_API_KEY instead" >&2
  exit 2
fi

if [ "${1:-}" = --print ]; then
  [ "$#" -eq 1 ] || { echo "run-u2: --print accepts no extra arguments" >&2; exit 2; }
  podman run --rm --network none --security-opt label=disable \
    -v "$ENGINE:/opt/sglang:ro" "${LOWM_MOUNTS[@]}" -w /opt/sglang \
    "${PODMAN_ENV[@]}" "$IMAGE" \
    bash /opt/sglang/serve-fast.sh wa --print --language-model-only --enable-metrics \
      --served-model-name "${SPEEDY_SERVED_NAME:-qwen3.8-flash-next}" \
      --qwen4-exp-dense-fp8 "${SPEEDY_DENSE_FP8:-shared_expert,attn,linear_attn,lm_head,mtp_dense}" \
      > "$RUNDIR/print.json"
  cat "$RUNDIR/print.json"
  exit 0
fi
[ "$#" -eq 0 ] || { echo "run-u2: usage: container/run-u2.sh [--print]" >&2; exit 2; }

EXCLUDE=$(git -C "$ENGINE" rev-parse --git-path info/exclude)
mkdir -p "$(dirname "$EXCLUDE")"
touch "$EXCLUDE"
for pattern in /flashinfer-vt/ /flashinfer-vtoea/; do
  grep -qxF "$pattern" "$EXCLUDE" || printf '%s\n' "$pattern" >> "$EXCLUDE"
done
if ! git -C "$ENGINE" diff --quiet || ! git -C "$ENGINE" diff --cached --quiet ||
   [ -n "$(git -C "$ENGINE" ls-files --others --exclude-standard)" ]; then
  echo "run-u2: engine tree is dirty; land or preserve peer work before the GPU switch" >&2
  exit 2
fi

echo "run-u2: validating pinned FlashInfer overlays" >&2
podman run --rm --network none --security-opt label=disable \
  -e SPEEDY_DEPLOY_IMAGE_ID="$IMAGE_ID_FULL" \
  -v "$ENGINE:/opt/sglang:rw" -w /opt/sglang "$IMAGE" \
  /opt/speedy/venv/bin/python /opt/sglang/tools/assemble_flashinfer.py
if [ ! -d "$ENGINE/flashinfer-vt/flashinfer" ] || [ ! -d "$ENGINE/flashinfer-vtoea/flashinfer" ]; then
  echo "run-u2: FlashInfer overlay trees are unavailable" >&2
  exit 2
fi

provision_and_probe_cake() {
  local cake_dir="$CACHE/cake"
  local manifest="$cake_dir/cake-manifest.json"
  local builder="$ENGINE/scripts/cake_qsa/build_cake_qsa_sm120.py"
  [ -f "$builder" ] || {
    echo "run-u2: missing Cake builder $builder" >&2
    return 2
  }
  local builder_sha
  builder_sha=$(sha256sum "$builder" | awk '{print $1}')
  local expected_manifest
  expected_manifest=$(python3 -c '
import json, sys
print(json.dumps({
    "flashinfer_rev": sys.argv[1],
    "builder_sha256": sys.argv[2],
    "image_id": sys.argv[3],
    "sm": "120a",
}, sort_keys=True))
' "$CAKE_FI_REV" "$builder_sha" "$IMAGE_ID")

  local need_build=1
  if [ -f "$manifest" ] && [ -f "$cake_dir/cake_qsa_nvfp4/cake_backend.py" ]; then
    local current_manifest
    current_manifest=$(python3 -c 'import json, sys; print(json.dumps(json.load(open(sys.argv[1])), sort_keys=True))' "$manifest" 2>/dev/null || true)
    if [ "$current_manifest" = "$expected_manifest" ]; then
      need_build=0
    fi
  fi

  local probe_py='
import glob, importlib, os, sys
cake_path = os.environ["SGLANG_QSA_CAKE_PATH"]
if cake_path not in sys.path:
    sys.path.insert(0, cake_path)
import cake_qsa_nvfp4
import cake_qsa_nvfp4.cake_backend
import tvm_ffi
sos = sorted(glob.glob(os.path.join(cake_path, "cake_qsa_nvfp4", "**", "*.so"), recursive=True))
if not sos:
    raise RuntimeError(f"no compiled Cake .so artifacts found under {cake_path}")
for so in sos:
    tvm_ffi.load_module(so)
from sglang.srt.layers.attention.qsa import cake_decode
if cake_decode.load_cake() is None:
    raise RuntimeError(f"cake_decode.load_cake() failed: {cake_decode.load_error()}")
print(f"cake-probe-ok: {len(sos)} modules loaded")
'

  if [ "$need_build" -eq 1 ]; then
    echo "run-u2: provisioning Cake QSA NVFP4 package into $cake_dir (staged)" >&2
    local fi_head
    fi_head=$(git -C "$CAKE_FI_REPO" rev-parse HEAD 2>/dev/null || true)
    if [ "$fi_head" != "$CAKE_FI_REV" ]; then
      echo "run-u2: FlashInfer repo $CAKE_FI_REPO HEAD ($fi_head) != pinned $CAKE_FI_REV" >&2
      return 2
    fi
    local stage
    stage=$(mktemp -d "$CACHE/.cake-stage.XXXXXX")
    if ! podman run --rm --network none --security-opt label=disable \
        --entrypoint "" \
        -v "$ENGINE:/opt/sglang:ro" -v "$CAKE_FI_REPO:/opt/flashinfer:ro" \
        -v "$stage:/cake-stage:rw" -v "$CACHE/tmp:$CACHE/tmp:rw" \
        -w /opt/sglang -e TMPDIR="$CACHE/tmp" -e MAX_JOBS="${SPEEDY_MAX_JOBS:-2}" \
        "$IMAGE" \
        /opt/speedy/venv/bin/python /opt/sglang/scripts/cake_qsa/build_cake_qsa_sm120.py \
          --src /opt/flashinfer --out /cake-stage; then
      rm -rf "$stage"
      echo "run-u2: Cake build failed; $cake_dir left untouched" >&2
      return 2
    fi
    if ! podman run --rm --network none --security-opt label=disable \
        --entrypoint "" \
        -v "$ENGINE:/opt/sglang:ro" -v "$stage:/cake-stage:ro" \
        -w /opt/sglang -e PYTHONPATH=/opt/sglang/python -e PYTHONDONTWRITEBYTECODE=1 \
        -e SGLANG_QSA_CAKE_PATH=/cake-stage \
        "$IMAGE" /opt/speedy/venv/bin/python -c "$probe_py"; then
      rm -rf "$stage"
      echo "run-u2: Cake staging probe failed; $cake_dir left untouched" >&2
      return 2
    fi
    printf '%s\n' "$expected_manifest" > "$stage/cake-manifest.json"
    rm -rf "$cake_dir.old"
    if [ -e "$cake_dir" ]; then
      mv "$cake_dir" "$cake_dir.old"
    fi
    mv "$stage" "$cake_dir"
    rm -rf "$cake_dir.old"
  fi

  echo "run-u2: probing Cake QSA NVFP4 package in serving environment" >&2
  podman run --rm --network none --security-opt label=disable \
    --entrypoint "" \
    -v "$ENGINE:/opt/sglang:ro" -v "$cake_dir:$cake_dir:ro" \
    -w /opt/sglang -e PYTHONPATH=/opt/sglang/python -e PYTHONDONTWRITEBYTECODE=1 \
    -e SGLANG_QSA_CAKE_PATH="$cake_dir" \
    "$IMAGE" /opt/speedy/venv/bin/python -c "$probe_py" || {
      echo "run-u2: mandatory Cake serving-env probe failed for $cake_dir" >&2
      return 2
    }
}

provision_and_probe_cake

if podman container exists "$NAME" >/dev/null 2>&1; then
  echo "run-u2: $NAME already exists; the orchestrator must stop it before switching" >&2
  exit 2
fi

podman run --name "$NAME" -d 9>&- -w /opt/sglang --network host --security-opt label=disable \
  --device "$DEVICE" -v "$ENGINE:/opt/sglang:ro" -v "$MODEL:$MODEL:ro" \
  -v "$CACHE:$CACHE:rw" "${LOWM_MOUNTS[@]}" "${PODMAN_ENV[@]}" "$IMAGE" \
  bash /opt/sglang/serve-fast.sh wa --language-model-only --enable-metrics \
    --served-model-name "${SPEEDY_SERVED_NAME:-qwen3.8-flash-next}" \
    --qwen4-exp-dense-fp8 "${SPEEDY_DENSE_FP8:-shared_expert,attn,linear_attn,lm_head,mtp_dense}" \
  > "$RUNDIR/container.id"

nohup podman logs --timestamps -f "$NAME" 9>&- >> "$RUNDIR/server.log" 2>&1 &
echo $! > "$RUNDIR/podman-logs.pid"

ok=0
t0=$(date +%s)
while true; do
  if curl -sf "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
    ok=1
    break
  fi
  if ! podman inspect "$NAME" --format '{{.State.Running}}' 2>/dev/null | grep -q '^true$'; then
    break
  fi
  [ $(( $(date +%s) - t0 )) -le "${SPEEDY_BOOT_TIMEOUT:-3600}" ] || break
  sleep 1
done

FIRST_REQUEST_START=$(date +%s.%N)
if [ "$ok" -eq 1 ]; then
  if curl -sf "http://127.0.0.1:$PORT/v1/completions" \
      -H 'content-type: application/json' \
      -d "{\"model\":\"${SPEEDY_SERVED_NAME:-qwen3.8-flash-next}\",\"prompt\":\"LUNI U2 boot probe.\",\"max_tokens\":1,\"temperature\":0}" \
      > "$RUNDIR/first-inference.json"; then
    FIRST_REQUEST_END=$(date +%s.%N)
    latency=$(python3 -c 'import sys; print(f"{float(sys.argv[2])-float(sys.argv[1]):.6f}")' \
      "$FIRST_REQUEST_START" "$FIRST_REQUEST_END")
    printf '%s [u2-first-inference] request=1 latency_s=%s\n' \
      "$(date -u +%Y-%m-%dT%H:%M:%S.%NZ)" "$latency" >> "$RUNDIR/server.log"
  else
    ok=0
  fi
fi

sleep 2
podman inspect "$NAME" > "$RUNDIR/inspect.json" 2>/dev/null || printf '[{"State":{"ExitCode":125,"OOMKilled":false}}]\n' > "$RUNDIR/inspect.json"
python3 "$ROOT/tools/u2_boot_tsv.py" \
  --log "$RUNDIR/server.log" --launch-time "$LAUNCH_TIME" \
  --inspect-json "$RUNDIR/inspect.json" --output "$RUNDIR/boot.tsv"
printf 'run_dir=%s\nboot=%s\n' "$RUNDIR" "$ok" > "$RUNDIR/result.env"
echo "$NAME run=$RUNDIR boot=$([ "$ok" -eq 1 ] && echo ok || echo FAILED)"
[ "$ok" -eq 1 ]
