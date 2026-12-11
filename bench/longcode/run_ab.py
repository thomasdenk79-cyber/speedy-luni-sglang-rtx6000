#!/usr/bin/env python3
"""C4 long-code A/B driver (OpenAI-compatible chat, streaming). Stdlib only.

Each of 4 tasks runs: turn 1 (fix bug) -> apply diff + check.py, turn 2 (continuation on the
same prefix) -> apply + check2.py; one retry turn per stage on apply/check failure.
`--dry-run` starts a local fake SSE server returning the reference diffs (offline self-test).
"""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, threading, time
import urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
SYSTEM = ("You are a concise expert coding assistant. Answer with ONLY a unified diff (paths relative "
          "to the repository root, `a/` and `b/` prefixes) inside a single ```diff fenced block.")
ASK = "\n\nReply with ONLY the unified diff in one ```diff block. No explanation."


def render_messages(task, repo):
    parts = ["Repository snapshot:\n"]
    for rel in task["files"]:
        parts.append(f"### {rel}\n```python\n{(Path(repo) / rel).read_text()}\n```\n")
    parts.append(f"\n## Issue\n{task['issue']}{ASK}")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "".join(parts)}]


def extract_diff(text):
    blocks = re.findall(r"```(?:diff|patch)?[^\n]*\n(.*?)```", text or "", re.S)
    blocks = [b for b in blocks if re.search(r"^(---|\+\+\+|@@|a/\S)", b, re.M)]
    if blocks:
        return blocks[-1]
    return text if text and re.search(r"^@@", text, re.M) else ""


def normalize_diff(diff):
    """Restore missing ---/+++ markers on bare 'a/path' / 'b/path' header lines."""
    out = []
    for ln in diff.splitlines():
        if re.match(r"^a/\S+$", ln):
            ln = "--- " + ln
        elif re.match(r"^b/\S+$", ln):
            ln = "+++ " + ln
        out.append(ln)
    return "\n".join(out) + "\n"


def content_apply(diff, repo):
    """Fallback for malformed hunk headers/line numbers: replace each hunk's old block
    (context + '-' lines) by its new block (context + '+' lines), matched by content.
    Identical for every arm; returns error text or '' on success."""
    path, hunks, cur = None, [], None
    for ln in diff.splitlines():
        m = re.match(r"^(?:\+\+\+|---)\s+(?:[ab]/)?(\S+)", ln)
        if m and m.group(1) != "/dev/null":
            path = m.group(1)
            continue
        if ln.startswith("@@"):
            cur = [path, [], []]
            hunks.append(cur)
            continue
        if cur is None:
            continue
        tag, body = (ln[:1], ln[1:]) if ln else (" ", "")
        if tag in " -":
            cur[1].append(body)
        if tag in " +":
            cur[2].append(body)
    if not hunks:
        return "no hunks"
    for fpath, old, new in hunks:
        if not fpath:
            return "hunk without file header"
        f = repo / fpath
        if not f.is_file():
            return f"file not found: {fpath}"
        lines = f.read_text().split("\n")
        while old and not old[-1].strip() and new and not new[-1].strip():
            old.pop(); new.pop()
        key = [x.rstrip() for x in old]
        hit = next((i for i in range(len(lines) - len(old) + 1)
                    if [x.rstrip() for x in lines[i:i + len(old)]] == key), None) if old else None
        if hit is None:
            return f"old block not found in {fpath}"
        lines[hit:hit + len(old)] = new
        f.write_text("\n".join(lines))
    return ""


def apply_and_check(diff, repo, check):
    """Apply diff in-place on repo (a temp copy); return (applied, passed, error_text)."""
    if not diff.strip():
        return False, False, "no unified diff found in the answer"
    diff = normalize_diff(diff)
    err = ""
    for p in ("-p1", "-p0"):
        dry = subprocess.run(["patch", p, "--batch", "--forward", "--dry-run", "-d", str(repo)],
                             input=diff, capture_output=True, text=True)
        if dry.returncode == 0:
            subprocess.run(["patch", p, "--batch", "--forward", "-s", "-d", str(repo)],
                           input=diff, capture_output=True, text=True, check=True)
            break
        err = (dry.stdout + dry.stderr)[-1500:]
    else:
        cerr = content_apply(diff, repo)
        if cerr:
            return False, False, "patch failed to apply:\n" + err + "\ncontent fallback: " + cerr
    try:
        r = subprocess.run([sys.executable, "-B", str(check), str(repo)], capture_output=True,
                           text=True, timeout=120, cwd=tempfile.gettempdir())
    except subprocess.TimeoutExpired:
        return True, False, "tests timed out after 120 s"
    return True, r.returncode == 0, "" if r.returncode == 0 else "tests failed:\n" + (r.stdout + r.stderr)[-1500:]


