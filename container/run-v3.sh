#!/usr/bin/env bash
# Reproducible FP4-Local + NVFP4-KV device-only launcher for speedy/v3.
# A caller must hold the UUID-wide lock for startup and the complete qualification run.
set -euo pipefail

ENGINE=${SPEEDY_ENGINE:-/srv/community-repos/speedy-wt/V3}
MODEL=${SPEEDY_MODEL:-/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local}
NAME=${SPEEDY_NAME:-speedy-prod}
IMAGE=${SPEEDY_IMAGE:-localhost/speedy-sglang-base:latest}
PORT=${SPEEDY_PORT:-30000}
EDITION=${SPEEDY_EDITION:-normal}
HICACHE_GB=${SPEEDY_HICACHE_GB:-0}
MAX_JOBS_VALUE=${SPEEDY_MAX_JOBS:-2}
KV_DTYPE=${LAB_KV_DTYPE:-nvfp4}
DRAFT_KV_DTYPE=${LAB_DRAFT_KV_DTYPE:-fp8_e4m3}
DECODE_BACKEND=${SGLANG_QSA_NVFP4_DECODE:-cake}
SCRATCH_DTYPE=${SGLANG_QSA_NVFP4_SCRATCH:-bf16}
PLE_META=${SGLANG_RND_PLE_META:-1}

command -v podman >/dev/null || { echo "run-v3: podman is missing" >&2; exit 1; }
[[ -d "$ENGINE/.git" || -f "$ENGINE/.git" ]] || { echo "run-v3: not a Git worktree: $ENGINE" >&2; exit 1; }
[[ -d "$MODEL" ]] || { echo "run-v3: model is missing: $MODEL" >&2; exit 1; }
[[ "$EDITION" == normal ]] || { echo "run-v3: production launcher requires SPEEDY_EDITION=normal" >&2; exit 1; }
[[ "$MAX_JOBS_VALUE" =~ ^[1-9][0-9]*$ ]] || { echo "run-v3: SPEEDY_MAX_JOBS must be a positive integer" >&2; exit 1; }
(( MAX_JOBS_VALUE <= 2 )) || { echo "run-v3: SPEEDY_MAX_JOBS > 2 is refused on the 78 GiB host" >&2; exit 1; }
[[ "$HICACHE_GB" =~ ^[0-9]+([.][0-9]+)?$ ]] || { echo "run-v3: SPEEDY_HICACHE_GB must be non-negative numeric" >&2; exit 1; }

HICACHE_NONZERO=$(awk -v value="$HICACHE_GB" 'BEGIN { print(value > 0 ? 1 : 0) }')
if [[ "$KV_DTYPE" == nvfp4 && "$HICACHE_NONZERO" == 1 && "${SPEEDY_ALLOW_NVFP4_HICACHE:-0}" != 1 ]]; then
  echo "run-v3: refusing NVFP4 HiCache before qualification (set HICACHE=0 or SPEEDY_ALLOW_NVFP4_HICACHE=1)" >&2
  exit 1
fi
if [[ "$HICACHE_NONZERO" == 1 && ! -d "$ENGINE/python/sglang/srt/mem_cache" ]]; then
  echo "run-v3: cannot verify HiCache-capable engine tree: $ENGINE" >&2
  exit 1
fi

DIRTY=$(git -C "$ENGINE" status --porcelain)
if [[ -n "$DIRTY" ]]; then
  echo "run-v3: engine worktree is dirty; commit and clean it before launch" >&2
  printf '%s\n' "$DIRTY" >&2
  exit 1
fi
SHA_FULL=$(git -C "$ENGINE" rev-parse --verify 'HEAD^{commit}')
if [[ -n "${SPEEDY_EXPECT_SHA:-}" ]]; then
  EXPECT_FULL=$(git -C "$ENGINE" rev-parse --verify "${SPEEDY_EXPECT_SHA}^{commit}" 2>/dev/null) || {
    echo "run-v3: SPEEDY_EXPECT_SHA is not a commit: $SPEEDY_EXPECT_SHA" >&2
    exit 1
  }
  [[ "$EXPECT_FULL" == "$SHA_FULL" ]] || {
    echo "run-v3: engine HEAD $SHA_FULL does not match expected $EXPECT_FULL" >&2
    exit 1
  }
