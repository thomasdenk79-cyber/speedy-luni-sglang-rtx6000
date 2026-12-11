#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CANONICAL_BENCH="/srv/luni-repos/luni-base/scripts/bench/bench.sh"
PROFILE="$REPO_ROOT/bench/profiles/levels-c1-c12.env"
PINNED_BB_REPO="/srv/community-repos/BetterBench"
PINNED_BB_COMMIT="d00ad5ec8098c06584a88ec3468bacd37d5ed098"
PINNED_BB_BIN="$PINNED_BB_REPO/.venv/bin/betterbench"
PINNED_BB_PY="$PINNED_BB_REPO/.venv/bin/python3"
CANONICAL_BB_LINK="$HOME/.local/bin/betterbench"

URL="http://127.0.0.1:8001"
MODEL="flash-next"
LABEL="run"
OUT_ROOT="$REPO_ROOT/bench/runs"
REPEAT=1
CACHE_STATE="auto"
CONTAINER="speedy-8001"
MOCK_PORT=""
BENCH_EXPECT_SHA="${BENCH_EXPECT_SHA:-}"
LEVELS=""
REQUESTS=""

usage() {
  cat <<'USAGE'
Usage: tools/bench-run.sh [OPTIONS]

Options:
  --label LABEL       Run label suffix (default: run)
  --url URL           Engine base URL (default: http://127.0.0.1:8001)
  --model NAME        Served model name (default: flash-next)
  --out-root DIR      Result root (default: bench/runs)
  --repeat N          BetterBench repeat count (default: 1)
  --levels LIST       Override profile levels (default: profile 1,2,4,6,8,10,12)
  --cache-state STATE cold|warm (default: auto; mock=cold, live=explicit cold|warm)
  --container NAME    Podman container for provenance (default: speedy-8001)
  --expect-sha REV    Required for live runs: engine mount HEAD must equal REV,
                      be clean and committed before the container started
  --mock [PORT]       Start bench/mock_engine.py locally (default port: 39124)
  --mock-port PORT    Start mock on PORT
  -h, --help          Show this help

The wrapper invokes the canonical luni-base bench.sh once with bb mode.
No benchmark implementation is forked or copied.
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --label) LABEL="$2"; shift 2 ;;
    --url) URL="$2"; shift 2 ;;
    --model) MODEL="$2"; shift 2 ;;
    --out-root) OUT_ROOT="$2"; shift 2 ;;
    --repeat) REPEAT="$2"; shift 2 ;;
    --levels) LEVELS="$2"; shift 2 ;;
    --cache-state) CACHE_STATE="$2"; shift 2 ;;
    --container) CONTAINER="$2"; shift 2 ;;
    --expect-sha) BENCH_EXPECT_SHA="$2"; shift 2 ;;
    --expect-sha=*) BENCH_EXPECT_SHA="${1#*=}"; shift ;;
    --mock)
      if [[ $# -gt 1 && "$2" =~ ^[0-9]+$ ]]; then
        MOCK_PORT="$2"; shift 2
      else
        MOCK_PORT="39124"; shift
      fi
      ;;
    --mock-port) MOCK_PORT="$2"; shift 2 ;;
    --label=*) LABEL="${1#*=}"; shift ;;
    --url=*) URL="${1#*=}"; shift ;;
    --model=*) MODEL="${1#*=}"; shift ;;
    --out-root=*) OUT_ROOT="${1#*=}"; shift ;;
    --repeat=*) REPEAT="${1#*=}"; shift ;;
    --levels=*) LEVELS="${1#*=}"; shift ;;
    --cache-state=*) CACHE_STATE="${1#*=}"; shift ;;
    --container=*) CONTAINER="${1#*=}"; shift ;;
    --mock-port=*) MOCK_PORT="${1#*=}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

LEVELS_OVERRIDE="$LEVELS"
REQUESTS_OVERRIDE="$REQUESTS"
if [[ -f "$PROFILE" ]]; then
  # shellcheck disable=SC1090
  source "$PROFILE"
fi
LEVELS="${LEVELS_OVERRIDE:-${CONCURRENCY_LEVELS:-${LEVELS:-1,2,4,6,8,10,12}}}"
REQUESTS="${REQUESTS_OVERRIDE:-${CONCURRENCY_REQUESTS:-${REQUESTS:-48}}}"

if [[ "$REQUESTS" != "48" ]]; then
  echo "T002 requires 48 requests per level; profile requests=$REQUESTS" >&2
  exit 2
fi
if [[ ! -x "$CANONICAL_BENCH" ]]; then
  echo "canonical benchmark driver missing or not executable: $CANONICAL_BENCH" >&2
  exit 2
fi
if [[ ! -d "$PINNED_BB_REPO" || ! -x "$PINNED_BB_BIN" ]]; then
  echo "pinned BetterBench missing: $PINNED_BB_REPO (run uv venv + uv pip install -e .)" >&2
  exit 2
