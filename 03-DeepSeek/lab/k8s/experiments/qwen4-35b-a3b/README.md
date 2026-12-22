# Experiment · Qwen4-35B-A3B alone on the Spark

Serve Qwen4-35B-A3B with every other model parked, measure speed and quality, then compare with Qwen3.6 (`vllm-next`) on the same tests. Source for the flags: the [vLLM recipe](https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B) (read 2026-12-22).

| | Qwen3.6-35B-A3B (`vllm-next`, today) | Qwen4-35B-A3B (this run) |
|---|---|---|
| Weights | NVFP4 (RedHatAI) | FP8, ~39.7 GB |
| Extra | — | 20B N-gram table in host RAM, ~20.5 GB |
| KV cache | default | FP8 (the `qwen4` image needs it on SM121) |
| Context | 65,536 | 131,072 here (native 1,048,576) |
| vLLM util · pod memory | 0.30 · 40 Gi | 0.45 · 78 Gi |
| Image | NGC 26.09 (vLLM 0.29) | `vllm/vllm-openai:qwen4` (vLLM ≥ 0.36) |
| Vision | works | **off for now**: needs an R595+ driver; the Spark has 580.178.04 |

## 1. Check the image runs on ARM64

🟦 **Run**
```bash
# ▶ dgx-spark-1
sudo crictl pull docker.io/vllm/vllm-openai:qwen4
sudo crictl inspecti docker.io/vllm/vllm-openai:qwen4 | jq -r '.info.imageSpec.architecture'
```
🟩 **Expected:** `arm64`. An `amd64`-only image ends in `exec format error`: stop here.

## 2. Park every model

🟦 **Run**
```bash
# ▶ MacBook · 03-DeepSeek/lab
scripts/solo-park.sh park
```
🟩 **Expected:** `vllm parked`, `all models parked`, and a quota table where `requests.memory` **Used** is low enough that Used + 78Gi ≤ 90Gi. Open WebUI stays up, but chat models and RAG answer with errors until step 7.

## 3. Start Qwen4

🟦 **Run**
```bash
# ▶ MacBook · 03-DeepSeek/lab
kubectl --context spark-root apply -k k8s/experiments/qwen4-35b-a3b
kubectl --context spark-root -n llm-serving logs -f deploy/qwen4-35b-a3b    # Ctrl-C when "Application startup complete"
```
🟩 **Expected:** the first start downloads ~40 GB and compiles kernels: 20–60 min. Watch memory on the Spark with `watch -n 5 free -g`: `available` should settle around 30 GB.

## 4. Smoke test, tool call

🟦 **Run**
```bash
# ▶ MacBook
kubectl --context spark-root -n llm-serving port-forward svc/qwen4-35b-a3b 18000:8000 &
curl -s localhost:18000/v1/chat/completions -H 'Content-Type: application/json' -d '{
  "model":"qwen4-35b-a3b","max_tokens":200,"reasoning_effort":"none",
  "messages":[{"role":"user","content":"Weather in Ashburn?"}],
  "tools":[{"type":"function","function":{"name":"get_weather","parameters":{"type":"object","properties":{"city":{"type":"string"}},"required":["city"]}}}]
}' | jq '.choices[0].message.tool_calls'
```
🟩 **Expected:** one `get_weather` call with `{"city": "Ashburn"}`.

## 5. Speed and quality

🟦 **Run**
```bash
# ▶ MacBook · 03-DeepSeek/lab
python3 tools/stream_probe.py --url http://localhost:18000 --model qwen4-35b-a3b
python3 tools/eval_harness.py --url http://localhost:18000 --model qwen4-35b-a3b --suites math json \
  --limit 20 --concurrency 8 --out results/qwen4-35b-a3b.json
```
🟩 **Expected:** `stream_probe` prints time to first token and inter-token latency; `eval_harness` prints accuracy per suite and aggregate tok/s.

## 6. Clean up

```bash
# ▶ MacBook · 03-DeepSeek/lab
kill %1 2>/dev/null                                   # the port-forward
kubectl --context spark-root delete -k k8s/experiments/qwen4-35b-a3b
```

## 7. Resume the lab, then measure Qwen3.6 the same way

```bash
# ▶ MacBook · 03-DeepSeek/lab
scripts/solo-park.sh resume
kubectl --context spark-root -n llm-serving port-forward svc/vllm-next 18001:8000 &
MODEL=$(curl -s localhost:18001/v1/models | jq -r '.data[0].id')
python3 tools/stream_probe.py --url http://localhost:18001 --model "$MODEL"
python3 tools/eval_harness.py --url http://localhost:18001 --model "$MODEL" --suites math json \
  --limit 20 --concurrency 8 --out results/qwen3.6.json
python3 tools/eval_harness.py --report results/qwen4-35b-a3b.json results/qwen3.6.json
```

The last line prints both models side by side. Qwen3.6 runs next to the other models, Qwen4 ran alone: read Qwen4's numbers as its best case.

| Command | What it does |
|---|---|
| `crictl pull` + `inspecti` | checks the image has an ARM64 build before Kubernetes tries it |
| `solo-park.sh park` | parks r1-7b, vllm-next and bge-m3, pauses Argo CD self-heal on `deepseek-20-apps`, prints the quota |
| `apply -k …/qwen4-35b-a3b` | starts the experiment Deployment and Service |
| `port-forward … 18000:8000` | reaches the model directly, without LiteLLM |
| `stream_probe.py` | time to first token, inter-token latency |
| `eval_harness.py` | accuracy on the math and JSON suites + tok/s; `--report` compares runs |
| `solo-park.sh resume` | brings every model back to its earlier replicas, turns self-heal back on |

## If something's off

| Symptom | Cause | Fix |
|---|---|---|
| Pod `Pending`, event `exceeded quota: serving-budget` | the stack uses more than 12 Gi of the quota | lower util to 0.40 and memory to 72Gi in the YAML |
| `OOMKilled` | N-gram table + vLLM exceed 78 Gi | same as above |
| `CrashLoopBackOff`, log mentions `kv_cache_dtype` or `nvfp4` | KV cache type not supported on SM121 by this image | keep `--kv-cache-dtype=fp8`; remove `--attention-config.indexer_kv_dtype` if it is the flag named |
| Startup probe fails after 60 min | first-start compile is slow | `kubectl … logs` shows progress; raise `failureThreshold` |
| `exec format error` | no ARM64 image | wait for an ARM64 `qwen4` tag |
| bge-m3 comes back by itself while parked | Argo CD self-heal on another app | `kubectl -n argocd get applications` and pause the one that owns it |
