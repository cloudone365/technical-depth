#!/usr/bin/env python3
"""Concurrency sweep for the model shoot-out: how a model holds up with several users.

At each concurrency level (default 1, 4, 8, 16) it sends 2×level streaming requests (at least 8)
with the same ~300-token prompt and a fixed answer length, and records per request: time to first
token (TTFT), output tokens, and decode speed after the first token. Thinking is forced off for
this suite by the settings proxy, so both models produce the same kind of output.

  python3 tools/load_sweep.py --url http://localhost:18100/t/load --model qwen4-35b-a3b \
      --out results/shootout/qwen4-think/load.json
Stdlib only.
"""
import argparse
import concurrent.futures as cf
import json
import pathlib
import statistics
import time
import urllib.request

PROMPT = ("You are writing the operations runbook for a single-node Kubernetes lab on an NVIDIA DGX Spark "
          "(GB10, 128 GB unified memory) that serves several language models with vLLM behind LiteLLM, "
          "with Open WebUI for chat, Qdrant for retrieval and an embeddings model. GPU memory is shared "
          "between CPU and GPU, there is no swap, and a ResourceQuota caps the serving namespace at 90 GiB "
          "and six GPU time-slices. Models are parked (scaled to zero) to make room for experiments, and "
          "an image generator sometimes runs on the host outside Kubernetes. Write the section titled "
          "'Daily health check': the checks to run each morning, in order, what normal output looks like, "
          "and what to do when a check fails. Use short numbered steps. ") * 2


def pct(v, p):
    v = sorted(v)
    return v[min(len(v) - 1, int(round(p / 100 * (len(v) - 1))))] if v else None


def one(url, model, key, max_tokens, think=None):
    body = {"model": model, "stream": True, "max_tokens": max_tokens, "ignore_eos": True,
            "stream_options": {"include_usage": True}, "messages": [{"role": "user", "content": PROMPT}]}
    if think is not None:   # straight to vLLM: thinking on would stream only reasoning, so TTFT/tok/s per user read empty
        body["chat_template_kwargs"] = {"enable_thinking": think}
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    t0 = time.perf_counter()
    first = None
    toks = 0
    with urllib.request.urlopen(req, timeout=1800) as r:
        for line in r:
            if not line.startswith(b"data:") or b"[DONE]" in line:
                continue
            d = json.loads(line[5:])
            if d.get("usage"):
                toks = d["usage"].get("completion_tokens", toks)
            for ch in d.get("choices", []):
                dl = ch.get("delta", {})
                if (dl.get("content") or dl.get("reasoning") or dl.get("reasoning_content")) and first is None:   # vLLM >= 0.11 streams thinking as "reasoning"
                    first = time.perf_counter()
    end = time.perf_counter()
    ttft = (first or end) - t0
    return {"ttft": ttft, "tokens": toks, "seconds": end - t0,
            "decode_tps": toks / (end - first) if first and end > first else 0}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://localhost:18100/t/load")
    ap.add_argument("--model", required=True)
    ap.add_argument("--api-key", default="none")
    ap.add_argument("--levels", type=int, nargs="+", default=[1, 4, 8, 16])
    ap.add_argument("--max-tokens", type=int, default=256)
    ap.add_argument("--out")
    ap.add_argument("--no-think", action="store_true",
                    help="send enable_thinking=false (use when --url is vLLM itself, not the settings proxy)")
    a = ap.parse_args()
    think = False if a.no_think else None
    one(a.url, a.model, a.api_key, 16, think)                       # warm-up (prefix cache, graphs)
    out = []
    print(f"{'users':>5} {'reqs':>5} {'TTFT p50':>9} {'TTFT p95':>9} {'tok/s/user':>11} {'total tok/s':>12}")
    for c in a.levels:
        n = max(8, 2 * c)
        t0 = time.perf_counter()
        with cf.ThreadPoolExecutor(c) as ex:
            rows = list(ex.map(lambda _: one(a.url, a.model, a.api_key, a.max_tokens, think), range(n)))
        wall = time.perf_counter() - t0
        tt = [r["ttft"] for r in rows]
        lvl = {"users": c, "requests": n, "ttft_p50": pct(tt, 50), "ttft_p95": pct(tt, 95),
               "decode_tps_p50": statistics.median(r["decode_tps"] for r in rows),
               "total_tps": sum(r["tokens"] for r in rows) / wall, "wall_s": wall}
        out.append(lvl)
        print(f"{c:5d} {n:5d} {lvl['ttft_p50']:8.2f}s {lvl['ttft_p95']:8.2f}s {lvl['decode_tps_p50']:11.1f} {lvl['total_tps']:12.1f}")
    if a.out:
        pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        json.dump({"suite": "load", "model": a.model, "max_tokens": a.max_tokens, "levels": out}, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
