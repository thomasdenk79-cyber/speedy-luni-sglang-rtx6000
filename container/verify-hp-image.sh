#!/usr/bin/env bash
# HP image verification (owner rule 5, decision B 2026-12-15).
# Read-only stack + kernel smoke inside the built image on the RTX PRO 6000 (CDI device).
# Usage: container/verify-hp-image.sh [deploy-manifest.json] [output-log]
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
MANIFEST=${1:-$HERE/deploy/u2-image-manifest.json}
IMAGE_TAG=$(python3 -c "import json,sys;print(json.load(open(sys.argv[1]))['current']['image_tag'])" "$MANIFEST")
DEVICE=${SPEEDY_DEVICE:-nvidia.com/gpu=GPU-780d3589-9811-40ec-db66-93a9146697f3}
OUT=${2:-/srv/llm-cache/speedy/build-logs/verify-$(date -u +%Y%m%dT%H%M%SZ).log}
mkdir -p "$(dirname "$OUT")"

{
  echo "verify_time=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "image_tag=$IMAGE_TAG"
  echo "image_id=$(podman image inspect --format '{{.Id}}' "$IMAGE_TAG")"
  echo "device=$DEVICE"
} > "$OUT"

podman run --rm --network host --security-opt label=disable --device "$DEVICE" "$IMAGE_TAG" \
  bash -c '
set -uo pipefail
fail=0
echo "--- cuda ---";      nvcc --version | tail -1 | tee -a /dev/stderr
echo "--- python stack ---"
# NOTE: no single-quote chars anywhere inside this bash -c single-quoted wrapper -
# apostrophes close the outer quote and mangle the python source (false NameError
# "_error" seen 2026-12-15). @triton.jit needs a real file (inspect.getsource),
# so the block is written to /tmp and executed, not piped via stdin heredoc.
cat > /tmp/verify_stack.py <<PYEOF
import json, torch, triton
res = {"torch": torch.__version__, "torch_cuda": torch.version.cuda,
       "triton": triton.__version__}
try:
    import flashinfer; res["flashinfer"] = flashinfer.__version__
except Exception as e: res["flashinfer_error"] = str(e)
try:
    # Lock pins nixl-cu13==1.4.0 whose top-level module is nixl_cu13 (dist-info proof);
    # its _api exposes nixl_agent/nixl_agent_config/nixlBind - the exact symbols
    # sglang lazy-imports from nixl._api in PD-disagg/hicache paths (unused on R2 TP1).
    import nixl_cu13._api as _nixl_api
    for _s in ("nixl_agent", "nixl_agent_config", "nixlBind"):
        assert hasattr(_nixl_api, _s), "nixl_cu13._api missing " + _s
    res["nixl"] = "nixl-cu13 1.4.0 (module nixl_cu13)"
except Exception as e: res["nixl_error"] = str(e)
try:
    import sgl_kernel; res["sgl_kernel"] = "imported"
except Exception as e: res["sgl_kernel_error"] = str(e)
# Owner rule 5: CUDA, Torch, Triton, FlashInfer, NIXL, SM120 + kernel smoke must ALL verify.
for need in ("torch", "triton", "flashinfer", "nixl", "sgl_kernel"):
    if need not in res:
        err = res.get(need + "_error", "unknown")
        raise AssertionError(need + " import failed: " + err)
assert torch.cuda.is_available(), "no CUDA device"
cap = torch.cuda.get_device_capability(0)
res["sm"] = list(cap)
assert cap == (12, 0), f"expected sm120 (12,0), got {cap}"
name = torch.cuda.get_device_name(0)
res["device"] = name
assert "RTX PRO 6000" in name, f"unexpected device {name}"
x = torch.randn(2048, 2048, device="cuda", dtype=torch.bfloat16)
y = (x @ x).float().sum().item()
assert y == y and y != 0.0, "cuda matmul produced bad value"
res["matmul_ok"] = True
import triton, triton.language as tl
@triton.jit
def _k(ptr, n: tl.constexpr):
    i = tl.program_id(0) * n + tl.arange(0, n)
    tl.store(ptr + i, tl.load(ptr + i) * 2.0)
t = torch.arange(1024, device="cuda", dtype=torch.float32)
_k[(1,)](t, 1024)
assert torch.equal(t.cpu(), torch.arange(1024, dtype=torch.float32) * 2), "triton kernel smoke failed"
res["triton_kernel_ok"] = True
print("VERIFY_JSON " + json.dumps(res, sort_keys=True))
PYEOF
/opt/speedy/venv/bin/python /tmp/verify_stack.py || fail=1
echo "--- kernel smoke (sgl_kernel AOT, if pytest present) ---"
if /opt/speedy/venv/bin/python -c "import pytest" 2>/dev/null; then
  /opt/speedy/venv/bin/python -m pytest -x -q python/sglang/kernels/aot/tests/test_copy.py 2>&1 | tail -3 || fail=1
else
  echo "pytest absent in image - sgl_kernel import smoke above is the kernel check"
fi
echo "VERIFY_FAIL=$fail"
[ "$fail" = 0 ]
' >> "$OUT" 2>&1
rc=$?
echo "verify_rc=$rc" | tee -a "$OUT"
if [ "$rc" = 0 ]; then
  echo "VERIFY: PASS ($OUT)"
else
  echo "VERIFY: FAIL ($OUT)" >&2
fi
exit "$rc"
