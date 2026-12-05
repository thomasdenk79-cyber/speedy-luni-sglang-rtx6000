#!/usr/bin/env bash
# Fetch and unpack the pinned NVIDIA CUDA 13.x ptxas without installing a toolkit.
set -euo pipefail

VERSION=13.5.37
URL=https://files.pythonhosted.org/packages/0b/7d/21c734e63423dc53fb1b1ebbb6dee84e9ccafbeeaa30e9ae07e6fdcdd15b/nvidia_cuda_nvcc-13.5.37-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl
WHEEL_SHA256=f5c4f7ead5d964fb4af42bbf1e6d3ec3c1e6e9d83b53749f691d387e7fcaa3a7
PTXAS_SHA256=b3e295413e9628ee261a63ea3f70ec5af20988c9809214c064661662206574a3
WHEEL=$(basename "$URL")
ROOT=${1:-/srv/llm-cache/speedy/toolchain/cuda-13.x}
mkdir -p "$(dirname "$ROOT")"
TMP=$(mktemp -d "$ROOT.tmp.XXXXXX")
trap 'rm -rf "$TMP"' EXIT

command -v curl >/dev/null || { echo "fetch-ptxas: curl is missing" >&2; exit 1; }
command -v python3 >/dev/null || { echo "fetch-ptxas: python3 is missing" >&2; exit 1; }

INSTALLED_VERSION=$(cat "$ROOT/VERSION" 2>/dev/null || true)
if [[ -x "$ROOT/bin/ptxas" && "$INSTALLED_VERSION" == "$VERSION" ]] && \
  printf '%s  %s\n' "$PTXAS_SHA256" "$ROOT/bin/ptxas" | sha256sum --check --status; then
  echo "fetch-ptxas: already current: $ROOT/bin/ptxas ($VERSION)"
  exit 0
fi

curl --fail --location --retry 3 --output "$TMP/$WHEEL" "$URL"
printf '%s  %s\n' "$WHEEL_SHA256" "$TMP/$WHEEL" | sha256sum --check --status || {
  echo "fetch-ptxas: checksum mismatch for $WHEEL" >&2
  exit 1
}
python3 - "$TMP/$WHEEL" "$TMP/extracted" <<'PY'
import sys
import zipfile

with zipfile.ZipFile(sys.argv[1]) as wheel:
    wheel.extractall(sys.argv[2])
PY
PTXAS=$(find "$TMP/extracted" -type f -name ptxas -print -quit)
[[ -n "$PTXAS" ]] || { echo "fetch-ptxas: ptxas not found in wheel" >&2; exit 1; }
printf '%s  %s\n' "$PTXAS_SHA256" "$PTXAS" | sha256sum --check --status || {
  echo "fetch-ptxas: extracted ptxas checksum mismatch" >&2
  exit 1
}
install -m 0755 "$PTXAS" "$TMP/ptxas"
printf '%s\n' "$VERSION" >"$TMP/VERSION"
printf '%s  %s\n' "$PTXAS_SHA256" "bin/ptxas" >"$TMP/PTXAS.sha256"
printf '%s  %s\n' "$WHEEL_SHA256" "$WHEEL" >"$TMP/WHEEL.sha256"
mkdir -p "$TMP/bin"
mv "$TMP/ptxas" "$TMP/bin/ptxas"
rm -rf "$TMP/extracted"

mkdir -p "$ROOT"
cp -a "$TMP/." "$ROOT/"
echo "fetch-ptxas: installed $ROOT/bin/ptxas ($VERSION)"
"$ROOT/bin/ptxas" --version
