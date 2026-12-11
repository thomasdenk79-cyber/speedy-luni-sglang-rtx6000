#!/usr/bin/env bash
# U2-37g: steady-state decode profile at a fixed concurrency on the live engine.
# Usage: tools/u2-profile.sh --conc N --label LABEL [--steps 40] [--expect-sha SHA]
# Starts N distinct long-generation requests, waits until all are decoding,
# captures N_STEPS scheduler steps with torch-profiler (CPU+GPU) via
# /start_profile, then attributes the trace with tools/trace-attrib.py.
# /start_profile is admin-only (HTTP 401 without key, verified 2026-12-11); the
# key is read from SGLANG_ADMIN_API_KEY (engine must be booted with it) and
# never written to argv or evidence.
set -euo pipefail
CONC=1; LABEL=""; STEPS=40; EXPECT_SHA=""; URL="http://127.0.0.1:30000"
while [ $# -gt 0 ]; do
  case "$1" in
    --conc) CONC="$2"; shift 2;;
    --label) LABEL="$2"; shift 2;;
    --steps) STEPS="$2"; shift 2;;
    --expect-sha) EXPECT_SHA="$2"; shift 2;;
    *) echo "unknown arg $1" >&2; exit 2;;
  esac
done
[ -n "$LABEL" ] || { echo "--label required" >&2; exit 2; }
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$REPO_ROOT/bench/runs/$(date -u +%Y-%m-%d)-${LABEL#????-??-??-}"
mkdir -p "$OUT"
SHA12="$(podman inspect speedy-prod --format '{{range .Config.Env}}{{println .}}{{end}}' 2>/dev/null | sed -n 's/^SPEEDY_ENGINE_SHA=//p' | cut -c1-12 || true)"
if [ -z "$SHA12" ]; then
  ENGINE_TREE="$(podman inspect speedy-prod --format '{{range .Mounts}}{{if eq .Destination "/opt/sglang"}}{{println .Source}}{{end}}{{end}}' 2>/dev/null | head -1)"
  [ -n "$ENGINE_TREE" ] || { echo "cannot resolve /opt/sglang engine mount" >&2; exit 3; }
  env -u GIT_INDEX_FILE git -C "$ENGINE_TREE" diff --quiet --ignore-submodules -- || {
    echo "engine mount is dirty: $ENGINE_TREE" >&2; exit 3;
  }
  SHA12="$(env -u GIT_INDEX_FILE git -C "$ENGINE_TREE" rev-parse --short=12 HEAD)"
fi
if [ -n "$EXPECT_SHA" ] && [ "${EXPECT_SHA:0:12}" != "$SHA12" ]; then
  echo "engine sha $SHA12 != expected ${EXPECT_SHA:0:12}" >&2; exit 3
fi
PROF_DIR="/srv/llm-cache/speedy/u2/$SHA12/profile/$(basename "$OUT")"
mkdir -p "$PROF_DIR"
AUTH=()
if [ -n "${SGLANG_ADMIN_API_KEY:-}" ]; then
  HDR="$(umask 077 && mktemp /tmp/opencode/u2-profile-hdr.XXXXXX)"
  trap 'rm -f "$HDR"' EXIT
  printf 'Authorization: Bearer %s\n' "$SGLANG_ADMIN_API_KEY" > "$HDR"
  AUTH=(-H "@$HDR")
fi
MODEL="$(curl -fsS -m5 "$URL/v1/models" | python3 -c 'import json,sys;print(json.load(sys.stdin)["data"][0]["id"])')"
curl -fsS -m5 "$URL/metrics" > "$OUT/metrics-before.prom"

pids=()
for i in $(seq 1 "$CONC"); do
  python3 - "$URL" "$MODEL" "$i" "$OUT/req-$i.json" <<'PY' &
import json, sys, time, urllib.request
url, model, i, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
prompt = f"Session {i}-{time.time_ns()}: write a long, detailed technical essay about GPU memory hierarchies, with numbered sections."
body = json.dumps({"model": model, "prompt": prompt, "max_tokens": 2048, "temperature": 0, "ignore_eos": True}).encode()
t0 = time.time()
r = json.load(urllib.request.urlopen(urllib.request.Request(url + "/v1/completions", body, {"content-type": "application/json"}), timeout=600))
json.dump({"wall_s": time.time() - t0, "usage": r.get("usage")}, open(out, "w"))
PY
  pids+=($!)
done
# wait until all requests are running (prefill done, steady decode)
for _ in $(seq 1 60); do
  run="$(curl -fsS -m5 "$URL/metrics" | awk '/^sglang:num_running_reqs/{s+=$2} END{print s+0}')"
  [ "${run%.*}" -ge "$CONC" ] && break
  sleep 0.5
done
sleep 3
curl -fsS -m10 "${AUTH[@]}" -H 'content-type: application/json' "$URL/start_profile" \
  -d "{\"output_dir\":\"$PROF_DIR\",\"num_steps\":$STEPS,\"activities\":[\"CPU\",\"GPU\"],\"record_shapes\":true,\"profile_prefix\":\"c$CONC\"}" \
  > "$OUT/start_profile.txt"
for p in "${pids[@]}"; do wait "$p"; done
curl -fsS -m5 "$URL/metrics" > "$OUT/metrics-after.prom"
sleep 5
trace="$(ls -t "$PROF_DIR"/*.json* 2>/dev/null | head -1 || true)"
[ -n "$trace" ] || { echo "no trace written to $PROF_DIR" >&2; exit 4; }
python3 "$REPO_ROOT/tools/trace-attrib.py" "$trace" --json "$OUT/attrib.json" | tee "$OUT/attrib.txt"
{
  echo "engine_sha12=$SHA12"; echo "conc=$CONC"; echo "steps=$STEPS"
  echo "trace=$trace"; echo "trace_sha256=$(sha256sum "$trace" | cut -d' ' -f1)"
  echo "utc=$(date -u +%FT%TZ)"
} > "$OUT/manifest.env"
echo "profile evidence: $OUT"