fi

PINNED_SHA="$(env -u GIT_INDEX_FILE git -C "$PINNED_BB_REPO" rev-parse HEAD 2>/dev/null || true)"
if [[ "$PINNED_SHA" != "$PINNED_BB_COMMIT" ]]; then
  echo "BetterBench source must be $PINNED_BB_COMMIT; found ${PINNED_SHA:-unknown}" >&2
  exit 2
fi
PINNED_DIRTY="$(env -u GIT_INDEX_FILE git -C "$PINNED_BB_REPO" status --porcelain --untracked-files=no 2>/dev/null || true)"
if [[ -n "$PINNED_DIRTY" ]]; then
  echo "BetterBench source is dirty: $PINNED_BB_REPO" >&2
  exit 2
fi
if [[ "$("$PINNED_BB_BIN" --version 2>&1 | tail -1)" != *"0.6.0"* ]]; then
  echo "pinned BetterBench is not 0.6.0" >&2
  exit 2
fi
if [[ ! -x "$PINNED_BB_PY" ]] || ! "$PINNED_BB_PY" -c 'import betterbench' >/dev/null 2>&1; then
  echo "pinned BetterBench interpreter cannot import betterbench: $PINNED_BB_PY" >&2
  exit 2
fi
PINNED_MODULE="$("$PINNED_BB_PY" -c 'import betterbench, os; print(os.path.dirname(betterbench.__file__))' 2>/dev/null || true)"
PINNED_REPO_REAL="$(readlink -f "$PINNED_BB_REPO")"
PINNED_MODULE_REAL="$(readlink -f "$PINNED_MODULE")"
case "$PINNED_MODULE_REAL" in
  "$PINNED_REPO_REAL"/*) : ;;
  *) echo "pinned BetterBench module is outside $PINNED_BB_REPO: $PINNED_MODULE" >&2; exit 2 ;;
esac

mkdir -p "$(dirname "$CANONICAL_BB_LINK")"
if [[ -e "$CANONICAL_BB_LINK" || -L "$CANONICAL_BB_LINK" ]]; then
  LINK_TARGET="$(readlink -f "$CANONICAL_BB_LINK" 2>/dev/null || true)"
  if [[ "$LINK_TARGET" != "$(readlink -f "$PINNED_BB_BIN")" ]]; then
    echo "refusing to replace $CANONICAL_BB_LINK (target=$LINK_TARGET)" >&2
    exit 2
  fi
else
  ln -s "$PINNED_BB_BIN" "$CANONICAL_BB_LINK"
fi

LABEL="$(printf '%s' "$LABEL" | tr '[:upper:]' '[:lower:]' | tr -c 'a-z0-9._-' '-')"
if [[ -z "$LABEL" || "$LABEL" == "-" ]]; then
  echo "label must contain alphanumeric characters" >&2
  exit 2
fi

if [[ "$CACHE_STATE" == "auto" ]]; then
  if [[ -n "$MOCK_PORT" ]]; then
    CACHE_STATE="cold"
  else
    echo "live benchmark requires --cache-state cold|warm" >&2
    exit 2
  fi
fi
if [[ "$CACHE_STATE" != "cold" && "$CACHE_STATE" != "warm" ]]; then
  echo "cache state must be cold or warm, got: $CACHE_STATE" >&2
  exit 2
fi

DATE="$(date -u +%Y-%m-%d)"
if [[ "$LABEL" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}- ]]; then
  LABEL="${LABEL:11}"
fi
RUN_LABEL="$DATE-$LABEL"
case "$OUT_ROOT" in
  /*) : ;;
  *) OUT_ROOT="$REPO_ROOT/$OUT_ROOT" ;;
esac
mkdir -p "$OUT_ROOT"
RUN_ROOT="$OUT_ROOT/$RUN_LABEL"
if [[ -e "$RUN_ROOT" ]]; then
  echo "refusing to reuse existing run root: $RUN_ROOT (use a unique --label)" >&2
  exit 2
fi
mkdir -p "$RUN_ROOT"

MOCK_PID=""
# shellcheck disable=SC2317
cleanup_mock() {
  if [[ -n "$MOCK_PID" ]] && kill -0 "$MOCK_PID" 2>/dev/null; then
    kill "$MOCK_PID" 2>/dev/null || true
    wait "$MOCK_PID" 2>/dev/null || true
  fi
}
cleanup_all() {
  if [[ -n "${METRICS_SAMPLER_PID:-}" ]] && kill -0 "$METRICS_SAMPLER_PID" 2>/dev/null; then
    kill "$METRICS_SAMPLER_PID" 2>/dev/null || true
    wait "$METRICS_SAMPLER_PID" 2>/dev/null || true
  fi
  cleanup_mock
}
trap cleanup_all EXIT INT TERM

if [[ -n "$MOCK_PORT" ]]; then
  CONTAINER="mock"
  URL="http://127.0.0.1:$MOCK_PORT"
  python3 "$REPO_ROOT/bench/mock_engine.py" "$MOCK_PORT" >"$RUN_ROOT/mock.log" 2>&1 &
  MOCK_PID=$!
  READY=0
  for _ in $(seq 1 100); do
    if curl -fsS -m1 "$URL/health" >/dev/null 2>&1; then READY=1; break; fi
    if ! kill -0 "$MOCK_PID" 2>/dev/null; then break; fi
    sleep 0.05
  done
  if [[ "$READY" != "1" ]]; then
    echo "mock engine failed to start on $URL" >&2
    exit 1
  fi
fi

if [[ -z "$MOCK_PORT" ]]; then
  BENCH_EXPECT_SHA="$BENCH_EXPECT_SHA" python3 - "$CONTAINER" "$RUN_ROOT" "$CACHE_STATE" "$REPO_ROOT" <<'PY'
import json
import os
import subprocess
import sys
from pathlib import Path

container = sys.argv[1]
root = Path(sys.argv[2])
cache_state = sys.argv[3]
repo_root = Path(sys.argv[4])

try:
    raw = subprocess.check_output(["podman", "inspect", container], text=True, stderr=subprocess.DEVNULL)
    inspected = json.loads(raw)
except (subprocess.CalledProcessError, json.JSONDecodeError, OSError) as exc:
    raise SystemExit(f"live provenance gate: podman inspect failed for {container}: {exc}")

if len(inspected) != 1:
    raise SystemExit(f"live provenance gate: podman inspect returned {len(inspected)} records")

c = inspected[0]
config = c.get("Config") or {}
env_entries = config.get("Env") or []
container_env = {}
for item in env_entries:
    if "=" in item:
        key, value = item.split("=", 1)
        container_env[key] = value

image_tag = c.get("ImageName")
image_id = c.get("Image")
image_digest = c.get("ImageDigest")
checkpoint_path = container_env.get("SPEEDY_MODEL_PATH") or container_env.get("TARGET_MODEL")
checkpoint_source = ""
engine_mount = ""

if not image_tag:
    raise SystemExit("live provenance gate: ImageName missing")
if not image_id:
    raise SystemExit("live provenance gate: Image ID missing")
if not image_digest:
    raise SystemExit("live provenance gate: immutable ImageDigest missing")
if not isinstance(image_digest, str) or not image_digest.startswith("sha256:"):
    raise SystemExit("live provenance gate: ImageDigest is not a sha256 digest")
if not checkpoint_path:
    raise SystemExit("live provenance gate: SPEEDY_MODEL_PATH missing")

source_file = Path(checkpoint_path) / ".source"
try:
    checkpoint_source = source_file.read_text(encoding="utf-8").strip()
except (OSError, UnicodeDecodeError):
    raise SystemExit(f"live provenance gate: checkpoint .source missing: {source_file}")
if not checkpoint_source:
    raise SystemExit(f"live provenance gate: checkpoint .source empty: {source_file}")

for mount in c.get("Mounts") or []:
    if mount.get("Destination") == "/opt/sglang":
        engine_mount = mount.get("Source") or ""
        break
if not engine_mount:
    raise SystemExit("live provenance gate: /opt/sglang engine mount missing")

try:
    engine_sha = subprocess.check_output(
        ["env", "-u", "GIT_INDEX_FILE", "git", "-C", engine_mount, "rev-parse", "HEAD"],
        text=True,
        stderr=subprocess.DEVNULL,
    ).strip()
    engine_branch = subprocess.check_output(
        ["env", "-u", "GIT_INDEX_FILE", "git", "-C", engine_mount, "branch", "--show-current"],
        text=True,
        stderr=subprocess.DEVNULL,
    ).strip()
except (subprocess.CalledProcessError, OSError):
    raise SystemExit(f"live provenance gate: engine mount is not a Git worktree: {engine_mount}")
if not engine_sha:
    raise SystemExit("live provenance gate: engine commit SHA missing")

# The worktree is mounted live: HEAD or files may differ from what the engine imported.
expect_sha = os.environ.get("BENCH_EXPECT_SHA", "")
if not expect_sha:
    raise SystemExit("live provenance gate: --expect-sha REV is required for live runs")
try:
    expect_full = subprocess.check_output(
        ["env", "-u", "GIT_INDEX_FILE", "git", "-C", engine_mount, "rev-parse", "--verify", expect_sha + "^{commit}"],
        text=True, stderr=subprocess.DEVNULL,
    ).strip()
except (subprocess.CalledProcessError, OSError):
    raise SystemExit(f"live provenance gate: --expect-sha {expect_sha} unknown in {engine_mount}")
if expect_full != engine_sha:
    raise SystemExit(f"live provenance gate: engine mount {engine_mount} is at {engine_sha[:12]}, expected {expect_full[:12]}")
dirty = subprocess.check_output(
    ["env", "-u", "GIT_INDEX_FILE", "git", "-C", engine_mount, "status", "--porcelain", "--untracked-files=no"],
    text=True, stderr=subprocess.DEVNULL,
).strip()
if dirty and os.environ.get("BENCH_ALLOW_DIRTY") != "1":
    raise SystemExit(f"live provenance gate: engine mount is dirty ({len(dirty.splitlines())} files); commit first")
started = " ".join(c.get("State", {}).get("StartedAt", "").split()[:3])
commit_ts = int(subprocess.check_output(
    ["env", "-u", "GIT_INDEX_FILE", "git", "-C", engine_mount, "log", "-1", "--format=%ct", engine_sha], text=True).strip())
try:
    start_ts = float(subprocess.check_output(["date", "-d", started, "+%s"], text=True, stderr=subprocess.DEVNULL).strip()) if started else 0
except (subprocess.CalledProcessError, ValueError):
    raise SystemExit(f"live provenance gate: cannot parse container StartedAt {started!r}")
if start_ts and commit_ts > start_ts:
    raise SystemExit("live provenance gate: engine HEAD was committed after container start; restart the engine")


podman_argv = config.get("Cmd") or c.get("Args") or []
if isinstance(podman_argv, str):
    podman_argv = [podman_argv]
if not podman_argv:
    raise SystemExit("live provenance gate: podman argv missing")

sglang_env = {k: v for k, v in container_env.items() if k.startswith("SGLANG_")}
pid = c.get("State", {}).get("Pid")
if not pid:
    raise SystemExit("live provenance gate: container PID missing")
try:
    for item in Path("/proc", str(pid), "environ").read_bytes().split(b"\0"):
        if b"=" in item:
            key, value = item.split(b"=", 1)
            key_text = key.decode("utf-8", "replace")
            if key_text.startswith("SGLANG_"):
                sglang_env[key_text] = value.decode("utf-8", "replace")
except (OSError, UnicodeDecodeError):
    pass
native_modules_path = root / "loaded-modules.json"
configured_lowm = sglang_env.get("SGLANG_SM120_LOWM_MOE", "0")
lowm_enabled = configured_lowm not in ("", "0", "false", "False")
configured_lowm_so = sglang_env.get("SGLANG_SM120_LOWM_MOE_SO", "") if lowm_enabled else ""
if lowm_enabled and not configured_lowm_so:
    raise SystemExit("live provenance gate: LOWM enabled without SGLANG_SM120_LOWM_MOE_SO")
module_probe = subprocess.run(
    [
        sys.executable,
        str(repo_root / "tools" / "prov_modules.py"),
        str(pid),
        configured_lowm_so,
        str(native_modules_path),
    ],
    text=True,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
)
if module_probe.returncode:
    raise SystemExit(module_probe.stderr.strip() or "live provenance gate: loaded-module probe failed")
loaded_modules = json.loads(native_modules_path.read_text(encoding="utf-8"))
import re as _re
_SECRET = _re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL)", _re.I)
sglang_env = {k: ("<redacted>" if _SECRET.search(k) else v) for k, v in sglang_env.items()}
provenance = {
    "schema": "speedy.bench.podman-provenance.v1",
    "container": container,
    "cache_state_declared": cache_state,
    "image": {
        "tag": image_tag,
        "id": image_id,
        "digest": image_digest,
    },
    "engine": {
        "mount": engine_mount,
        "sha": engine_sha,
        "branch": engine_branch or None,
    },
    "checkpoint": {
        "path": checkpoint_path,
        "source": checkpoint_source,
    },
    "loaded_modules": loaded_modules,
    "podman_argv": podman_argv,
    "podman_args": c.get("Args") or [],
    "sglang_env": dict(sorted(sglang_env.items())),
}
(root / "podman-provenance.json").write_text(json.dumps(provenance, indent=2) + "\n", encoding="utf-8")
print(json.dumps({
    "container": container,
    "image_tag": image_tag,
    "image_digest": image_digest,
    "engine_sha": engine_sha,
    "checkpoint": checkpoint_path,
    "checkpoint_source": checkpoint_source,
    "sglang_env_count": len(sglang_env),
    "cache_state_declared": cache_state,
}, indent=2))
PY

  if ! curl -fsS -m10 "$URL/health" >/dev/null 2>&1; then
    echo "live provenance gate: engine health failed at $URL/health" >&2
    exit 1
  fi
  if ! curl -fsS -m10 "$URL/v1/models" >/dev/null 2>&1; then
    echo "live provenance gate: engine model list failed at $URL/v1/models" >&2
    exit 1
  fi
fi

cat > "$RUN_ROOT/wrapper.env" <<EOF
LEVELS=$LEVELS
REQUESTS=$REQUESTS
URL=$URL
MODEL=$MODEL
CACHE_STATE=$CACHE_STATE
CONTAINER=$CONTAINER
MOCK=$([[ "$CONTAINER" == "mock" ]] && echo 1 || echo 0)
EOF

# U2-PROV: in-window traffic reconciliation — sample the engine's /metrics
# counters while the canonical driver runs (live mode only). The canonical
# driver in luni-base is protected core and is not modified; this sampler is
# wrapper-side evidence for request/queue/token reconciliation.
METRICS_SAMPLER_PID=""
if [[ "$CONTAINER" != "mock" ]]; then
  METRICS_LOG="$RUN_ROOT/engine-metrics.jsonl"
  (
    trap 'exit 0' TERM INT
    while true; do
      ts="$(date -u +%Y-%m-%dT%H:%M:%S.%3NZ)"
      snap="$(curl -fsS -m5 "$URL/metrics" 2>/dev/null | grep -E '^sglang:(num_running_reqs|num_queue_reqs|prompt_tokens_total|generation_tokens_total|cached_tokens_total|kv_used_tokens|cache_hit_rate|gen_throughput)' || true)"
      if [ -n "$snap" ]; then
        printf '%s\n' "$snap" | python3 -c '
import json, sys
ts = sys.argv[1]
rec = {"utc": ts, "counters": {}}
for line in sys.stdin:
    line = line.strip()
    if not line or line.startswith("#"):
        continue
    name, _, val = line.rpartition(" ")
    try:
        rec["counters"][name] = float(val)
    except ValueError:
        pass
print(json.dumps(rec))' "$ts" >> "$METRICS_LOG"
      fi
      sleep 10 & wait $!
    done
  ) &
  METRICS_SAMPLER_PID=$!
  echo "metrics sampler pid=$METRICS_SAMPLER_PID log=$METRICS_LOG"
fi

set +e
BETTERBENCH_NO_UPDATE_CHECK=1 "$CANONICAL_BENCH" \
  --url "$URL" \
  --model "$MODEL" \
  --out "$OUT_ROOT" \
  --label "$RUN_LABEL" \
  --levels "$LEVELS" \
  --repeat "$REPEAT" \
  bb
BENCH_RC=$?
set -e

if [ -n "$METRICS_SAMPLER_PID" ]; then
  kill "$METRICS_SAMPLER_PID" 2>/dev/null || true
  wait "$METRICS_SAMPLER_PID" 2>/dev/null || true
  METRICS_SAMPLER_PID=""
  n_samples=$(wc -l < "$METRICS_LOG" 2>/dev/null || echo 0)
  echo "metrics sampler samples=$n_samples"
  if [ "$n_samples" -eq 0 ]; then
    echo "WARN: live run without /metrics samples; traffic reconciliation unavailable" >&2
    echo "metrics_samples=0" >> "$RUN_ROOT/WARNINGS"
  fi
fi

python3 - "$RUN_ROOT" "$URL" "$MODEL" "$LEVELS" "$REQUESTS" "$CACHE_STATE" "$CONTAINER" "$PINNED_BB_COMMIT" "$REPO_ROOT" <<'PY'
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import sys

root = Path(sys.argv[1])
url = sys.argv[2]
model = sys.argv[3]
levels_text = sys.argv[4]
requests = int(sys.argv[5])
cache_state = sys.argv[6]
container = sys.argv[7]
pinned_bb = sys.argv[8]
repo_root = Path(sys.argv[9])


def sh(*args):
    env = dict(os.environ)
    env.pop("GIT_INDEX_FILE", None)
    try:
        return subprocess.check_output(args, text=True, stderr=subprocess.DEVNULL, env=env).strip()
    except Exception:
        return ""


def git_repo(path):
    if not path:
        return None
    sha = sh("git", "-C", path, "rev-parse", "HEAD")
    if not sha:
        return None
    return {
        "path": path,
        "sha": sha,
        "branch": sh("git", "-C", path, "branch", "--show-current") or None,
        "dirty_count": len(sh("git", "-C", path, "status", "--porcelain").splitlines()),
    }


inspect = {}
podman_argv = []
container_env = {}
sglang_env = {}
live_image_tag = None
live_image_digest = None
live_engine_source = None
live_checkpoint_path = None
live_checkpoint_source = None
live_loaded_modules = None
provenance_path = root / "podman-provenance.json"

if container != "mock":
    try:
        provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"live provenance gate: missing valid provenance: {provenance_path}: {exc}")

    image = provenance.get("image") or {}
    engine = provenance.get("engine") or {}
    checkpoint = provenance.get("checkpoint") or {}
    live_image_tag = image.get("tag")
    live_image_digest = image.get("digest")
    live_engine_source = engine
    live_checkpoint_path = checkpoint.get("path")
    live_checkpoint_source = checkpoint.get("source")
    live_loaded_modules = provenance.get("loaded_modules")
    podman_argv = provenance.get("podman_argv") or []
    sglang_env = dict(provenance.get("sglang_env") or {})
    inspect = {
        "ImageName": image.get("tag"),
        "Image": image.get("id"),
        "ImageDigest": image.get("digest"),
        "Args": provenance.get("podman_args") or [],
        "Mounts": [{"Destination": "/opt/sglang", "Source": engine.get("mount", "")}],
        "Config": {
            "Cmd": podman_argv,
            "Env": [f"{key}={value}" for key, value in sglang_env.items()],
        },
    }
else:
    inspect = {}

config = inspect.get("Config", {}) if inspect else {}
container_env = {}
if container != "mock":
    container_env.update({k: v for k, v in sglang_env.items()})
else:
    env_entries = config.get("Env", []) or []
    for item in env_entries:
        if "=" in item:
            key, value = item.split("=", 1)
            container_env[key] = value
    podman_argv = []
    sglang_env = {}

identity_path = root / "benchmark-identity.json"
try:
    identity = json.loads(identity_path.read_text())
except Exception:
    identity = {"schema": "luni.benchmark.identity.v1"}

pid = identity.get("engine", {}).get("pid")
if pid:
    try:
        data = Path("/proc", str(pid), "environ").read_bytes()
        for item in data.split(b"\0"):
            if b"=" in item:
                key, value = item.split(b"=", 1)
                key_text = key.decode("utf-8", "replace")
                if key_text.startswith("SGLANG_"):
                    sglang_env[key_text] = value.decode("utf-8", "replace")
    except Exception:
        pass
import re as _re
_SECRET = _re.compile(r"(KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL)", _re.I)
sglang_env = {k: ("<redacted>" if _SECRET.search(k) else v) for k, v in sglang_env.items()}

mount_source = ""
for mount in inspect.get("Mounts", []) or []:
    if mount.get("Destination") == "/opt/sglang":
        mount_source = mount.get("Source", "")
        break

engine_source = git_repo(mount_source)
if engine_source is None:
    existing_engine = identity.get("engine", {}).get("source_repo")
    if isinstance(existing_engine, dict) and existing_engine.get("sha") not in (None, "unknown"):
        engine_source = existing_engine

if container == "mock":
    checkpoint_path = container_env.get("SPEEDY_MODEL_PATH") or container_env.get("TARGET_MODEL") or ""
    if not checkpoint_path:
        effective = identity.get("engine", {}).get("effective_flags", {})
        checkpoint_path = effective.get("model-path", "")
    checkpoint_source = ""
    if checkpoint_path:
        source_file = Path(checkpoint_path) / ".source"
        try:
            checkpoint_source = source_file.read_text(encoding="utf-8").strip()
        except (OSError, UnicodeDecodeError):
            checkpoint_source = ""
else:
    checkpoint_path = live_checkpoint_path or ""
    checkpoint_source = live_checkpoint_source or ""

if container == "mock":
    engine_sha = "mock-engine"
    image_tag = "mock"
    image_digest = None
    image_note = "bench/mock_engine.py test double; no GPU or container image"
else:
    engine_sha = (live_engine_source or {}).get("sha")
    engine_sha = engine_sha if engine_sha not in (None, "unknown", "") else None
    image_tag = live_image_tag
    image_digest = live_image_digest
    image_note = "immutable Podman image digest from pre-benchmark provenance gate"

if engine_sha:
    identity.setdefault("engine", {})["sha"] = engine_sha
identity.setdefault("engine", {})["image_tag"] = image_tag
identity.setdefault("engine", {})["image_digest"] = image_digest
identity.setdefault("engine", {})["image_note"] = image_note
identity["engine"]["podman_container"] = container
identity["engine"]["podman_argv"] = podman_argv
identity["engine"]["podman_args"] = inspect.get("Args") if inspect else []
identity["engine"]["sglang_env"] = dict(sorted(sglang_env.items()))
identity["engine"]["source_repo"] = engine_source or identity.get("engine", {}).get("source_repo", {"path": "unknown"})
identity["checkpoint"] = {"path": checkpoint_path or None, "source": checkpoint_source or None}
identity["loaded_modules_initial"] = live_loaded_modules
loaded_modules_final = None
if container != "mock" and isinstance(live_loaded_modules, dict):
    root_pid = live_loaded_modules.get("root_pid")
    configured_lowm = sglang_env.get("SGLANG_SM120_LOWM_MOE", "0")
    lowm_enabled = configured_lowm not in ("", "0", "false", "False")
    configured_lowm_so = sglang_env.get("SGLANG_SM120_LOWM_MOE_SO", "") if lowm_enabled else ""
    final_modules_path = root / "loaded-modules-final.json"
    module_probe = subprocess.run(
        [
            sys.executable,
            str(repo_root / "tools" / "prov_modules.py"),
            str(root_pid),
            configured_lowm_so,
            str(final_modules_path),
        ],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    if module_probe.returncode:
        raise SystemExit(module_probe.stderr.strip() or "loaded-module post-run probe failed")
    loaded_modules_final = json.loads(final_modules_path.read_text(encoding="utf-8"))
identity["loaded_modules"] = loaded_modules_final or live_loaded_modules
identity["cache_state"] = cache_state
identity["container"] = container
identity["podman_argv"] = podman_argv
identity["sglang_env"] = dict(sorted(sglang_env.items()))
identity["engine_sha"] = engine_sha
identity["image_tag"] = image_tag
identity["image_digest"] = image_digest
identity["checkpoint_path"] = checkpoint_path or None
identity["checkpoint_source"] = checkpoint_source or None
identity.setdefault("workload_profile", {})["levels"] = levels_text
identity["workload_profile"]["concurrency_requests"] = requests
identity["workload_profile"]["cache_state"] = cache_state
identity["workload_profile"]["betterbench_pin"] = pinned_bb
identity.setdefault("mock_run", container == "mock")
identity["url"] = url
identity["model_served"] = model

if container == "mock":
    identity.setdefault("qualification", {})
    identity["qualification"] = {
        "status": "unqualified",
        "reason": "mock engine: pipeline test only; no GPU performance reference",
    }

result_paths = sorted(root.rglob("results.json"), key=lambda p: p.stat().st_mtime)
parsed_results = []
qualification_failures = []
expected_levels = [int(x) for x in levels_text.split(",") if x]
for path in result_paths:
    try:
        candidate = json.loads(path.read_text())
    except Exception as exc:
        qualification_failures.append(f"{path.name}: invalid JSON: {exc}")
        continue
    parsed_results.append((path, candidate))
    by_level = {
        int(item.get("level")): item
        for item in (candidate.get("concurrency") or [])
        if item.get("level") is not None
    }
    for level in expected_levels:
        row = by_level.get(level)
        if row is None:
            qualification_failures.append(f"{path.name}: C{level} missing")
        elif row.get("ok") != requests or row.get("requests") != requests:
            qualification_failures.append(
                f"{path.name}: C{level} completed {row.get('ok')}/{row.get('requests')}"
            )
        elif not isinstance(row.get("aggregate_tps"), (int, float)) or row.get("aggregate_tps", 0) <= 0:
            qualification_failures.append(f"{path.name}: C{level} has no aggregate throughput")
if not result_paths:
    qualification_failures.append("no BetterBench results.json files")

metrics_path = root / "engine-metrics.jsonl"
metrics_info = {
    "samples": 0,
    "invalid_samples": 0,
    "counter_resets": [],
    "sha256": None,
}
last_totals = {}
if metrics_path.is_file():
    metrics_info["sha256"] = hashlib.sha256(metrics_path.read_bytes()).hexdigest()
    for line_number, line in enumerate(metrics_path.read_text(errors="replace").splitlines(), 1):
        try:
            sample = json.loads(line)
            counters = sample.get("counters")
        except (json.JSONDecodeError, AttributeError):
            metrics_info["invalid_samples"] += 1
            continue
        if not isinstance(counters, dict) or not counters:
            metrics_info["invalid_samples"] += 1
            continue
        metrics_info["samples"] += 1
        for name, value in counters.items():
            if not isinstance(value, (int, float)) or not math.isfinite(value):
                metrics_info["invalid_samples"] += 1
                continue
            if not name.split("{", 1)[0].endswith("_total"):
                continue
            previous = last_totals.get(name)
            if previous is not None and value < previous:
                metrics_info["counter_resets"].append({
                    "metric": name,
                    "sample": metrics_info["samples"],
                    "line": line_number,
                    "previous": previous,
                    "current": value,
                })
            last_totals[name] = value
identity["engine_metrics"] = metrics_info
if container != "mock":
    if metrics_info["samples"] == 0:
        qualification_failures.append("no in-window engine /metrics samples")
    if metrics_info["invalid_samples"]:
        qualification_failures.append(
            f"{metrics_info['invalid_samples']} invalid engine /metrics samples"
        )
    if metrics_info["counter_resets"]:
        qualification_failures.append(
            f"{len(metrics_info['counter_resets'])} engine counter reset(s)"
        )

if container != "mock" and qualification_failures:
    identity["qualification"] = {
        "status": "failed",
        "reason": "; ".join(qualification_failures),
    }

lines = [
    "# Benchmark Summary",
    "",
    f"- **Run:** `{root.name}`",
    f"- **UTC:** `{identity.get('utc', 'unknown')}`",
    f"- **Host:** `{identity.get('host', 'unknown')}`",
    f"- **Target:** `{url}`",
    f"- **Model:** `{model}`",
    f"- **Mode:** `{'mock' if container == 'mock' else 'live'}`",
    f"- **Cache state:** `{cache_state}`",
    f"- **Concurrencies:** {', '.join('C' + x for x in levels_text.split(',') if x)}",
    f"- **Requests per level:** `{requests}`",
    f"- **Qualification:** `{identity.get('qualification', {}).get('status', 'unknown')}`",
    "",
    "## Identity",
    "",
    f"- Engine SHA: `{engine_sha or 'unknown'}`",
    f"- Engine source: `{identity.get('engine', {}).get('source_repo', {}).get('path', 'unknown')}`",
    f"- Image tag: `{('mock' if container == 'mock' else (image_tag or 'unknown'))}`",
    f"- Image digest: `{image_digest or 'unknown'}`",
    f"- Checkpoint: `{checkpoint_path or 'unknown'}`",
    f"- Checkpoint source: `{checkpoint_source or 'unknown'}`",
    f"- Podman container: `{container}`",
    f"- SGLANG_* variables: `{len(sglang_env)}`",
    "",
]

if parsed_results:
    import statistics
    # Aggregate across ALL repeats; never report a single repeat as the result.
    level_rows = {}
    for _path, candidate in parsed_results:
        for item in (candidate.get("concurrency") or []):
            level = item.get("level")
            if level is None:
                continue
            row = level_rows.setdefault(level, {
                "ok": 0, "requests": 0, "repeats": 0,
                "agg": [], "decode": [], "ttft": [],
            })
            row["repeats"] += 1
            if isinstance(item.get("ok"), int) and isinstance(item.get("requests"), int):
                row["ok"] += item["ok"]
                row["requests"] += item["requests"]
            if isinstance(item.get("aggregate_tps"), (int, float)):
                row["agg"].append(item["aggregate_tps"])
            row["decode"] += [x for x in (item.get("decode_tps") or []) if isinstance(x, (int, float))]
            row["ttft"] += [x for x in (item.get("ttft_ms") or []) if isinstance(x, (int, float))]
    if level_rows:
        lines += [
            "## Concurrency results (all repeats pooled)",
            "",
            "| Level | OK (sum) | Repeats | Aggregate tok/s min/med/max | Decode med tok/s | TTFT p50 ms |",
            "|---:|---:|---:|---|---:|---:|",
        ]
        for level in sorted(level_rows):
            row = level_rows[level]
            ok_text = f"{row['ok']}/{row['requests']}" if row["requests"] else "unknown"
            if row["agg"]:
                lo, hi = min(row["agg"]), max(row["agg"])
                agg_text = (f"{lo:.1f}" if lo == hi
                            else f"{lo:.1f}/{statistics.median(row['agg']):.1f}/{hi:.1f}")
            else:
                agg_text = "unknown"
            dec_med = statistics.median(row["decode"]) if row["decode"] else None
            ttft_med = statistics.median(row["ttft"]) if row["ttft"] else None
            dec_text = f"{dec_med:.1f}" if dec_med is not None else "unknown"
            ttft_text = f"{ttft_med:.1f}" if ttft_med is not None else "unknown"
            lines.append(f"| C{level} | {ok_text} | {row['repeats']} | {agg_text} | {dec_text} | {ttft_text} |")
        lines.append("")
    prefill_rows = {}
    for _path, candidate in parsed_results:
        for item in (candidate.get("prefill") or []):
            depth = item.get("target_depth")
            if depth is None:
                continue
            prefill_rows.setdefault(depth, []).extend(
                x for x in (item.get("pp_tps") or []) if isinstance(x, (int, float)))
    if prefill_rows:
        lines += ["## Prefill results (all repeats pooled)", "", "| Target depth | Samples | pp tok/s min/med/max |", "|---:|---:|---:|"]
        for depth in sorted(prefill_rows):
            values = prefill_rows[depth]
            if values:
                stats = f"{min(values):.0f}/{statistics.median(values):.0f}/{max(values):.0f}"
            else:
                stats = "unknown"
            lines.append(f"| {depth} | {len(values)} | {stats} |")
        lines.append("")
else:
    lines += ["## Concurrency results", "", "No BetterBench results.json was produced.", ""]

summary_path = root / "summary.md"
summary_path.write_text("\n".join(lines))

artifacts = {}
for path in sorted(root.rglob("*")):
    if not path.is_file() or path == identity_path:
        continue
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    artifacts[str(path.relative_to(root))] = h.hexdigest()
identity["artifact_sha256"] = artifacts
identity_path.write_text(json.dumps(identity, indent=2) + "\n")

print(json.dumps({
    "run_root": str(root),
    "identity": str(identity_path),
    "summary": str(summary_path),
    "engine_sha": engine_sha,
    "image_tag": image_tag,
    "checkpoint_path": checkpoint_path or None,
    "cache_state": cache_state,
    "sglang_env_count": len(sglang_env),
    "qualification_status": identity.get("qualification", {}).get("status"),
}, indent=2))

if container != "mock" and qualification_failures:
    raise SystemExit(1)
PY

exit "$BENCH_RC"
