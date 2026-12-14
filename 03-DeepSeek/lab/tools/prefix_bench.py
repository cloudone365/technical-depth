#!/usr/bin/env python3
"""Prefix-cache benchmark: does the router send a user back to the replica that holds their context?

Chapter 21. Simulates U "users", each with a long, unique context (a document, a chat
history, an agent's system prompt) that every one of their requests repeats as a prefix,
followed by a short new question. Requests go out in R rounds (each round asks every user
once, in a shuffled order) with C requests in flight. For each request it streams the
answer and records the time to first token (TTFT): a cache hit skips most of the prefill,
so TTFT is the visible effect of good routing.

Round 1 is cold everywhere (no replica has seen the user), so it is reported separately;
rounds 2+ show what routing did. Standard library only.

  python3 tools/prefix_bench.py --url http://rr.lab.local   --model qwen-pool --users 64 --rounds 4
  python3 tools/prefix_bench.py --url http://pool.lab.local --model qwen-pool --users 64 --rounds 4
"""
from __future__ import annotations

import argparse
import os
import http.client
import json
import random
import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

WORDS = ("river mountain ledger copper signal harbor lantern orbit meadow canyon pilot "
         "garden vector quartz timber falcon prism summit beacon velvet anchor ember "
         "cobalt willow fabric engine crystal marble saddle thunder compass harvest "
         "violet granite ribbon tunnel sparrow glacier lumber needle oyster pepper").split()


def context_for(user: int, words: int, seed: int) -> str:
    rnd = random.Random(f"{seed}-{user}")
    body = " ".join(rnd.choice(WORDS) for _ in range(words))
    return f"You are assistant #{user} for run {seed}. Reference notes for this user follow.\n{body}"


def one_request(url: str, model: str, system: str, question: str, max_tokens: int,
                timeout: float) -> tuple[float, float, int, int]:
    """Returns (ttft_s, total_s, completion_chars, prompt_tokens). Raises on HTTP errors."""
    u = urlparse(url)
    conn_cls = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
    conn = conn_cls(u.hostname, u.port or (443 if u.scheme == "https" else 80), timeout=timeout)
    body = json.dumps({
        "model": model, "stream": True, "max_tokens": max_tokens, "temperature": 0,
        "stream_options": {"include_usage": True},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": question}],
    })
    t0 = time.perf_counter()
    conn.request("POST", (u.path.rstrip("/") or "") + "/v1/chat/completions", body,
                 {"Content-Type": "application/json", "Accept": "text/event-stream"})
    resp = conn.getresponse()
    if resp.status != 200:
        raise RuntimeError(f"HTTP {resp.status}: {resp.read(300).decode(errors='replace')}")
    ttft, chars, prompt_tokens = None, 0, 0
    for raw in resp:
        line = raw.decode(errors="replace").strip()
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        try:
            chunk = json.loads(data)
        except ValueError:
            continue
        if chunk.get("usage"):
            prompt_tokens = chunk["usage"].get("prompt_tokens", 0) or prompt_tokens
        if not chunk.get("choices"):
            continue
        delta = chunk["choices"][0].get("delta", {})
        piece = delta.get("content") or delta.get("reasoning") or delta.get("reasoning_content") or ""
        if piece and ttft is None:
            ttft = time.perf_counter() - t0
        chars += len(piece)
    total = time.perf_counter() - t0
    conn.close()
    return (ttft if ttft is not None else total), total, chars, prompt_tokens


def pct(values: list[float], p: float) -> float:
    if not values:
        return float("nan")
    v = sorted(values)
    k = max(0, min(len(v) - 1, round(p / 100 * (len(v) - 1))))
    return v[k]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--url", required=True, help="base URL, e.g. http://pool.lab.local")
    ap.add_argument("--model", default="qwen-pool")
    ap.add_argument("--users", type=int, default=64)
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--context-words", type=int, default=2500,
                    help="words of unique context per user (~1.2-1.5 tokens per word)")
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--max-tokens", type=int, default=32)
    ap.add_argument("--seed", type=int, default=None,
                    help="change it between runs so no replica starts warm (default: time)")
    ap.add_argument("--timeout", type=float, default=300)
    ap.add_argument("--out", help="write all measurements as JSON")
    a = ap.parse_args()
    seed = a.seed if a.seed is not None else int(time.time())

    contexts = {u: context_for(u, a.context_words, seed) for u in range(a.users)}
    plan = []
    for r in range(1, a.rounds + 1):
        order = list(range(a.users))
        random.Random(f"{seed}-round-{r}").shuffle(order)
        plan += [(r, u) for u in order]

    results, errors, lock = [], [], threading.Lock()
    done = [0]

    def run(item):
        r, u = item
        q = f"Round {r}: in one short sentence, what is the third word of the notes?"
        try:
            ttft, total, chars, ptok = one_request(a.url, a.model, contexts[u], q, a.max_tokens, a.timeout)
            rec = {"round": r, "user": u, "ttft": ttft, "total": total, "chars": chars, "prompt_tokens": ptok}
            with lock:
                results.append(rec)
        except Exception as e:                      # noqa: BLE001 - report and carry on
            with lock:
                errors.append(f"round {r} user {u}: {e}")
        with lock:
            done[0] += 1
            if done[0] % max(1, len(plan) // 10) == 0:
                print(f"  {done[0]}/{len(plan)} requests", file=sys.stderr)

    print(f"{a.url} · model {a.model} · {a.users} users x {a.rounds} rounds · "
          f"~{a.context_words} words of context each · concurrency {a.concurrency} · seed {seed}")
    t0 = time.perf_counter()
    # Rounds run one after another, so "round 2" really is a user's second visit.
    with ThreadPoolExecutor(max_workers=a.concurrency) as pool:
        for r in range(1, a.rounds + 1):
            list(pool.map(run, [p for p in plan if p[0] == r]))
    wall = time.perf_counter() - t0

    cold = [x["ttft"] for x in results if x["round"] == 1]
    warm = [x["ttft"] for x in results if x["round"] > 1]
    print(f"\n{'':10}{'requests':>9}{'TTFT p50':>10}{'TTFT p90':>10}{'mean':>8}")
    for name, vals in (("round 1", cold), ("rounds 2+", warm)):
        mean = statistics.fmean(vals) if vals else float("nan")
        print(f"{name:10}{len(vals):>9}{pct(vals, 50):>9.3f}s{pct(vals, 90):>9.3f}s{mean:>7.3f}s")
    ptoks = [x["prompt_tokens"] for x in results if x["prompt_tokens"]]
    if ptoks:
        print(f"\nprompt ~{statistics.fmean(ptoks):,.0f} tokens per request · "
              f"{a.users} users x that = ~{a.users * statistics.fmean(ptoks):,.0f} distinct context tokens")
    print(f"wall time {wall:.1f} s · {len(results)} ok · {len(errors)} errors")
    for e in errors[:5]:
        print("  error:", e)
    if a.out:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        with open(a.out, "w") as f:
            json.dump({"url": a.url, "model": a.model, "seed": seed, "users": a.users,
                       "rounds": a.rounds, "context_words": a.context_words,
                       "concurrency": a.concurrency, "wall_s": wall, "results": results,
                       "errors": errors}, f, indent=1)
        print(f"saved {a.out}")
    return 1 if errors and not results else 0


if __name__ == "__main__":
    sys.exit(main())
