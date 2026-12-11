#!/usr/bin/env bash
# Accuracy v2: GSM8K 1319, MMLU >=1000, thinking ON/OFF, long-context needles,
# and paired FP8-KV vs NVFP4-KV comparison on T1.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# U2-PROV: persist the exact wrapper argv alongside tool invocations.
SELF_ARGV=("$0" "$@")
URL="http://127.0.0.1:30000"
MODEL="qwen3.8-flash-next"
LABEL="accuracy-v2"
CONTAINER="speedy-prod"
OUT_ROOT="$REPO_ROOT/bench/runs"
CONC=8
GN=1319
MN=1000
CKPT="/srv/llm-models/Qwen3.8-Flash-Next-FP4-Local"
ENGINE="/srv/community-repos/speedy-wt/A05"
DATA="/srv/llm-cache/speedy/eval-data"
THINKING="both"
KV_MODE="auto"
CACHE_STATE="warm"
LONG_CONTEXT=1
DEPTHS="64k,128k,256k"
POSITIONS="10,50,90"
LONG_THINKING="off"
SEED=20261118

usage() {
  cat <<'USAGE'
Usage: tools/acc-run.sh [OPTIONS]

Options:
  --label LABEL         Run label suffix (default: accuracy-v2)
  --url URL             Engine URL (default: http://127.0.0.1:30000)
  --model NAME          Served model name (default: qwen3.8-flash-next)
  --container NAME      Podman container (default: speedy-prod)
  --out-root DIR        Result root (default: bench/runs)
  --conc N              Request concurrency (default: 8)
  --gsm8k-n N           GSM8K test items (default: 1319)
  --mmlu-n N            Subject-stratified MMLU items (default: 1000)
  --thinking MODE       on|off|both (default: both)
  --kv-mode MODE        auto|fp8|nvfp4|both (default: auto)
  --cache-state STATE   cold|warm|unknown (default: warm)
  --no-long-context     Skip 64K/128K/256K needle tests
  --depths CSV          Long-context depths (default: 64k,128k,256k)
  --positions CSV       Needle positions in percent (default: 10,50,90)
  --long-thinking MODE  on|off for long-context (default: off)
  --checkpoint DIR      FP4-Local checkpoint path
  --engine DIR          T1 engine worktree
  --seed N              Fixed MMLU seed (default: 20261118)
  -h, --help            Show this help

Comparison mode (--kv-mode both) restarts T1 on 127.0.0.1:30000 for
fp8_e4m3 and nvfp4, runs the same prompts and cache state, writes paired
McNemar significance to acc.compare.json, and restores production at exit.
USAGE
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --label) LABEL="$2"; shift 2 ;;
    --label=*) LABEL="${1#*=}"; shift ;;
    --url) URL="$2"; shift 2 ;;
    --url=*) URL="${1#*=}"; shift ;;
    --model) MODEL="$2"; shift 2 ;;
    --model=*) MODEL="${1#*=}"; shift ;;
    --container) CONTAINER="$2"; shift 2 ;;
    --container=*) CONTAINER="${1#*=}"; shift ;;
    --out-root) OUT_ROOT="$2"; shift 2 ;;
    --out-root=*) OUT_ROOT="${1#*=}"; shift ;;
    --conc) CONC="$2"; shift 2 ;;
    --conc=*) CONC="${1#*=}"; shift ;;
    --gsm8k-n) GN="$2"; shift 2 ;;
    --gsm8k-n=*) GN="${1#*=}"; shift ;;
    --mmlu-n) MN="$2"; shift 2 ;;
    --mmlu-n=*) MN="${1#*=}"; shift ;;
    --thinking) THINKING="$2"; shift 2 ;;
    --thinking=*) THINKING="${1#*=}"; shift ;;
    --kv-mode) KV_MODE="$2"; shift 2 ;;
    --kv-mode=*) KV_MODE="${1#*=}"; shift ;;
    --cache-state) CACHE_STATE="$2"; shift 2 ;;
    --cache-state=*) CACHE_STATE="${1#*=}"; shift ;;
    --no-long-context) LONG_CONTEXT=0; shift ;;
    --depths) DEPTHS="$2"; shift 2 ;;
    --depths=*) DEPTHS="${1#*=}"; shift ;;
    --positions) POSITIONS="$2"; shift 2 ;;
    --positions=*) POSITIONS="${1#*=}"; shift ;;
    --long-thinking) LONG_THINKING="$2"; shift 2 ;;
    --long-thinking=*) LONG_THINKING="${1#*=}"; shift ;;
    --checkpoint) CKPT="$2"; shift 2 ;;
    --checkpoint=*) CKPT="${1#*=}"; shift ;;
    --engine) ENGINE="$2"; shift 2 ;;
    --engine=*) ENGINE="${1#*=}"; shift ;;
    --seed) SEED="$2"; shift 2 ;;
    --seed=*) SEED="${1#*=}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

