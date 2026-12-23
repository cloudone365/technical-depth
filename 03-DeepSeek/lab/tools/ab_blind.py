#!/usr/bin/env python3
"""Blind A/B test on your own prompts (model shoot-out).

1. collect  — run every prompt in data/ab_prompts.jsonl against ONE model (only one fits at a time):
     python3 tools/ab_blind.py collect --url http://localhost:18100/t/ab --model qwen4-35b-a3b \
         --label qwen4-think --out results/shootout/ab/qwen4-think.jsonl
2. sheet    — pair two collections, shuffle which answer is "1" and "2" per prompt, hide the names:
     python3 tools/ab_blind.py sheet results/shootout/ab/qwen4-think.jsonl results/shootout/ab/qwen3.6-think.jsonl
   writes results/shootout/ab/sheet.md (read this), scores.csv (fill this) and key.json (don't open it).
3. Score: in scores.csv put 1, 2 or tie in the `better` column for every prompt (notes optional).
4. reveal   — un-blind and count wins, with a sign test:
     python3 tools/ab_blind.py reveal
Only the final answers are shown (no reasoning), so length of thinking can't give a model away.
Stdlib only.
"""
import argparse
import concurrent.futures as cf
import csv
import json
import math
import pathlib
import random
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "ab_prompts.jsonl"
OUTDIR = ROOT / "results" / "shootout" / "ab"


def collect(a):
    prompts = [json.loads(l) for l in open(a.prompts) if l.strip()]

    def one(p):
        body = {"model": a.model, "messages": [{"role": "user", "content": p["prompt"]}]}
        req = urllib.request.Request(a.url.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {a.api_key}"})
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=3600) as r:
                d = json.load(r)
            ans = d["choices"][0]["message"].get("content") or ""
            u = d.get("usage", {})
        except Exception as e:  # noqa: BLE001
            ans, u = f"[error: {str(e)[:200]}]", {}
        return {"id": p["id"], "label": a.label, "answer": ans.strip(), "seconds": round(time.perf_counter() - t0, 1),
                "completion_tokens": u.get("completion_tokens", 0)}

    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        rows = list(ex.map(one, prompts))
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"collected {len(rows)} answers from {a.label} -> {out}")


def sheet(a):
    prompts = {p["id"]: p for p in (json.loads(l) for l in open(a.prompts) if l.strip())}
    A = {r["id"]: r for r in (json.loads(l) for l in open(a.files[0]))}
    B = {r["id"]: r for r in (json.loads(l) for l in open(a.files[1]))}
    ids = [i for i in prompts if i in A and i in B]
    rng = random.SystemRandom()
    key, md = {}, ["# Blind A/B sheet", "",
                   "For each prompt, decide which answer is better for YOUR use (correct, useful, clear). "
                   "Write 1, 2 or tie in the `better` column of scores.csv. Don't open key.json until you're done.", ""]
    for i in ids:
        pair = [A[i], B[i]]
        rng.shuffle(pair)
        key[i] = {"1": pair[0]["label"], "2": pair[1]["label"]}
        md += [f"---", f"## {i} · {prompts[i].get('topic', '')}", "", f"**Prompt:** {prompts[i]['prompt']}", "",
               "### Answer 1", "", pair[0]["answer"], "", "### Answer 2", "", pair[1]["answer"], ""]
    d = pathlib.Path(a.dir)
    d.mkdir(parents=True, exist_ok=True)
    (d / "sheet.md").write_text("\n".join(md))
    json.dump(key, open(d / "key.json", "w"), indent=1)
    with open(d / "scores.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "topic", "better", "notes"])
        for i in ids:
            w.writerow([i, prompts[i].get("topic", ""), "", ""])
    print(f"wrote {d/'sheet.md'} ({len(ids)} prompts), {d/'scores.csv'} to fill, {d/'key.json'} (keep closed)")


def sign_test(w, l):
    n = w + l
    if n == 0:
        return 1.0
    k = min(w, l)
    p = sum(math.comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def reveal(a):
    d = pathlib.Path(a.dir)
    key = json.load(open(d / "key.json"))
    wins, ties, blank = {}, 0, 0
    labels = sorted({v for k in key.values() for v in k.values()})
    for lb in labels:
        wins[lb] = 0
    rows = list(csv.DictReader(open(d / "scores.csv")))
    for r in rows:
        b = (r["better"] or "").strip().lower()
        if b in ("1", "2"):
            wins[key[r["id"]][b]] += 1
        elif b == "tie":
            ties += 1
        else:
            blank += 1
    print(f"{len(rows)} prompts: " + ", ".join(f"{lb} {wins[lb]} wins" for lb in labels) + f", {ties} ties, {blank} unscored")
    if len(labels) == 2:
        p = sign_test(wins[labels[0]], wins[labels[1]])
        print(f"sign test (ties dropped): p = {p:.3f} -> " + ("a real difference (p < 0.05)" if p < 0.05 else
              "not enough evidence of a difference"))
    json.dump({"suite": "ab", "wins": wins, "ties": ties, "unscored": blank,
               "p_value": sign_test(*[wins[x] for x in labels]) if len(labels) == 2 else None},
              open(d / "ab_result.json", "w"), indent=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--url", default="http://localhost:18100/t/ab")
    c.add_argument("--model", required=True)
    c.add_argument("--label", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--prompts", default=str(DATA))
    c.add_argument("--api-key", default="none")
    c.add_argument("--concurrency", type=int, default=4)
    s = sub.add_parser("sheet")
    s.add_argument("files", nargs=2)
    s.add_argument("--prompts", default=str(DATA))
    s.add_argument("--dir", default=str(OUTDIR))
    r = sub.add_parser("reveal")
    r.add_argument("--dir", default=str(OUTDIR))
    a = ap.parse_args()
    {"collect": collect, "sheet": sheet, "reveal": reveal}[a.cmd](a)


if __name__ == "__main__":
    main()
