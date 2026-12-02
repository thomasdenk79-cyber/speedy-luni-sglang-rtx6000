#!/usr/bin/env bash
set -euo pipefail
ENGINE_TREE=/srv/community-repos/speedy-wt/next
SHA=$(git -C "$ENGINE_TREE" rev-parse --short=12 HEAD)
CACHE=/srv/llm-cache/speedy/$SHA
mkdir -p "$CACHE"/{jit,flashinfer,triton,torch-ext,cuda,cute,nvfp4,tmp,cake,workspace,logs}
export MAX_JOBS=8 FLASHINFER_NINJA_JOBS=8 CMAKE_BUILD_PARALLEL_LEVEL=8
export TORCH_CUDA_ARCH_LIST=12.0 CUDA_HOME=/usr/local/cuda CUDACXX=/usr/local/cuda/bin/nvcc
export FLASHINFER_WORKSPACE_BASE="$CACHE/workspace"
export SGLANG_JIT_CACHE_DIR="$CACHE/jit"
export TRITON_CACHE_DIR="$CACHE/triton"
export TORCH_EXTENSIONS_DIR="$CACHE/torch-ext"
export CUDA_CACHE_PATH="$CACHE/cuda"
export CUTE_DSL_CACHE_DIR="$CACHE/cute"
export SGLANG_NVFP4_CACHE_DIR="$CACHE/nvfp4"
export TMPDIR="$CACHE/tmp" TEMP="$CACHE/tmp" TMP="$CACHE/tmp"
export PYTHONPATH="$CACHE/flashinfer-vt:/opt/sglang/python"
podman run --rm --security-opt label=disable --device nvidia.com/gpu=GPU-780d3589-9811-40ec-db66-93a9146697f3 \
  -v "$ENGINE_TREE:/opt/sglang:ro" -v "$CACHE:/srv/llm-cache/speedy/$SHA:rw" \
  -e MAX_JOBS -e FLASHINFER_NINJA_JOBS -e CMAKE_BUILD_PARALLEL_LEVEL -e TORCH_CUDA_ARCH_LIST \
  -e CUDA_HOME -e CUDACXX -e FLASHINFER_WORKSPACE_BASE -e SGLANG_JIT_CACHE_DIR \
  -e TRITON_CACHE_DIR -e TORCH_EXTENSIONS_DIR -e CUDA_CACHE_PATH -e CUTE_DSL_CACHE_DIR \
  -e SGLANG_NVFP4_CACHE_DIR -e TMPDIR -e TEMP -e TMP -e PYTHONPATH \
  localhost/speedy-sglang-base:latest bash -lc '
set -euo pipefail
python - <<"PY"
import torch, flashinfer
print("torch", torch.__version__, "device", torch.cuda.get_device_name())
import flashinfer.tllm_utils as tllm_utils
print("tllm_utils ok")
PY
python /opt/sglang/scripts/cake_qsa/build_cake_qsa_sm120.py --help >/dev/null 2>&1 || python /opt/sglang/scripts/cake_qsa/build_cake_qsa_sm120.py
'
CAKE=$CACHE/cake
mkdir -p "$CAKE"
sha256sum /srv/community-repos/speedy-wt/next/scripts/cake_qsa/build_cake_qsa_sm120.py | awk '{print $1}' > "$CAKE/identity.sha256"
echo "E4_CAKE_IDENTITY=$(cat "$CAKE/identity.sha256")"