case "$THINKING" in on|off|both) ;; *) echo "--thinking must be on, off, or both" >&2; exit 2 ;; esac
case "$KV_MODE" in auto|fp8|nvfp4|both) ;; *) echo "--kv-mode must be auto, fp8, nvfp4, or both" >&2; exit 2 ;; esac
case "$CACHE_STATE" in cold|warm|unknown) ;; *) echo "--cache-state must be cold, warm, or unknown" >&2; exit 2 ;; esac
case "$LONG_THINKING" in on|off) ;; *) echo "--long-thinking must be on or off" >&2; exit 2 ;; esac
[[ "$CONC" =~ ^[1-9][0-9]*$ ]] || { echo "--conc must be positive" >&2; exit 2; }
[[ "$GN" =~ ^[1-9][0-9]*$ ]] || { echo "--gsm8k-n must be positive" >&2; exit 2; }
[[ "$MN" =~ ^[1-9][0-9]*$ ]] || { echo "--mmlu-n must be positive" >&2; exit 2; }

LABEL="$(printf '%s' "$LABEL" | tr '[:upper:]' '[:lower:]' | tr -c 'a-z0-9._-' '-')"
if [[ -z "$LABEL" || "$LABEL" == "-" ]]; then
  echo "label must contain alphanumeric characters" >&2
  exit 2
fi

# U2-PROV: persist exact tool argv + exit codes (sanitize-before-record).
# A value is redacted when it follows a secret-named flag or is itself
# NAME=value with a secret-named NAME. The tools take no secrets by argv
# today; this keeps the record safe if that ever changes.
record_invocation() {
  local inv_file="$1" utc_start="$2" utc_end="$3" rc="$4"
  shift 4
  python3 - "$inv_file" "$utc_start" "$utc_end" "$rc" "$REPO_ROOT" "$@" <<'PY'
import json, sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

inv, t0, t1, rc, repo_root, *argv = sys.argv[1:]
spec = spec_from_file_location("prov_redact", Path(repo_root) / "tools" / "prov_redact.py")
module = module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(module)
out = module.sanitize_argv(argv)
with open(inv, "a", encoding="utf-8") as fh:
    fh.write(json.dumps({"utc_start": t0, "utc_end": t1,
                         "exit_code": int(rc), "argv": out}) + "\n")
PY
}

run_logged_tool() {
  local inv_file="$1" log_file="$2"
  shift 2
  local start end rc
  start="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  if "$@" 2>&1 | tee "$log_file"; then rc=0; else rc="${PIPESTATUS[0]}"; fi
  end="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
  record_invocation "$inv_file" "$start" "$end" "$rc" "$@"
  return "$rc"
}

mkdir -p "$DATA"
T=""
if [[ ! -s "$DATA/gsm8k-test.jsonl" || ! -s "$DATA/mmlu.csv" ]]; then
  T="$(mktemp -d /tmp/opencode/acc-data.XXXXXX)"
  if [[ ! -s "$DATA/gsm8k-test.jsonl" ]]; then
    curl -fsSL --retry 3 --retry-delay 2 -o "$DATA/gsm8k-test.jsonl" \
      https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/data/test.jsonl
  fi
  if [[ ! -s "$DATA/mmlu.csv" ]]; then
    curl -fsSL --retry 3 --retry-delay 2 -o "$T/mmlu.tar" \
      https://people.eecs.berkeley.edu/~hendrycks/data.tar
    tar -C "$T" -xf "$T/mmlu.tar" data/test
    python3 - "$T" "$DATA/mmlu.csv" <<'PY'
import csv
import glob
import os
import sys

