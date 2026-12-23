# Experiment · Qwen4-35B-A3B (NVFP4) on the Spark

Serve Qwen4-35B-A3B in NVFP4 in place of the two chat models, measure speed, tools, vision and quality, then measure Qwen3.6 (`vllm-next`) the same way. bge-m3 keeps running, so RAG in Open WebUI still works.

Sources (read 2026-12-22): a production setup on one Spark ([allsmartllm](https://allsmartllm.com/en/engineering/qwen4-35b-a3b-dgx-spark/)), the [vLLM recipe](https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B), the [RadixArk checkpoint](https://huggingface.co/RadixArk/Qwen4-35B-A3B-NVFP4).

| | Qwen3.6-35B-A3B (`vllm-next`, today) | Qwen4-35B-A3B (this run) |
|---|---|---|
| Checkpoint | RedHatAI NVFP4 | RadixArk NVFP4 (~47 GB on disk) |
| In memory | ~40 Gi pod | ~25 GiB weights; n-gram table (~19 GB) read from NVMe |
| KV cache | default | FP8 (NVFP4 KV fails on GB10) |
| Context | 65,536 | 262,144 (native 1,048,576) |
| vLLM util · pod memory | 0.30 · 40 Gi | 0.34 · 46 Gi |
| Image | NGC 26.09 (vLLM 0.29) | `vllm/vllm-openai:qwen4` |
| Speed reported on one Spark (vLLM) | ~120 tok/s single (Dec 3) | 52.7 tok/s single, 213.9 total at 8 |
| Vision | works | to test: images need thinking off; the recipe says the vision encoder needs an R595+ driver (this Spark: 580.178.04) |

## 1. Check the image and disk

🟦 **Run**
```bash
# ▶ dgx-spark-1
sudo crictl pull docker.io/vllm/vllm-openai:qwen4
sudo crictl inspecti docker.io/vllm/vllm-openai:qwen4 | jq -r '.info.imageSpec.architecture'
df -h /var/lib/containerd | tail -1
```
🟩 **Expected:** `arm64`, and at least ~100 GB free (image ~38 GB + weights ~47 GB). An `amd64`-only image ends in `exec format error`: stop here.

## 2. Park the two chat models (bge-m3 stays)

🟦 **Run**
```bash
# ▶ MacBook · 03-DeepSeek/lab
scripts/solo-park.sh park --keep-embeddings
```
🟩 **Expected:** `vllm parked`, `all models parked`, and a quota table where `requests.memory` Used + 46Gi ≤ 90Gi. The `fast`, `smart` and `reasoning-fast` aliases answer with errors until step 8.

Why park both: with vllm-next and r1-7b running, Σutil would be 0.30 + 0.20 + 0.03 + 0.34 = 0.87 (> 0.72) and the quota would pass 90 Gi.

## 3. Start Qwen4

🟦 **Run**
```bash
# ▶ MacBook · 03-DeepSeek/lab
kubectl --context spark-root apply -k k8s/experiments/qwen4-35b-a3b
kubectl --context spark-root -n llm-serving logs -f deploy/qwen4-35b-a3b    # Ctrl-C at "Application startup complete"
```
🟩 **Expected:** the first start downloads ~47 GB and compiles kernels (20–60 min); later starts take ~90 s. On the Spark, `watch -n 5 free -g` should keep `available` above ~40 GB.

## 4. Smoke test and tool call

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
🟩 **Expected:** one `get_weather` call with `{"city": "Ashburn"}`. `reasoning_effort` accepts only `xhigh`, `high`, `low`, `none`; anything else returns HTTP 400.

## 5. Vision test (thinking off)

🟦 **Run**
```bash
# ▶ MacBook
sips -Z 1024 ~/Pictures/<any photo>.jpg --out /tmp/q4.jpg >/dev/null
{ printf 'data:image/jpeg;base64,'; base64 -i /tmp/q4.jpg | tr -d '\n'; } > /tmp/q4.txt
jq -n --rawfile img /tmp/q4.txt '{model:"qwen4-35b-a3b",max_tokens:200,
  chat_template_kwargs:{enable_thinking:false},
  messages:[{role:"user",content:[{type:"image_url",image_url:{url:$img}},{type:"text",text:"Describe this image in two sentences."}]}]}' \
| curl -s localhost:18000/v1/chat/completions -H 'Content-Type: application/json' -d @- | jq -r '.choices[0].message.content // .'
```
🟩 **Expected:** a description of the photo → vision works on driver 580. An error that mentions the vision encoder, CUDA or the driver → vision needs the R595+ driver; Qwen4 is text-only on this Spark for now.

## 6. Speed and quality

🟦 **Run**
```bash
# ▶ MacBook · 03-DeepSeek/lab
python3 tools/stream_probe.py --url http://localhost:18000 --model qwen4-35b-a3b
python3 tools/eval_harness.py --url http://localhost:18000 --model qwen4-35b-a3b --suites math json \
  --limit 20 --concurrency 8 --out results/qwen4-35b-a3b.json
```
🟩 **Expected:** `stream_probe` prints time to first token and inter-token latency (around 50 tok/s single stream); `eval_harness` prints accuracy per suite and aggregate tok/s.

## 7. Clean up

```bash
# ▶ MacBook · 03-DeepSeek/lab
kill %1 2>/dev/null                                   # the port-forward
kubectl --context spark-root delete -k k8s/experiments/qwen4-35b-a3b
```

## 8. Resume the lab, then measure Qwen3.6 the same way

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

The last line prints both models side by side.

| Command | What it does |
|---|---|
| `crictl pull` + `inspecti` | checks the image has an ARM64 build before Kubernetes tries it |
| `solo-park.sh park --keep-embeddings` | parks r1-7b and vllm-next, keeps bge-m3, prints the quota |
| `apply -k …/qwen4-35b-a3b` | starts the experiment Deployment and Service |
| `--engram-config disk_offload` (in the YAML) | reads the n-gram table from local NVMe instead of keeping ~19 GB in memory |
| `port-forward … 18000:8000` | reaches the model directly, without LiteLLM |
| `enable_thinking:false` | required for image input on Qwen4 |
| `stream_probe.py` / `eval_harness.py` | speed (TTFT, inter-token) / accuracy + tok/s; `--report` compares runs |
| `solo-park.sh resume` | brings every model back to its earlier replicas |

## If something's off

| Symptom | Cause | Fix |
|---|---|---|
| Pod `Pending`, `exceeded quota: serving-budget` | something else still holds quota | `scripts/solo-park.sh status`; park bge-m3 too with `solo-park.sh park` |
| `CrashLoopBackOff`, log mentions `nvfp4` KV or QSA kernels | NVFP4 KV cache on GB10 | keep `--kv-cache-dtype=fp8` |
| Log rejects `--engram-config` | image without disk offload | remove the flag and raise memory to 66Gi (table stays in memory, ~+20 GiB) |
| `OOMKilled` | KV cache + graphs exceed 46 Gi | lower `--max-model-len` to 131072 |
| Spark freezes | unified memory full (no OOM kill on GB10) | keep `available` > 10 GB; don't run ComfyUI at the same time |
| Garbled text when sending an image | thinking on with an image | send `chat_template_kwargs: {enable_thinking: false}` |
| `exec format error` | no ARM64 image | wait for an ARM64 `qwen4` tag |