fi
if podman container exists "$NAME"; then
  echo "run-v3: container $NAME already exists; choose SPEEDY_NAME or remove it explicitly" >&2
  exit 1
fi

read -r -a EXTRA_ARGS <<< "${SPEEDY_EXTRA_ARGS:-}"
for arg in "${EXTRA_ARGS[@]}"; do
  case "$arg" in
    --quantization|--quantization=*|--moe-runner-backend|--moe-runner-backend=*|--language-model-only)
      echo "run-v3: SPEEDY_EXTRA_ARGS may not override production quantization, MoE or language-only arguments" >&2
      exit 1
      ;;
  esac
done
read -r -a EXTRA_ENV <<< "${SPEEDY_EXTRA_ENV:-}"

SHA=${SHA_FULL:0:12}
CACHE=/srv/llm-cache/speedy/${SPEEDY_CACHE_KEY:-$SHA}
CAKE_PATH=${SGLANG_QSA_CAKE_PATH:-$CACHE/cake}
mkdir -p "$CACHE"/{xdg,home,tmp,logs,hicache,cake}

printf 'run-v3: engine=%s\n' "$SHA_FULL"
printf 'run-v3: model=%s name=%s image=%s port=%s edition=%s\n' "$MODEL" "$NAME" "$IMAGE" "$PORT" "$EDITION"
printf 'run-v3: quantization=modelopt_mixed moe=flashinfer_cutlass language-model-only=1\n'
printf 'run-v3: kv=%s draft-kv=%s decode=%s scratch=%s ple-meta=%s hicache-gb=%s max-jobs=%s\n' \
  "$KV_DTYPE" "$DRAFT_KV_DTYPE" "$DECODE_BACKEND" "$SCRATCH_DTYPE" "$PLE_META" "$HICACHE_GB" "$MAX_JOBS_VALUE"
printf 'run-v3: cake=%s cache=%s extra-args=%q\n' "$CAKE_PATH" "$CACHE" "${SPEEDY_EXTRA_ARGS:-}"

podman run --name "$NAME" -d 9>&- -w /opt/sglang --network host --security-opt label=disable \
  --device nvidia.com/gpu=GPU-780d3589-9811-40ec-db66-93a9146697f3 \
  -v "$ENGINE:/opt/sglang:ro" -v "$MODEL:$MODEL:ro" -v "$CACHE:$CACHE:rw" \
  -e HOME="$CACHE/home" -e XDG_CACHE_HOME="$CACHE/xdg" -e TMPDIR="$CACHE/tmp" \
  -e TARGET_MODEL="$MODEL" -e PORT="$PORT" -e PYTHON=/opt/speedy/venv/bin/python \
  -e FLASH_NEXT_EDITION="$EDITION" -e CONC="${SPEEDY_CONC:-8}" \
  -e FLASH_NEXT_HICACHE_GB="$HICACHE_GB" -e DISPLAY_RESERVE_GB="${SPEEDY_DISPLAY_RESERVE_GB:-1}" \
  -e MAX_JOBS="$MAX_JOBS_VALUE" -e FLASHINFER_NINJA_JOBS="$MAX_JOBS_VALUE" \
  -e LAB_KV_DTYPE="$KV_DTYPE" -e LAB_DRAFT_KV_DTYPE="$DRAFT_KV_DTYPE" \
  -e SGLANG_QSA_NVFP4_DECODE="$DECODE_BACKEND" \
  -e SGLANG_QSA_NVFP4_SCRATCH="$SCRATCH_DTYPE" \
  -e SGLANG_QSA_CAKE_PATH="$CAKE_PATH" -e SGLANG_RND_PLE_META="$PLE_META" \
  ${EXTRA_ENV[@]+"${EXTRA_ENV[@]}"} \
  "$IMAGE" \
  bash /opt/sglang/serve-fast.sh "${SPEEDY_PROFILE:-wa}" \
    --served-model-name "${SPEEDY_SERVED_NAME:-qwen3.8-flash-next}" \
    --quantization modelopt_mixed \
    --moe-runner-backend flashinfer_cutlass \
    --language-model-only \
    ${EXTRA_ARGS[@]+"${EXTRA_ARGS[@]}"}

echo "$NAME $SHA"