root = sys.argv[1]
out = sys.argv[2]
with open(out, "w", newline="", encoding="utf-8") as stream:
    writer = csv.writer(stream)
    writer.writerow(["Subject", "Question", "A", "B", "C", "D", "Answer"])
    for path in sorted(glob.glob(os.path.join(root, "data", "test", "*_test.csv"))):
        subject = os.path.basename(path)[:-9]
        with open(path, newline="", encoding="utf-8") as source:
            for row in csv.reader(source):
                writer.writerow([subject] + row[:6])
PY
  fi
fi
[[ -z "$T" ]] || rm -rf "$T"

case "$OUT_ROOT" in
  /*) : ;;
  *) OUT_ROOT="$REPO_ROOT/$OUT_ROOT" ;;
esac
mkdir -p "$OUT_ROOT"

RESTORE_PRODUCTION=0
cleanup() {
  if [[ "$RESTORE_PRODUCTION" == "1" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$REPO_ROOT/bench/profiles/prod.env"
    set +a
    export SPEEDY_KV_DTYPE=nvfp4
    echo "Restoring production: $ENGINE on 127.0.0.1:30000" >&2
    "$REPO_ROOT/container/run.sh" >&2 || true
  fi
}
trap cleanup EXIT INT TERM

wait_ready() {
  local deadline=$((SECONDS + 3600))
  while ((SECONDS < deadline)); do
    if curl -fsS -m10 "$URL/v1/models" >/dev/null 2>&1; then
      curl -fsS -m30 -H 'Content-Type: application/json' \
        -d '{"model":"qwen3.8-flash-next","messages":[{"role":"user","content":"Reply exactly: READY"}],"temperature":0,"max_tokens":8,"stream":false,"chat_template_kwargs":{"enable_thinking":false}}' \
        "$URL/v1/chat/completions" >/dev/null 2>&1 && return 0
    fi
    if [[ -n "$CONTAINER" ]] && ! podman container exists "$CONTAINER" >/dev/null 2>&1; then
      sleep 10
    else
      sleep 10
    fi
  done
  echo "server did not become ready on $URL within 3600 seconds" >&2
  podman logs --tail 100 "$CONTAINER" >&2 2>/dev/null || true
  return 1
}

start_t1_arm() {
  local mode="$1"
  case "$mode" in fp8) mode="fp8_e4m3" ;; nvfp4) mode="nvfp4" ;; *) return 2 ;; esac

  set -a
  # shellcheck disable=SC1091
  source "$REPO_ROOT/bench/profiles/dev-bench.env"
  set +a
  export SPEEDY_KV_DTYPE="$mode"
  export SPEEDY_ENGINE="$ENGINE"
  export SPEEDY_NAME="$CONTAINER"
  export SPEEDY_PORT=30000
  export SPEEDY_SERVED_NAME="$MODEL"

  echo "Starting T1 $mode on $URL (A05 $ENGINE)"
  "$REPO_ROOT/container/run.sh"
  wait_ready

  local actual
  actual="$(curl -fsS -m30 "$URL/get_server_info" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("kv_cache_dtype","unknown"))')"
  if [[ "$actual" != "$mode" ]]; then
    echo "KV dtype mismatch: requested=$mode actual=$actual" >&2
    return 1
  fi
}

run_one() {
  local arm="$1"
  local arm_label="$2"
  local run_root="$OUT_ROOT/$(date -u +%F)-${arm_label}"

  if [[ -e "$run_root" ]]; then
    echo "refusing to reuse existing run root: $run_root" >&2
    exit 2
  fi
  mkdir -p "$run_root"

  # Persist sanitized wrapper argv for every arm, not only comparison runs.
  python3 - "$run_root/acc-run-self.json" "$0" "$REPO_ROOT" "${SELF_ARGV[@]:1}" <<'PY'
import json, sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

path, script, repo_root, *argv = sys.argv[1:]
spec = spec_from_file_location("prov_redact", Path(repo_root) / "tools" / "prov_redact.py")
module = module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(module)
with open(path, "w", encoding="utf-8") as fh:
    json.dump({
        "script": module.sanitize_argv([script])[0],
        "argv": module.sanitize_argv(argv),
    }, fh, indent=2)
    fh.write("\n")
PY

  local long_args=(--long-context)
  if [[ "$LONG_CONTEXT" == "0" ]]; then
    long_args=()
  fi

  echo "Running accuracy $arm_label: GSM $GN, MMLU $MN, thinking $THINKING"
  run_logged_tool "$run_root/tool-invocations.jsonl" "$run_root/acc.log" \
    python3 "$REPO_ROOT/tools/acc_eval.py" \
    --url "$URL" --model "$MODEL" \
    --out-jsonl "$run_root/acc.jsonl" --out-json "$run_root/acc.json" \
    --gsm8k-n "$GN" --mmlu-n "$MN" --conc "$CONC" \
    --thinking "$THINKING" --kv-mode "$arm" \
    --cache-state "$CACHE_STATE" --depths "$DEPTHS" --positions "$POSITIONS" \
    --long-thinking "$LONG_THINKING" --checkpoint "$CKPT" --engine "$ENGINE" \
    --container "$CONTAINER" --repo "$REPO_ROOT" --seed "$SEED" \
    "${long_args[@]}"

  echo "$run_root/acc.json"
}

curl -fsS -m10 "$URL/v1/models" >/dev/null || {
  echo "server not reachable at $URL" >&2
  exit 1
}

if [[ "$KV_MODE" == "both" ]]; then
  RESTORE_PRODUCTION=1

  start_t1_arm fp8
  FP8_RUN="$(run_one fp8 "${LABEL}-fp8")"

  start_t1_arm nvfp4
  NVFP4_RUN="$(run_one nvfp4 "${LABEL}-nvfp4")"

  FP8_DIR="$(dirname "$FP8_RUN")"
  NVFP4_DIR="$(dirname "$NVFP4_RUN")"
  COMPARE_ROOT="$OUT_ROOT/$(date -u +%F)-${LABEL}-compare"
  if [[ -e "$COMPARE_ROOT" ]]; then
    echo "refusing to reuse existing comparison root: $COMPARE_ROOT" >&2
    exit 2
  fi
  mkdir -p "$COMPARE_ROOT"

  # U2-PROV: record the wrapper's own argv for reconciliation alongside the
  # comparator invocation record.
  python3 - "$COMPARE_ROOT/acc-run-self.json" "$0" "$REPO_ROOT" "${SELF_ARGV[@]:1}" <<'PY'
import json, sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

path, script, repo_root, *argv = sys.argv[1:]
spec = spec_from_file_location("prov_redact", Path(repo_root) / "tools" / "prov_redact.py")
module = module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(module)
with open(path, "w", encoding="utf-8") as fh:
    json.dump({
        "script": module.sanitize_argv([script])[0],
        "argv": module.sanitize_argv(argv),
    }, fh, indent=2)
    fh.write("\n")
PY

  run_logged_tool "$COMPARE_ROOT/tool-invocations.jsonl" "$COMPARE_ROOT/acc.compare.log" \
    python3 "$REPO_ROOT/tools/acc_compare.py" \
    --base-label fp8 --candidate-label nvfp4 \
    --base-json "$FP8_DIR/acc.json" --candidate-json "$NVFP4_DIR/acc.json" \
    --base-jsonl "$FP8_DIR/acc.jsonl" --candidate-jsonl "$NVFP4_DIR/acc.jsonl" \
    --out "$COMPARE_ROOT/acc.compare.json"

  echo "FP8: $FP8_DIR/acc.json"
  echo "NVFP4: $NVFP4_DIR/acc.json"
  echo "COMPARISON: $COMPARE_ROOT/acc.compare.json"

elif [[ "$KV_MODE" == "fp8" || "$KV_MODE" == "nvfp4" ]]; then
  RESTORE_PRODUCTION=1
  start_t1_arm "$KV_MODE"
  run_one "$KV_MODE" "${LABEL}-${KV_MODE}"

else
  DETECTED="$(curl -fsS -m30 "$URL/get_server_info" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("kv_cache_dtype","auto"))')"
  case "$DETECTED" in fp8_e4m3) DETECTED="fp8" ;; fp4_e2m1|nvfp4) DETECTED="nvfp4" ;; *) DETECTED="auto" ;; esac
  run_one "$DETECTED" "${LABEL}-${DETECTED}"
fi
