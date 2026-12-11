#!/usr/bin/env bash
# Build an isolated venv for the unmodified HyperBurst donor (aiueo52/sglang-rtxpro6000
# flash-next-fast) inside the Speedy base image, for the U2-DONOR-AB decision test.
# Follows jpezzulli BUILD.md pins (PyTorch 2.13.0+cu130, FlashInfer 0.6.17,
# sglang-kernel 0.4.6.post1). Known deviations, recorded in build-identity.txt:
# image CUDA 13.0 / GCC 13 instead of CUDA 13.3 / GCC 15 (JIT identity differs).
# Usage: tools/hb-donor-build.sh [DONOR_TREE] [VENV_ROOT]
set -euo pipefail
TREE="${1:-/srv/community-repos/speedy-wt/HB-31d982ca}"
ROOT="${2:-/srv/llm-cache/speedy/hb-donor/$(git -C "$TREE" rev-parse --short=12 HEAD)}"
IMAGE="${HB_IMAGE:-13a05020f335}"
SHA="$(git -C "$TREE" rev-parse HEAD)"
mkdir -p "$ROOT"
[ -z "$(git -C "$TREE" status --porcelain --untracked-files=no)" ] || { echo "donor tree is modified: $TREE" >&2; exit 2; }
podman run --rm --security-opt label=disable \
  -v "$TREE:$TREE:rw" -v "$ROOT:$ROOT:rw" -w "$TREE" \
  -e UV_CACHE_DIR="$ROOT/uv-cache" -e HOME="$ROOT/home" \
  "$IMAGE" bash -lc "
set -euo pipefail
export CUDA_HOME=/usr/local/cuda CUDACXX=/usr/local/cuda/bin/nvcc TORCH_CUDA_ARCH_LIST=12.0 MAX_JOBS=16
export RUSTUP_HOME='$ROOT/rustup' CARGO_HOME=/root/.cargo; export PATH=/root/.cargo/bin:\$PATH
command -v rustup >/dev/null || { echo 'rustup missing in image' >&2; exit 3; }
rustup toolchain install 1.97.1 --profile minimal >/dev/null && rustup default 1.97.1
/root/.local/bin/uv venv --allow-existing --python 3.12 '$ROOT/venv'
source '$ROOT/venv/bin/activate'
/root/.local/bin/uv pip install --python '$ROOT/venv/bin/python' --prerelease=allow --index-strategy unsafe-best-match \
  --extra-index-url https://download.pytorch.org/whl/cu130 \
  --extra-index-url https://docs.sglang.ai/whl/cu130/ \
  'torch==2.13.0+cu130' 'flashinfer-python==0.6.17' 'sglang-kernel==0.4.6.post1' ninja setuptools wheel wheel_stub
/root/.local/bin/uv pip install --python '$ROOT/venv/bin/python' --prerelease=allow --index-strategy unsafe-best-match \
  --extra-index-url https://download.pytorch.org/whl/cu130 \
  --extra-index-url https://docs.sglang.ai/whl/cu130/ \
  --no-build-isolation -e python
'$ROOT/venv/bin/python' tools/assemble_flashinfer.py
{
  echo donor_tree=$TREE; echo donor_sha=$SHA; echo image=$IMAGE
  nvcc --version | tail -1; gcc --version | head -1
  python -c 'import sys,torch,flashinfer;print(\"python\",sys.version.split()[0],\"torch\",torch.__version__,\"flashinfer\",flashinfer.__version__)'
  cargo --version; echo deviations: CUDA 13.0 and GCC 13 instead of BUILD.md CUDA 13.3 / GCC 15
} > '$ROOT/build-identity.txt'
cat '$ROOT/build-identity.txt'
"
