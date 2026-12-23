#!/usr/bin/env python3
"""Vision suite for the model shoot-out.

Sends each image in data/vision_cases.jsonl (14 synthetic images with known answers) plus, if
present, your own images in data/vision_own.jsonl, and checks the answer. Thinking is forced off
for this suite by the settings proxy (Qwen4 needs it off for images).

Own images: put files in data/vision/own/ and add lines like
  {"id": "own-01", "image": "vision/own/rack.jpg", "question": "How many servers are in the rack? Number only.", "answer_any": ["4"]}

  python3 tools/vision_suite.py --url http://localhost:18100/t/vision --model qwen4-35b-a3b \
      --out results/shootout/qwen4-think/vision.json
Stdlib only.
"""
import argparse
import base64
import concurrent.futures as cf
import json
import mimetypes
import pathlib
import re
import time
import urllib.request

DATA = pathlib.Path(__file__).resolve().parent.parent / "data"


def correct(answer, accepted):
    a = (answer or "").strip().lower()
    for e in accepted:
        e = e.lower()
        if re.fullmatch(r"[a-z0-9]{1,4}", e):                       # short tokens: whole-word match
            if re.search(rf"(?<![a-z0-9.]){re.escape(e)}(?![a-z0-9])", a):
                return True
        elif e in a:
            return True
    return False


def ask(url, model, key, case):
    p = DATA / case["image"]
    mime = mimetypes.guess_type(p.name)[0] or "image/png"
    img = f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()
    body = {"model": model, "messages": [{"role": "user", "content": [
        {"type": "image_url", "image_url": {"url": img}}, {"type": "text", "text": case["question"]}]}]}
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.load(r)
    return d["choices"][0]["message"].get("content") or "", time.perf_counter() - t0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://localhost:18100/t/vision")
    ap.add_argument("--model", required=True)
    ap.add_argument("--api-key", default="none")
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--out")
    a = ap.parse_args()
    cases = [json.loads(l) for l in open(DATA / "vision_cases.jsonl") if l.strip()]
    own = DATA / "vision_own.jsonl"
    if own.exists():
        cases += [json.loads(l) for l in open(own) if l.strip()]

    def one(c):
        try:
            ans, dt = ask(a.url, a.model, a.api_key, c)
            return {"id": c["id"], "ok": correct(ans, c["answer_any"]), "answer": ans[:200], "seconds": round(dt, 2)}
        except Exception as e:  # noqa: BLE001
            return {"id": c["id"], "ok": False, "answer": f"error: {str(e)[:150]}", "seconds": 0}

    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        rows = list(ex.map(one, cases))
    ok = sum(r["ok"] for r in rows)
    for r in rows:
        if not r["ok"]:
            print(f"  ✗ {r['id']:7} {r['answer']!r}")
    print(f"vision {ok}/{len(rows)}  acc={ok/len(rows):.2f}")
    if a.out:
        pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        json.dump({"suite": "vision", "model": a.model, "n": len(rows), "correct": ok, "rows": rows},
                  open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
