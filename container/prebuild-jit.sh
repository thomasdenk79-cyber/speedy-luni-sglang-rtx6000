#!/usr/bin/env bash
set -euo pipefail
ENGINE_TREE=/srv/community-repos/speedy-wt/next
SHA=$(git -C "$ENGINE_TREE" rev-parse --short=12 HEAD)
CACHE=/srv/llm-cache/speedy/$SHA
mkdir -p "$CACHE"/{jit,flashinfer,triton,torch-ext,cuda,cute,nvfp4,tmp,cake,workspace,logs}
export MAX_JOBS=4 FLASHINFER_NINJA_JOBS=4 CMAKE_BUILD_PARALLEL_LEVEL=4
export TORCH_CUDA_ARCH_LIST=12.0 CUDA_HOME=/usr/local/cuda CUDACXX=/usr/local/cuda/bin/nvcc
export FLASHINFER_WORKSPACE_BASE="$CACHE/workspace"
export SGLANG_JIT_CACHE_DIR="$CACHE/jit"
export TRITON_CACHE_DIR="$CACHE/triton"
export TORCH_EXTENSIONS_DIR="$CACHE/torch-ext"
export CUDA_CACHE_PATH="$CACHE/cuda"
export CUTE_DSL_CACHE_DIR="$CACHE/cute"
export SGLANG_NVFP4_CACHE_DIR="$CACHE/nvfp4"
export TMPDIR="$CACHE/tmp" TEMP="$CACHE/tmp" TMP="$CACHE/tmp"
export PYTHONPATH="$CACHE/flashinfer-vt:$CACHE/cake:/opt/sglang/python"
export ENGINE_SHA=$SHA
CAKE=$CACHE/cake
mkdir -p "$CAKE"
podman run --rm --security-opt label=disable --device nvidia.com/gpu=GPU-780d3589-9811-40ec-db66-93a9146697f3 \
  -v "$ENGINE_TREE:/opt/sglang:ro" -v /srv/community-repos/flashinfer:/opt/flashinfer-v074:ro \
  -v "$CACHE:/srv/llm-cache/speedy/$SHA:rw" \
  -e MAX_JOBS -e FLASHINFER_NINJA_JOBS -e CMAKE_BUILD_PARALLEL_LEVEL -e TORCH_CUDA_ARCH_LIST \
  -e CUDA_HOME -e CUDACXX -e FLASHINFER_WORKSPACE_BASE -e SGLANG_JIT_CACHE_DIR \
  -e TRITON_CACHE_DIR -e TORCH_EXTENSIONS_DIR -e CUDA_CACHE_PATH -e CUTE_DSL_CACHE_DIR \
  -e SGLANG_NVFP4_CACHE_DIR -e TMPDIR -e TEMP -e TMP -e PYTHONPATH -e ENGINE_SHA \
  localhost/speedy-sglang-base:latest bash -lc '
set -euo pipefail
python - <<"PY"
import torch, flashinfer
print("torch", torch.__version__, "device", torch.cuda.get_device_name())
import flashinfer.tllm_utils as tllm_utils
print("tllm_utils ok")
PY
python /opt/sglang/scripts/cake_qsa/build_cake_qsa_sm120.py \
  --src /opt/flashinfer-v074 --out /srv/llm-cache/speedy/$ENGINE_SHA/cake --arch sm_120a --jobs 4
PYTHONPATH=/srv/llm-cache/speedy/$ENGINE_SHA/cake:/opt/sglang/python \
SGLANG_QSA_CAKE_PATH=/srv/llm-cache/speedy/$ENGINE_SHA/cake \
python - <<"PY"
import cake_qsa_nvfp4
import cake_qsa_nvfp4.cake_backend as backend
print("cake package import ok", cake_qsa_nvfp4.__file__, backend.__file__)
PY
PYTHONPATH=/srv/llm-cache/speedy/$ENGINE_SHA/cake:/opt/sglang/python \
SGLANG_QSA_CAKE_PATH=/srv/llm-cache/speedy/$ENGINE_SHA/cake \
python - <<"PY"
from sglang.srt.layers.attention.qsa.cake_decode import load_cake, load_error
cake = load_cake()
print("engine cake loader", "loadable" if cake is not None else "not loadable", load_error())
if cake is None:
    raise SystemExit(1)
PY
'
CAKE=$CACHE/cake
mkdir -p "$CAKE"
python3 - <<PY
from pathlib import Path
import hashlib
root=Path("$CAKE/cake_qsa_nvfp4")
if not root.is_dir():
    raise SystemExit("package directory missing")
h=hashlib.sha256()
for p in sorted(root.rglob("*")):
    if p.is_file():
        h.update(p.relative_to(root).as_posix().encode())
        h.update(p.read_bytes())
identity=h.hexdigest()
Path("$CAKE/identity.sha256").write_text(identity+"\\n")
Path("$CAKE/README.md").write_text("# Cake QSA NVFP4 SM120\\n\\n- FlashInfer: v0.7.4\\n- Engine: $SHA\\n- CUDA: 13.0\\n- Architecture: sm_120a\\n- Identity: "+identity+"\\n")
print("E4_CAKE_IDENTITY="+identity)
PY
cat "$CAKE/identity.sha256"
test -f "$CAKE/cake_qsa_nvfp4/aot/build_info.json"
test -s "$CAKE/cake_qsa_nvfp4/aot/cake_qsa_nvfp4_4f13e4710a51ac27ff6f_sm_120a.so"