class Client:
    def __init__(self, url, model, max_tokens, api_key=None):
        self.url, self.model, self.max_tokens, self.key = url.rstrip("/"), model, max_tokens, api_key

    def chat(self, messages):
        body = {"model": self.model, "messages": messages, "temperature": 0, "seed": 0,
                "max_tokens": self.max_tokens, "stream": True, "stream_options": {"include_usage": True},
                "chat_template_kwargs": {"enable_thinking": False}}
        hdr = {"Content-Type": "application/json"}
        if self.key:
            hdr["Authorization"] = "Bearer " + self.key
        rec = {"t_start": time.time(), "t_first_out": None, "t_end": None, "http_status": None,
               "error": None, "prompt_tokens": None, "cached_tokens": None, "completion_tokens": None,
               "finish_reason": None}
        content = []
        req = urllib.request.Request(self.url + "/v1/chat/completions", json.dumps(body).encode(), hdr)
        try:
            with urllib.request.urlopen(req, timeout=3600) as resp:
                rec["http_status"] = resp.status
                for raw in resp:
                    line = raw.decode("utf-8", "replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    ev = json.loads(data)
                    for ch in ev.get("choices") or []:
                        d = ch.get("delta") or {}
                        piece = d.get("content") or ""
                        if (piece or d.get("reasoning_content")) and rec["t_first_out"] is None:
                            rec["t_first_out"] = time.time()
                        content.append(piece)
                        rec["finish_reason"] = ch.get("finish_reason") or rec["finish_reason"]
                    u = ev.get("usage")
                    if u:
                        rec["prompt_tokens"] = u.get("prompt_tokens")
                        rec["completion_tokens"] = u.get("completion_tokens")
                        rec["cached_tokens"] = (u.get("prompt_tokens_details") or {}).get("cached_tokens")
        except urllib.error.HTTPError as e:
            rec["http_status"], rec["error"] = e.code, f"HTTP {e.code}: {e.read()[:300]!r}"
        except Exception as e:  # network / protocol errors
            rec["error"] = f"{type(e).__name__}: {e}"[:300]
        rec["t_end"] = time.time()
        if rec["t_first_out"]:
            rec["ttft_s"] = rec["t_first_out"] - rec["t_start"]
        rec["latency_s"] = rec["t_end"] - rec["t_start"]
        return "".join(content), rec


def run_task(tdir, client, out, results):
    task = json.loads((tdir / "task.json").read_text())
    work = Path(tempfile.mkdtemp(prefix=f"longcode-{task['id']}-"))
    repo = work / "repo"
    shutil.copytree(tdir / "repo", repo)
    msgs = render_messages(task, tdir / "repo")
    res = {"id": task["id"], "turns": [], "t_task_start": time.time()}
    for stage, issue_key, check in ((1, None, "check.py"), (2, "issue2", "check2.py")):
        if issue_key:
            msgs.append({"role": "user", "content": f"## Follow-up issue\n{task[issue_key]}{ASK}"})
        t0, ok = time.time(), False
        for attempt in (0, 1):
            text, rec = client.chat(msgs)
            msgs.append({"role": "assistant", "content": text})
            snap = work / f"snap-{stage}-{attempt}"
            shutil.copytree(repo, snap)
            applied, ok, err = (False, False, rec["error"]) if rec["error"] else \
                apply_and_check(extract_diff(text), snap, tdir / check)
            rec.update(stage=stage, attempt=attempt, patch_applied=applied, check_pass=ok,
                       check_error=err[:600] if err else None, answer_chars=len(text))
            res["turns"].append(rec)
            (out / "answers").mkdir(exist_ok=True)
            (out / "answers" / f"{task['id']}-s{stage}-a{attempt}.txt").write_text(text)
            if ok:
                shutil.rmtree(repo)
                snap.rename(repo)
                break
            shutil.rmtree(snap)
            if attempt == 0:
                msgs.append({"role": "user", "content": f"Your patch did not work:\n{err}\n\nFix it.{ASK}"})
        res[f"time_to_tested_patch_{stage}_s"] = (time.time() - t0) if ok else None
        res[f"success_{stage}"] = ok
    res["success"] = res["success_1"] and res["success_2"]
    res["t_task_end"] = time.time()
    shutil.rmtree(work, ignore_errors=True)
    results.append(res)


def sample_metrics(url, path, stop, key):
    with open(path, "a") as f:
        while True:
            try:
                req = urllib.request.Request(url.rstrip("/") + "/metrics",
                                             headers={"Authorization": "Bearer " + key} if key else {})
                with urllib.request.urlopen(req, timeout=4) as r:
                    txt = r.read().decode("utf-8", "replace")
                m = {}
                for ln in txt.splitlines():
                    if ln and not ln.startswith("#"):
                        k, _, v = ln.rpartition(" ")
                        try:
                            m[k] = float(v)
                        except ValueError:
                            pass
                f.write(json.dumps({"t": time.time(), "metrics": m}) + "\n")
            except Exception as e:
                f.write(json.dumps({"t": time.time(), "error": str(e)[:200]}) + "\n")
            f.flush()
            if stop.wait(5.0):
                break


def engine_metrics_delta(path):
    """Engine-side token counters over the run (first vs last /metrics sample);
    covers engines whose usage lacks prompt_tokens_details.cached_tokens."""
    try:
        rows = [json.loads(l) for l in open(path) if l.strip()]
    except OSError:
        return {}
    rows = [r.get("metrics") or r.get("counters") or {} for r in rows]
    rows = [r for r in rows if r]
    if len(rows) < 2:
        return {"engine_metric_samples": len(rows)}
    def tot(r, prefix):
        return sum(v for k, v in r.items() if k.startswith(prefix + "{") or k == prefix)
    d = {k: tot(rows[-1], "sglang:" + k) - tot(rows[0], "sglang:" + k)
         for k in ("prompt_tokens_total", "cached_tokens_total", "generation_tokens_total")}
    return {"engine_metric_samples": len(rows), "engine_prompt_tokens": d["prompt_tokens_total"],
            "engine_cached_tokens": d["cached_tokens_total"], "engine_generation_tokens": d["generation_tokens_total"],
            "engine_cache_ratio": d["cached_tokens_total"] / d["prompt_tokens_total"] if d["prompt_tokens_total"] else None}


def summarize(results, wall, args):
    turns = [t for r in results for t in r["turns"]]
    sp = sum(t["prompt_tokens"] or 0 for t in turns)
    sc = sum(t["cached_tokens"] or 0 for t in turns)
    comp = sum(t["completion_tokens"] or 0 for t in turns)
    agg = {"label": args.label, "model": args.model, "conc": args.conc, "batch_wall_s": wall,
           "completion_tokens": comp, "aggregate_tok_s": comp / wall if wall else None,
           "prompt_tokens": sp, "cached_tokens": sc, "cache_ratio": sc / sp if sp else None,
           "errors": sum(1 for t in turns if t["error"]), "tasks_ok": sum(r["success"] for r in results),
           "tasks": len(results)}
    agg.update(engine_metrics_delta(Path(args.out) / "metrics.jsonl"))
    f = lambda v: "-" if v is None else (f"{v:.2f}" if isinstance(v, float) else str(v))
    md = [f"# longcode A/B — {args.label}", "", f"model `{args.model}`, conc {args.conc}, url {args.url}", "",
          "| task | ok1 | ttp1 s | ok2 | ttp2 s | turns | TTFT s (per turn) | prompt | cached | out | errors |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in sorted(results, key=lambda r: r["id"]):
        ts = r["turns"]
        md.append(f"| {r['id']} | {r['success_1']} | {f(r['time_to_tested_patch_1_s'])} | {r['success_2']} | "
                  f"{f(r['time_to_tested_patch_2_s'])} | {len(ts)} | {' / '.join(f(t.get('ttft_s')) for t in ts)} | "
                  f"{sum(t['prompt_tokens'] or 0 for t in ts)} | {sum(t['cached_tokens'] or 0 for t in ts)} | "
                  f"{sum(t['completion_tokens'] or 0 for t in ts)} | {sum(1 for t in ts if t['error'])} |")
    md += ["", "## Aggregate", ""] + [f"- {k}: {f(v)}" for k, v in agg.items()]
    return agg, "\n".join(md) + "\n"


class FakeHandler(BaseHTTPRequestHandler):
    tasks = {}
    seen = set()
    lock = threading.Lock()

    def log_message(self, *a):
        pass

    def do_GET(self):
        body = b"# fake\nfake_num_running_reqs 1\n"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        msgs = req["messages"]
        tid = next(t for t, v in self.tasks.items() if v["issue"] in msgs[1]["content"])
        stage = 2 if any("Follow-up issue" in m["content"] for m in msgs if m["role"] == "user") else 1
        key = (tid, stage)
        with self.lock:  # t4 stage 1: first answer is garbage to exercise the retry path
            garbage = tid == "t4" and stage == 1 and key not in self.seen
            self.seen.add(key)
        diff = "nothing to see" if garbage else (HERE / "tasks" / tid / f"solution{stage}.diff").read_text()
        text = f"```diff\n{diff}```"
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        time.sleep(0.05)
        for i in range(0, len(text), 64):
            ev = {"choices": [{"index": 0, "delta": {"content": text[i:i + 64]}, "finish_reason": None}]}
            self.wfile.write(f"data: {json.dumps(ev)}\n\n".encode())
        plen = sum(len(m["content"]) for m in msgs) // 4
        usage = {"prompt_tokens": plen, "completion_tokens": len(text) // 4,
                 "prompt_tokens_details": {"cached_tokens": plen // 2 if len(msgs) > 2 else 0}}
        self.wfile.write(f"data: {json.dumps({'choices': [], 'usage': usage})}\n\ndata: [DONE]\n\n".encode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="")
    ap.add_argument("--model", default="default")
    ap.add_argument("--label", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--conc", type=int, default=4)
    ap.add_argument("--max-tokens", type=int, default=8192)
    ap.add_argument("--tasks", default="t1,t2,t3,t4")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tdirs = [HERE / "tasks" / t for t in args.tasks.split(",")]
    srv = None
    if args.dry_run:
        FakeHandler.tasks = {t.name: json.loads((t / "task.json").read_text()) for t in tdirs}
        # Oracle sanity: unpatched repo must fail check.py.
        for t in tdirs:
            rc = subprocess.run([sys.executable, "-B", str(t / "check.py"), str(t / "repo")],
                                capture_output=True, cwd=tempfile.gettempdir()).returncode
            print(f"{t.name}: check.py on unpatched repo rc={rc} ({'FAILS as expected' if rc else 'UNEXPECTED PASS'})")
            assert rc != 0
        srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeHandler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        args.url = f"http://127.0.0.1:{srv.server_address[1]}"
    if not args.url:
        ap.error("--url required unless --dry-run")
    args.url = re.sub(r"/v1/?$", "", args.url.rstrip("/"))
    key = os.environ.get("LONGCODE_API_KEY")
    client = Client(args.url, args.model, args.max_tokens, key)
    stop = threading.Event()
    (out / "metrics.jsonl").unlink(missing_ok=True)
    threading.Thread(target=sample_metrics, args=(args.url, out / "metrics.jsonl", stop, key), daemon=True).start()
    time.sleep(1.0)  # baseline sample before the first request
    results, sem = [], threading.Semaphore(args.conc)

    def worker(t):
        with sem:
            try:
                run_task(t, client, out, results)
            except Exception as e:
                results.append({"id": t.name, "turns": [], "success": False, "success_1": False,
                                "success_2": False, "time_to_tested_patch_1_s": None,
                                "time_to_tested_patch_2_s": None, "fatal": repr(e)[:300]})

    t0 = time.time()
    ths = [threading.Thread(target=worker, args=(t,)) for t in tdirs]
    for th in ths:
        th.start()
    for th in ths:
        th.join()
    wall = time.time() - t0
    stop.set()
    if srv:
        srv.shutdown()
    agg, md = summarize(results, wall, args)
    (out / "results.json").write_text(json.dumps({"aggregate": agg, "tasks": results,
                                                  "dry_run": args.dry_run}, indent=1) + "\n")
    (out / "summary.md").write_text(md)
    print(md)
    return 0 if agg["tasks_ok"] == agg["tasks"] else 1


if __name__ == "__main__":
    sys.exit(main())
