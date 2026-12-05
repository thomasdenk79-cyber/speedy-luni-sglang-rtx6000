#!/usr/bin/env bash
# Assemble a pinned, self-contained CUDA 13.5 compiler toolkit from NVIDIA wheels.
set -euo pipefail

VERSION=13.5.37
ROOT=${1:-/srv/llm-cache/speedy/toolchain/cuda-13.5}
mkdir -p "$(dirname "$ROOT")"
TMP=$(mktemp -d "$ROOT.tmp.XXXXXX")
trap 'rm -rf "$TMP"' EXIT

command -v curl >/dev/null || { echo "fetch-cuda-toolchain: curl is missing" >&2; exit 1; }
command -v python3 >/dev/null || { echo "fetch-cuda-toolchain: python3 is missing" >&2; exit 1; }

# sha256 | filename | URL
WHEELS=(
  'f5c4f7ead5d964fb4af42bbf1e6d3ec3c1e6e9d83b53749f691d387e7fcaa3a7|nvidia_cuda_nvcc-13.5.37-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl|https://files.pythonhosted.org/packages/0b/7d/21c734e63423dc53fb1b1ebbb6dee84e9ccafbeeaa30e9ae07e6fdcdd15b/nvidia_cuda_nvcc-13.5.37-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl'
  'df2b79a8852f10d1fef8c848489c49eebb5754051bf870202a862831412b179d|nvidia_cuda_runtime-13.5.37-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl|https://files.pythonhosted.org/packages/0b/7c/14b8f5518f8951e9dca57ea80f44f8ea8bcc8671812e6cc38009f3205e57/nvidia_cuda_runtime-13.5.37-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl'
  'c41bfa362e407405163f103c2229f0765f8cc2ed7d148b754dc77f228bf7e070|nvidia_nvvm-13.5.37-py3-none-manylinux2010_x86_64.manylinux_2_12_x86_64.whl|https://files.pythonhosted.org/packages/23/dc/c7089283bad8e8089825b0cae0898f8a89b5d27bdb2edea5266d259101e1/nvidia_nvvm-13.5.37-py3-none-manylinux2010_x86_64.manylinux_2_12_x86_64.whl'
  'e898b7f73d3035fa89915a3f7bf3b54a73e90249746111aed295822c4729bb29|nvidia_cuda_crt-13.5.37-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl|https://files.pythonhosted.org/packages/d5/ac/fb3ca43f437405ce33bfd8ba64503148fdc9198265f26f8ecd1bd6e76338/nvidia_cuda_crt-13.5.37-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl'
  'd5230098fa2df5021e1a00c0c4eee41797671a91119d31e892463e5ccf3ee326|nvidia_cuda_cccl-13.3.5.0.6-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl|https://files.pythonhosted.org/packages/a7/7e/4aa67cca14e0558b5a151a692f5ffe609930cdfc20d16c7a584de68424d4/nvidia_cuda_cccl-13.3.5.0.6-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl'
)

installed_version=$(cat "$ROOT/VERSION" 2>/dev/null || true)
if [[ "$installed_version" == "$VERSION" && -x "$ROOT/bin/nvcc" && -x "$ROOT/bin/ptxas" &&
      -x "$ROOT/nvvm/bin/cicc" && -f "$ROOT/include/cuda_runtime.h" &&
      -f "$ROOT/lib64/libcudart.so.13" ]]; then
  echo "fetch-cuda-toolchain: already current: $ROOT ($VERSION)"
  exit 0
fi

mkdir -p "$TMP/downloads" "$TMP/extracted"
for entry in "${WHEELS[@]}"; do
  IFS='|' read -r sha filename url <<<"$entry"
  curl --fail --location --retry 3 --output "$TMP/downloads/$filename" "$url"
  printf '%s  %s\n' "$sha" "$TMP/downloads/$filename" | sha256sum --check --status || {
    echo "fetch-cuda-toolchain: checksum mismatch for $filename" >&2
    exit 1
  }
  python3 - "$TMP/downloads/$filename" "$TMP/extracted" <<'PY'
import sys
import zipfile

with zipfile.ZipFile(sys.argv[1]) as wheel:
    wheel.extractall(sys.argv[2])
PY
done

PAYLOAD="$TMP/extracted/nvidia/cu13"
STAGE="$TMP/stage"
mkdir -p "$STAGE"
cp -a "$PAYLOAD/." "$STAGE/"
mkdir -p "$STAGE/targets/x86_64-linux" "$STAGE/lib64"
find "$STAGE/bin" "$STAGE/nvvm/bin" -type f -exec chmod 0755 {} +
ln -s ../../include "$STAGE/targets/x86_64-linux/include"
ln -s ../../lib "$STAGE/targets/x86_64-linux/lib"
ln -s ../lib/libcudadevrt.a "$STAGE/lib64/libcudadevrt.a"
ln -s ../lib/libcudart.so.13 "$STAGE/lib64/libcudart.so.13"
ln -s ../lib/libcudart_static.a "$STAGE/lib64/libcudart_static.a"
ln -s ../lib/libnvvm.so.4 "$STAGE/lib64/libnvvm.so.4"
printf '%s\n' "$VERSION" >"$STAGE/VERSION"
: >"$STAGE/WHEELS.sha256"
for entry in "${WHEELS[@]}"; do
  IFS='|' read -r sha filename url <<<"$entry"
  printf '%s  %s\n' "$sha" "$filename" >>"$STAGE/WHEELS.sha256"
done

for required in bin/nvcc bin/ptxas nvvm/bin/cicc include/cuda_runtime.h lib64/libcudart.so.13; do
  [[ -e "$STAGE/$required" ]] || { echo "fetch-cuda-toolchain: missing $required" >&2; exit 1; }
done
rm -rf "$ROOT"
mkdir -p "$ROOT"
cp -a "$STAGE/." "$ROOT/"
echo "fetch-cuda-toolchain: installed $ROOT ($VERSION)"
"$ROOT/bin/nvcc" --version
"$ROOT/bin/ptxas" --version
