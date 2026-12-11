#!/usr/bin/env bash
# Build a disposable donor source tree and isolated venv without modifying the donor worktree.
set -euo pipefail
TREE="${1:-/srv/community-repos/speedy-wt/HB-31d982ca}"
ROOT="${2:-/srv/llm-cache/speedy/hb-donor/$(git -C "$TREE" rev-parse --short=12 HEAD)-clean}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOCK="$HERE/hb-donor-requirements.lock"
LOCK_SHA=383b913503e90574242dfa347b66c226a75fec6e1186a6e46aed29a7ee107f96
[ -s "$LOCK" ] || { echo "donor dependency lock missing: $LOCK" >&2; exit 2; }
[ "$(sha256sum "$LOCK" | cut -d' ' -f1)" = "$LOCK_SHA" ] || {
  echo "donor dependency lock SHA mismatch" >&2; exit 2;
}
IMAGE=13a05020f335
IMAGE_ID=13a05020f335f5633be2da5b59b53bf73af6f111d4444e2909019ae0e6ebffc8
IMAGE_DIGEST=sha256:1568069e7575a025a8ca3f3f96510feeb82364b386d6c077530cb1f210a65a9a
[ -z "${HB_IMAGE:-}" ] || [ "$HB_IMAGE" = "$IMAGE" ] || { echo "HB_IMAGE override is forbidden" >&2; exit 2; }
[ "$(podman image inspect "$IMAGE" --format '{{.Id}}')" = "$IMAGE_ID" ] || { echo "image ID mismatch" >&2; exit 2; }
[ "$(podman image inspect "$IMAGE" --format '{{index .RepoDigests 0}}' 2>/dev/null)" = "localhost/speedy-nightly-base@$IMAGE_DIGEST" ] || { echo "image digest mismatch" >&2; exit 2; }
SHA="$(git -C "$TREE" rev-parse HEAD)"
EXPECTED_SHA=31d982ca5e5252ea49348dabae8688f663aa30fb
[ "$SHA" = "$EXPECTED_SHA" ] || { echo "donor SHA must equal $EXPECTED_SHA, got $SHA" >&2; exit 2; }
[ -z "$(git -C "$TREE" status --porcelain --untracked-files=no)" ] || { echo "donor tree is modified: $TREE" >&2; exit 2; }
[ ! -e "$ROOT/venv" ] && [ ! -e "$ROOT/source" ] || {
  echo "refusing to reuse donor build state: $ROOT" >&2; exit 2;
}
mkdir -p "$ROOT/source"
env -u GIT_INDEX_FILE git -C "$TREE" archive "$SHA" | tar -x -C "$ROOT/source"
printf '%s\n' "$SHA" > "$ROOT/source.donor-sha"
env -u GIT_INDEX_FILE git -C "$TREE" ls-tree -r --full-tree "$SHA" > "$ROOT/source-tree.txt"

cp "$LOCK" "$ROOT/hb-donor-requirements.lock"
sha256sum "$ROOT/hb-donor-requirements.lock" > "$ROOT/requirements-lock.sha256"
podman run --rm --security-opt label=disable \
  -v "$ROOT:$ROOT:rw" -w "$ROOT/source" \
  -e UV_CACHE_DIR="$ROOT/uv-cache" -e UV_HTTP_TIMEOUT=600 -e HOME="$ROOT/home" \
  "$IMAGE" bash -lc '
set -euo pipefail
export CUDA_HOME=/usr/local/cuda CUDACXX=/usr/local/cuda/bin/nvcc TORCH_CUDA_ARCH_LIST=12.0 MAX_JOBS=16
export RUSTUP_HOME="$1/rustup" CARGO_HOME="$1/cargo"; export PATH="$1/cargo/bin:/root/.cargo/bin:$PATH"
command -v rustup >/dev/null || { echo "rustup missing in image" >&2; exit 3; }
rustup toolchain install 1.97.1 --profile minimal >/dev/null && rustup default 1.97.1
/root/.local/bin/uv venv --python 3.12 "$1/venv"
source "$1/venv/bin/activate"
/root/.local/bin/uv pip install --python "$1/venv/bin/python" --prerelease=allow --index-strategy unsafe-best-match \
  --extra-index-url https://download.pytorch.org/whl/cu130 \
  --extra-index-url https://docs.sglang.ai/whl/cu130/ \
  -r "$1/hb-donor-requirements.lock"
/root/.local/bin/uv pip install --python "$1/venv/bin/python" --no-deps --no-build-isolation -e python
"$1/venv/bin/python" tools/assemble_flashinfer.py
/root/.local/bin/uv pip freeze --python "$1/venv/bin/python" > "$1/requirements.lock"
"$1/venv/bin/python" - "$1/hb-donor-requirements.lock" <<"PY"
import sys
from importlib.metadata import distributions
expected = set(x.strip() for x in open(sys.argv[1]) if x.strip())
actual = set(str(d.metadata.get("Name")) + "==" + str(d.version) for d in distributions() if str(d.metadata.get("Name")).lower() != "sglang")
missing = sorted(expected - actual)
unexpected = sorted(actual - expected)
if missing or unexpected:
    raise SystemExit(f"resolved package mismatch: missing={missing} unexpected={unexpected}")
PY
{
  echo donor_tree="$2"; echo donor_sha="$3"; echo source_tree="$1/source"; echo image="$4"
  echo requirements_lock_sha256="$(cut -d" " -f1 "$1/requirements-lock.sha256")"
  nvcc --version | tail -1; gcc --version | head -1
  "$1/venv/bin/python" -c "import sys,torch,flashinfer;print(\"python\",sys.version.split()[0],\"torch\",torch.__version__,\"flashinfer\",flashinfer.__version__)"
  cargo --version; echo deviations: CUDA 13.0 and GCC 13 instead of BUILD.md CUDA 13.3 / GCC 15
} > "$1/build-identity.txt"
cat "$1/build-identity.txt"
' hb-donor-build "$ROOT" "$TREE" "$SHA" "$IMAGE"
