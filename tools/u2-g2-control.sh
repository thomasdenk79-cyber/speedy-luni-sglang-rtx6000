#!/usr/bin/env bash
# Fail-closed launcher for the frozen A05 arm of U2 G2.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
ENGINE=/srv/community-repos/speedy-wt/A05
EXPECT_SHA=071fe46a3c547d8813c89f9b7c2ef2cc6a19560d
IMAGE=3a2902d67e7d37f61d1694384b0a72423173ad7a65a00ab44c87d813044b6650
MODEL=/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local
OUT=${1:?usage: u2-g2-control.sh EVIDENCE_DIR}

[ "$(git -C "$ENGINE" rev-parse HEAD)" = "$EXPECT_SHA" ] || {
  echo "G2 control SHA mismatch" >&2
  exit 2
}
if ! git -C "$ENGINE" diff --quiet || ! git -C "$ENGINE" diff --cached --quiet ||
   [ -n "$(git -C "$ENGINE" ls-files --others --exclude-standard)" ]; then
  echo "G2 control worktree is dirty" >&2
  exit 2
fi
[ "$(podman image inspect --format '{{.Id}}' localhost/speedy-sglang-base:latest)" = "$IMAGE" ] || {
  echo "G2 control image mismatch" >&2
  exit 2
}
EXPECTED_SOURCE='nvidia/Qwen3.8-Flash-Next-FP4-Local@b9ce18a6887e18c089fdea8509a33e63429a3300'
[ "$(cat "$MODEL/.source" 2>/dev/null || true)" = "$EXPECTED_SOURCE" ] || {
  echo "G2 checkpoint provenance mismatch" >&2
  exit 2
}
! podman container exists speedy-prod >/dev/null 2>&1 || {
  echo "speedy-prod exists; orchestrator must stop it" >&2
  exit 2
}

mkdir -p "$OUT"
{
  date -u +%Y-%m-%dT%H:%M:%SZ
  printf 'engine=%s\nsha=%s\nimage=%s\nmodel=%s\n' "$ENGINE" "$EXPECT_SHA" "$IMAGE" "$MODEL"
  cat "$MODEL/.source"
} > "$OUT/identity.env"

SPEEDY_ENGINE="$ENGINE" \
SPEEDY_IMAGE=localhost/speedy-sglang-base:latest \
SPEEDY_NAME=speedy-prod \
SPEEDY_PORT=30000 \
SPEEDY_SERVED_NAME=qwen3.8-flash-next \
SPEEDY_MODEL="$MODEL" \
SPEEDY_EXTRA_ENV="-e WA_MEM_FRACTION=0.85 -e GPU_MEMORY_GB=95.6 -e DISPLAY_RESERVE_GB=4.2 -e FLASH_NEXT_HICACHE_GB=0 -e FLASH_NEXT_EDITION=normal -e OEA=0 -e SGLANG_MOE_PRUNE_SINGLETON_TAU=0 -e SGLANG_MOE_PRUNE_IN_PROLOGUE=0 -e SGLANG_GDN_QKVZ_NVFP4=0 -e SGLANG_HC_MIX2_FP8=0 -e SGLANG_HC_MIX2=0 -e SGLANG_DONOR_SM120_SWIGLU=0 -e SGLANG_LMHEAD_NVFP4=0${FLASH_NEXT_ADMIN_API_KEY:+ -e FLASH_NEXT_ADMIN_API_KEY}" \
  "$ROOT/container/run-fast.sh" > "$OUT/launcher.txt"

podman inspect speedy-prod > "$OUT/inspect-launch.json"
python3 - "$OUT/inspect-launch.json" <<'PY'
import json, sys
x = json.load(open(sys.argv[1]))[0]
env = dict(v.split("=", 1) for v in x["Config"]["Env"] if "=" in v)
required = {
    "WA_MEM_FRACTION": "0.85",
    "GPU_MEMORY_GB": "95.6",
    "DISPLAY_RESERVE_GB": "4.2",
    "FLASH_NEXT_HICACHE_GB": "0",
    "FLASH_NEXT_EDITION": "normal",
    "OEA": "0",
    "SGLANG_MOE_PRUNE_SINGLETON_TAU": "0",
    "SGLANG_MOE_PRUNE_IN_PROLOGUE": "0",
    "SGLANG_GDN_QKVZ_NVFP4": "0",
    "SGLANG_HC_MIX2_FP8": "0",
    "SGLANG_HC_MIX2": "0",
    "SGLANG_DONOR_SM120_SWIGLU": "0",
    "SGLANG_LMHEAD_NVFP4": "0",
    "PORT": "30000",
}
wrong = {k: (v, env.get(k)) for k, v in required.items() if env.get(k) != v}
if wrong:
    raise SystemExit(f"G2 control environment mismatch: {wrong}")
mounts = {m.get("Destination"): m.get("Source") for m in x.get("Mounts", [])}
if mounts.get("/opt/sglang") != "/srv/community-repos/speedy-wt/A05":
    raise SystemExit(f"G2 control engine mount mismatch: {mounts.get('/opt/sglang')}")
if mounts.get("/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local") != "/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local":
    raise SystemExit("G2 checkpoint mount mismatch")
PY
