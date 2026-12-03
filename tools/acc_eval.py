#!/usr/bin/env python3
"""GSM8K + MMLU accuracy (method of qwen38-flashnext acc-kv.py, thinking ON).

Fixed subset: GSM8K first N test items, MMLU stratified over subjects with
seed 20261118. Greedy, chat template applied by the server, per-item jsonl.
"""
import csv, json, random, re, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

DATA = "/srv/llm-cache/speedy/eval-data"
SEED = 20261118


def chat(url, model, prompt, max_tokens):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.0, "max_tokens": max_tokens,
            "chat_template_kwargs": {"enable_thinking": True}}
    req = urllib.request.Request(url + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=3600) as r:
        m = json.loads(r.read())["choices"][0]["message"]
    c = m.get("content") or ""
    return c.rsplit("</think>", 1)[-1] if "</think>" in c else c


def num(s):
    s = s.replace(",", "").replace("$", "")
    m = re.findall(r"Answer:\s*(-?\d+(?:\.\d+)?)", s) or re.findall(r"-?\d+(?:\.\d+)?", s)
    return float(m[-1]) if m else None


def items(gn, mn):
    g = [json.loads(l) for l in open(f"{DATA}/gsm8k-test.jsonl")][:gn]
    for i, x in enumerate(g):
        yield ("gsm8k", i, "Solve the problem step by step. End with a line 'Answer: <number>'.\n\n"
               + x["question"], 8192, float(x["answer"].split("####")[-1].replace(",", "")))
    by = {}
    for r in csv.DictReader(open(f"{DATA}/mmlu.csv", newline="")):
        by.setdefault(r["Subject"], []).append(r)
    rnd, pick = random.Random(SEED), []
    while len(pick) < mn:
        for s in sorted(by):
            if by[s] and len(pick) < mn:
                pick.append(by[s].pop(rnd.randrange(len(by[s]))))
    for i, r in enumerate(pick):
        q = (f"{r['Question']}\n\nA) {r['A']}\nB) {r['B']}\nC) {r['C']}\nD) {r['D']}\n\n"
             "Answer with the letter only.")
        yield ("mmlu", i, q, 8192, r["Answer"].strip())


def main(url, model, out_jsonl, out_json, gn, mn, conc):
    def one(it):
        task, i, q, mt, gold = it
        try:
            a = chat(url, model, q, mt)
        except Exception as e:
            return {"task": task, "id": i, "ok": False, "pred": None, "gold": gold, "error": str(e)[:200]}
        if task == "gsm8k":
            p = num(a); ok = p is not None and abs(p - gold) < 1e-6
        else:
            m = re.findall(r"\b([ABCD])\b", a.strip().upper()); p = m[-1] if m else None; ok = p == gold
        return {"task": task, "id": i, "ok": bool(ok), "pred": p, "gold": gold}

    res = list(ThreadPoolExecutor(conc).map(one, list(items(gn, mn))))
    with open(out_jsonl, "w") as f:
        for r in res:
            f.write(json.dumps(r) + "\n")
    summ = {}
    for t in ("gsm8k", "mmlu"):
        rs = [r for r in res if r["task"] == t]
        k = sum(r["ok"] for r in rs)
        summ[t] = {"correct": k, "n": len(rs), "acc_pct": round(100 * k / max(len(rs), 1), 2),
                   "errors": sum("error" in r for r in rs)}
        print(f"{t}: {k}/{len(rs)}")
    json.dump(summ, open(out_json + ".scores", "w"))


if __name__ == "__main__":
    u, m, oj, os_, g, mm, c = sys.argv[1:8]
    main(u, m, oj, os_, int(g), int(mm), int(c))
