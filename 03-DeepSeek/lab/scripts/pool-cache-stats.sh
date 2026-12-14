#!/usr/bin/env bash
# Chapter 21 · per-replica counters from each qwen-pool pod's vLLM /metrics:
# requests finished, prefix-cache queries and hits (in tokens), and the hit rate.
# Run before and after a benchmark; the difference is what that run did.
#   scripts/pool-cache-stats.sh            (context spark-root, namespace llm-serving)
set -euo pipefail
CTX=${CTX:-spark-root}
NS=${NS:-llm-serving}
APP=${APP:-qwen-pool}

printf '%-34s %10s %14s %14s %8s\n' pod requests prefix_queries prefix_hits hit_rate
for pod in $(kubectl --context "$CTX" -n "$NS" get pods -l app="$APP" -o jsonpath='{.items[*].metadata.name}'); do
  kubectl --context "$CTX" -n "$NS" exec "$pod" -c vllm -- python3 -c '
import re, urllib.request
m = urllib.request.urlopen("http://127.0.0.1:8000/metrics", timeout=5).read().decode()
def total(name):
    return sum(float(l.rsplit(" ", 1)[1]) for l in m.splitlines()
               if re.match(name + r"(\{|\s)", l))
req = total("vllm:request_success_total")
q   = total("vllm:prefix_cache_queries_total")
h   = total("vllm:prefix_cache_hits_total")
rate = f"{h / q:.0%}" if q else "n/a"
print(f"{int(req):>10} {int(q):>14} {int(h):>14} {rate:>8}")
' | sed "s/^/$(printf '%-34s ' "$pod")/"
done
