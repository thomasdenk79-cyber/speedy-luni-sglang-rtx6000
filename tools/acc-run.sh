#!/usr/bin/env bash
# One command: GSM8K 250 + MMLU 250 against the live engine, thinking on.
set -euo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
URL="http://127.0.0.1:8001"; MODEL="flash-next"; LABEL="run"; CONTAINER="speedy-8001"
OUT_ROOT="$REPO_ROOT/bench/runs"; CONC=8; GN=250; MN=250
CKPT="/srv/llm-models/Qwen3.8-Flash-Next-NVFP4"
DATA=/srv/llm-cache/speedy/eval-data
while [[ $# -gt 0 ]]; do
  case "$1" in
    --label) LABEL="$2"; shift 2 ;; --url) URL="$2"; shift 2 ;;
    --model) MODEL="$2"; shift 2 ;; --container) CONTAINER="$2"; shift 2 ;;
    --out-root) OUT_ROOT="$2"; shift 2 ;; --conc) CONC="$2"; shift 2 ;;
    --checkpoint) CKPT="$2"; shift 2 ;; --gsm8k-n) GN="$2"; shift 2 ;; --mmlu-n) MN="$2"; shift 2 ;;
    -h|--help) echo "Usage: tools/acc-run.sh [--label L] [--url U] [--model M] [--container C] [--checkpoint DIR] [--conc N]"; exit 0 ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
done
if [[ ! -s $DATA/gsm8k-test.jsonl || ! -s $DATA/mmlu.csv ]]; then
  mkdir -p "$DATA"; T="$(mktemp -d)"
  curl -fsSL -o "$DATA/gsm8k-test.jsonl" https://raw.githubusercontent.com/openai/grade-school-math/master/grade_school_math/data/test.jsonl
  curl -fsSL -o "$T/d.tar" https://people.eecs.berkeley.edu/~hendrycks/data.tar
  tar -C "$T" -xf "$T/d.tar" data/test
  python3 - "$T" "$DATA/mmlu.csv" <<'PY'
import csv, glob, os, sys
w = csv.writer(open(sys.argv[2], "w", newline="")); w.writerow(["Subject","Question","A","B","C","D","Answer"])
for f in sorted(glob.glob(sys.argv[1] + "/data/test/*_test.csv")):
    for r in csv.reader(open(f, newline="")): w.writerow([os.path.basename(f)[:-9]] + r[:6])
PY
  rm -rf "$T"
fi
curl -fsS -m10 "$URL/v1/models" >/dev/null || { echo "server not reachable at $URL" >&2; exit 1; }
RUN="$OUT_ROOT/$(date -u +%F)-$LABEL"; mkdir -p "$RUN"
python3 "$REPO_ROOT/tools/acc_eval.py" "$URL" "$MODEL" "$RUN/acc.jsonl" "$RUN/acc.json" "$GN" "$MN" "$CONC" | tee "$RUN/acc.log"
python3 - "$RUN" "$URL" "$MODEL" "$CKPT" "$CONTAINER" "$REPO_ROOT" "$GN" "$MN" "$CONC" <<'PY'
import hashlib, json, subprocess, sys, datetime, os
run, url, model, ckpt, ctr, repo, gn, mn, conc = sys.argv[1:]
def sh(*a):
    try: return subprocess.run(a, capture_output=True, text=True, timeout=30).stdout.strip() or None
    except Exception: return None
tpl = os.path.join(ckpt, "chat_template.jinja")
sha = hashlib.sha256(open(tpl, "rb").read()).hexdigest() if os.path.exists(tpl) else None
j = {"scores": json.load(open(run + "/acc.json.scores")),
     "identity": {"utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "url": url, "model_served": model,
       "method": "acc-kv.py (qwen38-flashnext), thinking ON, greedy, max_tokens 8192",
       "gsm8k_n": int(gn), "mmlu_n": int(mn), "mmlu_seed": 20261118, "concurrency": int(conc),
       "checkpoint": ckpt, "chat_template_sha256": sha,
       "repo_sha": sh("git", "-C", repo, "rev-parse", "HEAD"),
       "container": ctr, "image_id": sh("podman", "inspect", "-f", "{{.Image}}", ctr)}}
json.dump(j, open(run + "/acc.json", "w"), indent=2); os.remove(run + "/acc.json.scores")
print(json.dumps(j["scores"]))
PY
echo "acc.json: $RUN/acc.json"
