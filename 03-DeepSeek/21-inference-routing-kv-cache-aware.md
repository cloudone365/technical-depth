# Chapter 21 · Inference Routing: Send Each Request to the Replica That Already Knows It

> **03-DeepSeek · Part VIII — Going faster · Chapter 21 of 21** · ← [Chapter 20 · The fast lane](20-fast-lane-more-tokens-per-second.md) · [All chapters](00-deepseek-step-by-step-guide.md)

| | |
|---|---|
| **You will build** | Two identical vLLM replicas of a small model behind two front doors: `rr.lab.local`, a plain Kubernetes Service that spreads requests blindly (the baseline), and `pool.lab.local`, the **llm-d router**: an Endpoint Picker (EPP) that scores every replica for each request (prefix-cache hit, queue, KV-cache use) and an Envoy proxy that forwards to the winner. A benchmark with many users, each repeating a long private context, shows what the router buys: fewer prefills, lower time to first token (TTFT), higher prefix-cache hit rate |
| **Hardware** | dgx-spark-1 |
| **Time** | 2–3 h (most of it the first model download and the two benchmark runs) |
| **Risk** | Low. New objects only, all labelled `chapter: "21"`; `reasoning-fast` (the r1-7b `vllm`) is parked for the duration and resumed at the end. `fast` / `smart` stay up |
| **Clusters** | `spark-root`, namespace `llm-serving` |
| **Lab files** | [`k8s/routing/qwen-pool.yaml`](lab/k8s/routing/qwen-pool.yaml) (pool, baseline Service, `rr.lab.local`), [`k8s/routing/router-values.yaml`](lab/k8s/routing/router-values.yaml), [`k8s/routing/router-route.yaml`](lab/k8s/routing/router-route.yaml) (`pool.lab.local`), [`tools/prefix_bench.py`](lab/tools/prefix_bench.py), [`scripts/pool-cache-stats.sh`](lab/scripts/pool-cache-stats.sh), [`versions.env`](lab/versions.env) (`LLMD_ROUTER_*`) |

Prerequisites: [Chapter 20](20-fast-lane-more-tokens-per-second.md) (the 26.09 vLLM image is on the node, `VLLM_CACHE_ROOT` pattern), [Chapter 07 §5](07-alternative-engines-sglang-llamacpp-trtllm.md) (parking `vllm`; here as `scripts/vllm-park.sh`), [Chapter 12](12-open-webui-and-litellm-gateway.md) (Traefik's `lab-gateway`, `/etc/hosts` entries for `*.lab.local`). Helm on the MacBook (`brew install helm`).

---

## 1. Why this matters

Every request to an LLM starts with **prefill**: the model reads the whole prompt and writes a key and a value per token into its KV cache. For a chat with a long history, a RAG answer over a document or an agent with a 10K-token system prompt, prefill is most of the wait before the first token. vLLM keeps finished KV blocks and reuses them when a new prompt starts with the same tokens (**automatic prefix caching**), so a returning user can skip most of the prefill.

That only works if the request lands on **the replica that holds the cache**. A Kubernetes Service has no idea what is in each pod's memory: with two replicas, a user's second request has a 50 % chance of landing on the cold one, which then computes the same prefix again and stores a second copy, evicting something else. With N replicas, it gets worse. This is the core of what inference platforms (llm-d, NVIDIA Dynamo, GKE Inference Gateway, Red Hat AI) sell as "KV-cache-aware routing", and it is the skill job posts now name as *KV caching, prefill/decode disaggregation, inference gateways*.

| | Round-robin Service (`rr.lab.local`) | llm-d router (`pool.lab.local`) |
|---|---|---|
| What picks the replica | Cilium, per connection, blind | the EPP, per request, from each replica's state |
| A user's second request | either replica; on the cold one, full prefill again | the replica that served the first (prefix-cache scorer), unless it is overloaded (queue scorer) |
| KV cache across the pool | every replica caches every user → duplicates, evictions | each replica holds its users → the pool caches about twice as much |
| Expected effect | baseline | higher prefix-cache hit rate, lower TTFT from round 2 on |

**One user, three visits.** User A sends the same 3,300-token document three times, each time with a new question at the end:

```mermaid
sequenceDiagram
  participant A as User A
  participant RR as Service qwen-rr (blind)
  participant P1 as Replica 1
  participant P2 as Replica 2
  Note over A,P2: Round-robin
  A->>RR: visit 1 (document + question 1)
  RR->>P1: forwarded
  Note over P1: cold - prefill all 3,300 tokens, keep them in KV cache
  A->>RR: visit 2 (same document + question 2)
  RR->>P2: forwarded
  Note over P2: cold - prefill all 3,300 tokens AGAIN, second copy of A in the pool
  A->>RR: visit 3
  RR->>P1: forwarded
  Note over P1: if A was evicted meanwhile, prefill again
```

```mermaid
sequenceDiagram
  participant A as User A
  participant R as llm-d router
  participant P1 as Replica 1
  participant P2 as Replica 2
  Note over A,P2: Cache-aware routing
  A->>R: visit 1
  R->>P1: no one has A yet, pick the least busy
  Note over P1: prefill 3,300 tokens, keep them
  A->>R: visit 2
  R->>P1: P1 already holds A's prefix
  Note over P1: reuse 3,300 cached tokens, prefill only the new question
  A->>R: visit 3
  R->>P1: same again
  Note over P2: P2's cache stays free for other users
```

The experiment is built to make the difference visible: the KV cache of each replica is kept small on purpose (§3), and the benchmark sends more distinct long contexts than one replica can hold, but fewer than two can.

## 2. Architecture — HLD

![Chapter 21 architecture: Traefik, round-robin Service and llm-d router in front of two vLLM replicas](images/ch21-architecture.jpg)

```mermaid
flowchart LR
  M["MacBook<br/>tools/prefix_bench.py"] --> T["Traefik · lab-gateway<br/>192.168.0.115"]
  T -->|"rr.lab.local<br/>HTTPRoute qwen-rr"| S["Service qwen-rr<br/>(Cilium: blind spread)"]
  T -->|"pool.lab.local<br/>HTTPRoute qwen-router"| R["llm-d router pod<br/>Envoy + Endpoint Picker"]
  S --> P1["qwen-pool replica 1<br/>vLLM 0.29 · Qwen2.5-1.5B<br/>util 0.07 · KV ~110K tokens"]
  S --> P2["qwen-pool replica 2<br/>same"]
  R -->|"best score"| P1
  R -->|"best score"| P2
  R -.->|"/metrics: queue, KV use"| P1
  R -.-> P2
  classDef gpu fill:#e8f5d0,stroke:#76b900,stroke-width:2px,color:#000
  classDef k8s fill:#dbe9ff,stroke:#1f6feb,stroke-width:2px,color:#000
  classDef ext fill:#f6f8fa,stroke:#57606a,color:#000
  class P1,P2 gpu
  class T,S,R k8s
  class M ext
```

Both doors lead to **the same two pods**, so the only variable is the routing decision. The router pod runs two containers: **Envoy** receives the request and asks the **EPP** (over Envoy's external-processing gRPC) which pod should serve it; the EPP answers from its scorers and keeps a running picture of every pod from their `/metrics` and from the prefixes it has already routed. Each benchmark run uses a fresh seed, so no run starts with warm caches from the previous one.

**One request through the router, step by step.** Envoy never decides anything itself; it holds the request while the EPP looks at the prompt and the pods, then forwards it where the EPP says:

```mermaid
sequenceDiagram
  participant C as prefix_bench.py
  participant T as Traefik
  participant E as Envoy (router pod)
  participant X as EPP (router pod)
  participant P as chosen vLLM replica
  loop every few seconds
    X->>P: GET /metrics (queue length, KV use)
  end
  C->>T: POST /v1/chat/completions (Host pool.lab.local)
  T->>E: HTTPRoute qwen-router
  E->>X: ext_proc - here are the headers and body
  Note over X: hash the prompt in blocks, score each pod, pick the best
  X->>E: send it to 10.42.x.y:8000
  E->>P: forward the request
  P-->>E: streamed tokens
  E-->>T: stream
  T-->>C: stream (first token = TTFT)
  Note over X: remembers this prompt's blocks now live on P
```

If the EPP is down, `failOpen: true` lets Envoy forward anyway (blind), so the door keeps working without the smart part.


### The cluster before and during the lab

**Before** — `llm-serving` as it runs every day:

```mermaid
flowchart TB
  T["Traefik · lab-gateway (namespace ingress)<br/>api.lab.local · webui.lab.local · 192.168.0.115"]
  subgraph NS1["Namespace llm-serving"]
    direction TB
    W["open-webui<br/>chat site"] --> L["litellm<br/>gateway, aliases"]
    L --> VN["vllm-next<br/>fast / smart"]
    L --> V["vllm<br/>reasoning-fast"]
    L --> B["bge-m3<br/>embeddings"]
  end
  T --> W
  T --> L
  classDef gpu fill:#e8f5d0,stroke:#76b900,stroke-width:2px,color:#000
  classDef k8s fill:#dbe9ff,stroke:#1f6feb,stroke-width:2px,color:#000
  classDef ext fill:#f6f8fa,stroke:#57606a,color:#000
  classDef new fill:#fae3d9,stroke:#d85a30,stroke-width:2px,color:#000
  classDef off fill:#ffffff,stroke:#8c959f,stroke-dasharray:5 4,color:#57606a
  class T ext
  class W,L k8s
  class VN,V,B gpu
```

**During steps B–E** — new objects in orange, `vllm` parked; everything else unchanged:

```mermaid
flowchart TB
  T["Traefik · lab-gateway (namespace ingress)<br/>api · webui · rr · pool .lab.local"]
  subgraph NS2["Namespace llm-serving"]
    direction TB
    W["open-webui<br/>chat site"] --> L["litellm<br/>gateway"]
    L --> VN["vllm-next<br/>fast / smart"]
    L --> B["bge-m3<br/>embeddings"]
    V["vllm (r1-7b) parked<br/>0 replicas, frees 28 Gi"]
    RR["Service qwen-rr<br/>blind spread"]
    R["router pod<br/>Envoy + EPP"]
    subgraph IP["InferencePool · app=qwen-pool"]
      P1["qwen-pool 1<br/>Qwen2.5-1.5B"]
      P2["qwen-pool 2<br/>Qwen2.5-1.5B"]
    end
    RR -.-> P1
    RR -.-> P2
    R ==> P1
    R ==> P2
  end
  T --> W
  T --> L
  T -->|"rr.lab.local"| RR
  T -->|"pool.lab.local"| R
  classDef gpu fill:#e8f5d0,stroke:#76b900,stroke-width:2px,color:#000
  classDef k8s fill:#dbe9ff,stroke:#1f6feb,stroke-width:2px,color:#000
  classDef ext fill:#f6f8fa,stroke:#57606a,color:#000
  classDef new fill:#fae3d9,stroke:#d85a30,stroke-width:2px,color:#000
  classDef off fill:#ffffff,stroke:#8c959f,stroke-dasharray:5 4,color:#57606a
  class T ext
  class W,L k8s
  class VN,B gpu
  class RR,R,P1,P2 new
  class V off
```

Both new doors lead to the same two replicas: dotted arrows are the Service's blind spread, thick arrows the EPP's choices. `fast` / `smart` keep working through LiteLLM the whole time, and step F returns the namespace to the first picture.

## 3. LLD · the numbers

| Item | Value | Why |
|---|---|---|
| Model | `Qwen/Qwen2.5-1.5B-Instruct`, BF16, served as `qwen-pool` | small enough for two replicas next to `vllm-next`; ~3 GB download |
| Engine | `nvcr.io/nvidia/vllm:26.09-py3` (vLLM 0.29) | already on the node (Chapter 20); prefix caching on by default in vLLM V1 |
| Replicas | 2, each 1 CPU · 10 Gi (request = limit) · 1 slice | the smallest pool where routing matters |
| `--gpu-memory-utilization` | 0.07 each (~8.5 GiB) | Σ util with `vllm-next` 0.30 + bge-m3 0.03 + 2 × 0.07 = **0.47** ≤ 0.72 |
| KV per token | 2 × 28 layers × 2 KV heads × 128 dims × 2 bytes = **28,672 B** | Qwen2.5-1.5B is GQA with only 2 KV heads |
| KV cache per replica | ~3 GiB ≈ **110K tokens** (read the real number in step B) | deliberately small, so placement decides hit or miss |
| Benchmark context | `--context-words 2500` ≈ 3–4K tokens per user (the tool prints the real figure) | a long document or chat history |
| Users | ≈ **1.5 × KV tokens per replica ÷ prompt tokens** (≈ 45–55) | too many for one replica's cache, few enough for two |
| Rounds | 4: round 1 cold everywhere, rounds 2–4 show the routing | |
| Concurrency | 8 requests in flight | enough to give the queue scorer something to see |
| Quota during the lab | `vllm` (r1-7b, 28 Gi) parked; ≈ 50 + 20 (pool) + 2.5 (router) ≈ **73 of 90 Gi**, 4 of 6 slices | fits without touching `fast` / `smart` |

**Why 50 users breaks round-robin but not the router.** The numbers below use N = 110K tokens per replica and 3,300 tokens per user:

```mermaid
flowchart LR
  W["50 users x 3,300 tokens<br/>= 165K tokens of context"] --> RRq{"Round-robin"}
  W --> RTq{"Router"}
  RRq --> RRa["every user ends up on both replicas<br/>needs 2 x 165K = 330K"]
  RRa --> RRb["each replica holds only 110K<br/>constant evictions, repeated prefill"]
  RTq --> RTa["each user lives on one replica<br/>about 25 users = 82K per replica"]
  RTa --> RTb["fits in 110K<br/>rounds 2-4 reuse the cache"]
  classDef gpu fill:#e8f5d0,stroke:#76b900,stroke-width:2px,color:#000
  classDef k8s fill:#dbe9ff,stroke:#1f6feb,stroke-width:2px,color:#000
  classDef ext fill:#f6f8fa,stroke:#57606a,color:#000
  classDef bad fill:#ffe5e5,stroke:#cf222e,color:#000
  class RRb bad
  class RTb gpu
  class W ext
  class RRq,RTq k8s
```

**How the EPP decides.** For each request it runs a scheduling profile: *filters* drop pods that can't take it, *scorers* give every remaining pod a number, a *picker* takes the highest weighted sum. The three scorers that matter here:

| Scorer | Looks at | Pushes requests toward |
|---|---|---|
| prefix-cache | which pod already received the longest matching prefix of this prompt (the EPP tracks prompt blocks it has routed) | the pod with the warm cache |
| queue | `vllm:num_requests_waiting` from each pod | the pod with the shortest queue |
| KV-cache utilization | how full each pod's KV cache is | the emptier pod |

Prefix affinity alone would pile every request of a popular prefix onto one pod; the queue and KV scorers stop that. The weights are the chart's defaults; step A prints them. "Precise" prefix routing, which reads vLLM's KV events to know exactly what each pod still holds after evictions, is the next step up (§8).

```mermaid
flowchart LR
  Q["request<br/>user A, round 3"] --> F["filters<br/>drop pods not Ready"]
  F --> S1["prefix-cache scorer<br/>P1 1.0 · P2 0.0"]
  F --> S2["queue scorer<br/>P1 0.6 · P2 0.9"]
  F --> S3["KV-cache scorer<br/>P1 0.4 · P2 0.7"]
  S1 -->|"x 3"| SUM["weighted sum<br/>P1 3.0 + 1.2 + 0.8 = 5.0<br/>P2 0.0 + 1.8 + 1.4 = 3.2"]
  S2 -->|"x 2"| SUM
  S3 -->|"x 2"| SUM
  SUM --> PK["picker: highest wins<br/>to P1"]
  classDef gpu fill:#e8f5d0,stroke:#76b900,stroke-width:2px,color:#000
  classDef k8s fill:#dbe9ff,stroke:#1f6feb,stroke-width:2px,color:#000
  classDef ext fill:#f6f8fa,stroke:#57606a,color:#000
  classDef bad fill:#ffe5e5,stroke:#cf222e,color:#000
  class Q ext
  class F,S1,S2,S3,SUM k8s
  class PK gpu
```

The numbers are an illustration (1.0 = best): P1 is busier, but holds user A's prefix, and the prefix weight wins. If P1's queue grew long enough, the queue and KV scores would outweigh the prefix score and the request would go to P2, which is how the router avoids piling everyone onto one replica.

## 4. Integrations

- **Traefik (`lab-gateway`)** carries both hostnames as ordinary HTTPRoutes; Traefik itself does not need to understand inference routing, because in standalone mode the router is just another backend Service. The llm-serving NetworkPolicy already admits traffic from the `ingress` namespace.
- **Quota and memory walls** (Chapter 05): every new container has request = limit; the router's values set its EPP and proxy memory explicitly, so the LimitRange default (512 Mi) does not apply silently.
- **LiteLLM** is not involved; this chapter measures the routing layer underneath it. Putting LiteLLM in front of `pool.lab.local` later (an alias with `api_base: http://pool.lab.local/v1`) works like any other engine.
- **Prometheus** (Chapter 16): both vLLM pods expose `vllm:prefix_cache_queries_total` / `vllm:prefix_cache_hits_total`; `scripts/pool-cache-stats.sh` reads them per pod without Prometheus.

## 5. Lab

All commands run on the MacBook in `03-DeepSeek/lab` with the venv active (`source ~/.venvs/deepseek-lab/bin/activate`), unless the prompt says otherwise.

```mermaid
flowchart LR
  A["A · scout<br/>chart, values, arm64 images"] --> B["B · park vllm<br/>start 2-replica pool<br/>read KV size N"]
  B --> C["C · baseline<br/>bench via rr.lab.local"]
  C --> D["D · install router<br/>route pool.lab.local"]
  D --> E["E · same bench<br/>via pool.lab.local"]
  E --> T["compare table"]
  T --> F["F · uninstall, delete pool<br/>resume vllm"]
  classDef gpu fill:#e8f5d0,stroke:#76b900,stroke-width:2px,color:#000
  classDef k8s fill:#dbe9ff,stroke:#1f6feb,stroke-width:2px,color:#000
  classDef ext fill:#f6f8fa,stroke:#57606a,color:#000
  classDef bad fill:#ffe5e5,stroke:#cf222e,color:#000
  class A,F ext
  class B,D k8s
  class C,E,T gpu
```

### Step A · Scout the router chart and its images

The router moved from the Kubernetes SIG project into llm-d in 2026 and its chart is still young: **check before you install**. This step pins a version and confirms the images run on the Spark's arm64 CPU, the same discipline as Chapter 20 step 3 A.

🟦 **Run**

```bash
# ▶ MacBook · 03-DeepSeek/lab
source versions.env
helm version --short
git ls-remote --tags --refs "$LLMD_ROUTER_GIT" | awk -F/ '{print $3}' | sort -V | tail -5   # newest releases
REF=v1.6.0                                                               # the newest line above; also write it into versions.env as LLMD_ROUTER_REF
rm -rf "$LLMD_ROUTER_SRC" && git clone -q --depth 1 --branch "$REF" "$LLMD_ROUTER_GIT" "$LLMD_ROUTER_SRC"
ls "$LLMD_ROUTER_SRC/config/charts"                                      # chart folders in this release
helm dependency build "$LLMD_ROUTER_CHART" >/dev/null 2>&1 || true
helm show chart  "$LLMD_ROUTER_CHART"                                   # name, version, appVersion
helm show values "$LLMD_ROUTER_CHART" > /tmp/router-defaults.yaml
grep -n -E 'matchLabels|targetPort|proxy:|mode:|failOpen|resources:|repository:|tag:|weight|prefix|queue|kv-cache' /tmp/router-defaults.yaml | head -60
```

🟩 **Expected:** a few `vX.Y.Z` tags, a clone of that release, a `llm-d-router-standalone` folder in `config/charts`, the chart's `name:` and `version:`, and in the values: `router.modelServers.matchLabels`, a target port (8000 is vLLM's default), `router.proxy.mode`, `resources` for `epp` and `proxy`, the image repositories and tags, and a plugin list with prefix-cache, queue and KV-cache scorers.

Then pull the two images on the Spark to prove they have arm64 builds. These are the ones `router-values.yaml` uses for v1.1.0 (the EPP's chart default is the moving tag `main`, so the values pin the release tag; the EPP and Envoy defaults live in the `routerlib` sub-chart: `helm show values "$LLMD_ROUTER_SRC/config/charts/routerlib"`):

🟦 **Run**

```bash
ssh -t dgx-spark-1 'sudo crictl pull ghcr.io/llm-d/llm-d-router-endpoint-picker:v1.1.0 && sudo crictl pull docker.io/envoyproxy/envoy:distroless-v1.40.2'
```

🟩 **Expected:** `Image is up to date for sha256:…` for both. `no match for platform in manifest` means that tag has no arm64 build: pick the newest tag that has one, or see §7.

If a key in `router-values.yaml` is not in `/tmp/router-defaults.yaml` (the chart refuses unknown keys), rename it to the chart's spelling before step D.

| Command | What it does | Why |
|---|---|---|
| `source versions.env` | loads `LLMD_ROUTER_GIT`, `LLMD_ROUTER_SRC` and `LLMD_ROUTER_CHART` | one place for the router's source and chart |
| `git ls-remote --tags` | lists the router's release tags without downloading the repo | pick the newest release |
| `git clone --depth 1 --branch "$REF"` | downloads only that release into `~/src/llm-d-router` | the chart ships inside the repo, not in a Helm registry |
| `helm dependency build` | fetches any sub-charts the chart declares | `helm show` and `install` need them; harmless when there are none |
| `helm show chart` | prints the chart's metadata | confirms the folder is the right chart |
| `helm show values > /tmp/router-defaults.yaml` | saves every setting and its default | to check our values file against the real keys |
| `grep … router-defaults.yaml` | shows only the settings this chapter touches | pool selector, port, proxy mode, resources, images, scorers |
| `crictl pull` on the Spark | downloads each image into containerd | proves an arm64 build exists before the pod needs it |

### Step B · Park r1-7b and start the model pool

🟦 **Run**

```bash
# ▶ MacBook · 03-DeepSeek/lab
scripts/vllm-park.sh park
kubectl --context spark-root apply -k k8s/routing
kubectl --context spark-root -n llm-serving rollout status deploy/qwen-pool --timeout=20m
kubectl --context spark-root -n llm-serving get pods -l app=qwen-pool -o wide
for p in $(kubectl --context spark-root -n llm-serving get pods -l app=qwen-pool -o name); do
  kubectl --context spark-root -n llm-serving logs "$p" | grep -E 'GPU KV cache size|Maximum concurrency' | tail -2
done
kubectl --context spark-root -n llm-serving describe quota serving-budget | grep -E 'memory|gpu'
```

🟩 **Expected:** `vllm parked`; two `qwen-pool` pods `1/1 Running` after a few minutes (the first start downloads ~3 GB and compiles once); each log shows `GPU KV cache size: N tokens` with N ≈ 100–130K; quota ≈ 72 of 90 Gi and 4 of 6 slices. **Write down N.**

| Command | What it does | Why |
|---|---|---|
| `scripts/vllm-park.sh park` | scales the r1-7b `vllm` to 0 (or pauses KEDA) and waits until its pod is gone | frees 28 Gi of quota and one slice for the pool |
| `apply -k k8s/routing` | creates the 2-replica Deployment, the `qwen-rr` Service and the `rr.lab.local` route | the pool and the baseline door |
| `rollout status … --timeout=20m` | waits until both replicas are Ready | first start downloads the model |
| `logs … grep 'GPU KV cache size'` | prints each replica's KV capacity in tokens | sizes the benchmark (step C) |
| `describe quota` | shows used vs allowed memory and slices | confirms the lab fits its wall |

### Step C · Baseline: round-robin

Add the two hostnames once (Traefik's address, like `api.lab.local`):

🟦 **Run**

```bash
grep -q 'rr.lab.local' /etc/hosts || echo '192.168.0.115 rr.lab.local pool.lab.local' | sudo tee -a /etc/hosts
curl -s http://rr.lab.local/v1/models | jq -r '.data[].id'
```

🟩 **Expected:** `qwen-pool`.

Size the run from N (step B) and one probe of the prompt length:

🟦 **Run**

```bash
python3 tools/prefix_bench.py --url http://rr.lab.local --users 2 --rounds 1 --concurrency 1 | grep prompt
```

🟩 **Expected:** `prompt ~3,xxx tokens per request`. Users ≈ 1.5 × N ÷ that number; for N = 110,000 and 3,300 tokens that is 50. Use the same number for both doors.

🟦 **Run**

```bash
U=50                                                   # your number
scripts/pool-cache-stats.sh                            # before
python3 tools/prefix_bench.py --url http://rr.lab.local --users $U --rounds 4 --concurrency 8 --out results/routing-rr.json
scripts/pool-cache-stats.sh                            # after
```

🟩 **Expected:** a table with `round 1` and `rounds 2+` TTFT, 0 errors, and per-pod counters. Note the TTFT p50 of rounds 2+, and each pod's increase in `prefix_queries` and `prefix_hits` (after minus before): the run's hit rate is Σ hits ÷ Σ queries.

| Command | What it does | Why |
|---|---|---|
| `/etc/hosts` line | points both names at Traefik | the HTTPRoutes match on hostname |
| `prefix_bench.py … --users 2 --rounds 1` | one tiny run that prints the prompt length in tokens | sizes the real run against the KV cache |
| `pool-cache-stats.sh` | per pod: requests finished, prefix-cache queries and hits (tokens), hit rate since start | before/after difference = this run's effect |
| `prefix_bench.py --url http://rr.lab.local … --out` | U users × 4 rounds, 8 in flight, streaming, TTFT per request, saved as JSON | the baseline numbers |

### Step D · Install the router and its route

🟦 **Run**

```bash
source versions.env
kubectl --context spark-root apply --server-side -k "$LLMD_ROUTER_SRC/config/crd"   # once per cluster: InferencePool, InferenceObjective
kubectl --context spark-root get crd | grep -E 'inference'
helm upgrade --install qwen-router "$LLMD_ROUTER_CHART" \
  --kube-context spark-root -n llm-serving -f k8s/routing/router-values.yaml
kubectl --context spark-root -n llm-serving get pods,svc -l app.kubernetes.io/instance=qwen-router
kubectl --context spark-root -n llm-serving get inferencepool 2>/dev/null
```

🟩 **Expected:** one router pod `2/2 Running` (EPP + Envoy), a Service, and an InferencePool selecting `app=qwen-pool`. If the labels differ, `kubectl … get pods,svc | grep qwen-router` finds them.

Point `pool.lab.local` at the router's Service (name and port from the output above):

🟦 **Run**

```bash
SVC=$(kubectl --context spark-root -n llm-serving get svc -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.spec.ports[*].name}{"\n"}{end}' | awk '/^qwen-router/ && / http/ {print $1; exit}')
PORT=$(kubectl --context spark-root -n llm-serving get svc "$SVC" -o jsonpath='{.spec.ports[?(@.name=="http")].port}')   # 8081
echo "$SVC:$PORT"
sed -e "s/ROUTER_SVC/$SVC/" -e "s/ROUTER_PORT/$PORT/" k8s/routing/router-route.yaml | kubectl --context spark-root apply -f -
curl -s http://pool.lab.local/v1/models | jq -r '.data[].id'
kubectl --context spark-root -n llm-serving logs deploy/"$SVC" --all-containers --tail=30 2>/dev/null | grep -iE 'pod|score|picked|error' | tail -10
```

🟩 **Expected:** `qwen-pool` from `pool.lab.local`, and EPP log lines that name a picked pod per request. `echo` prints the router Service and `8081`: the chart's client port (named `http`), not the EPP's gRPC port.

| Command | What it does | Why |
|---|---|---|
| `apply --server-side -k …/config/crd` | installs the CRDs (object types) `InferencePool` and `InferenceObjective` from the same release | the chart creates an InferencePool, and Kubernetes can only store types it knows; CRDs are cluster-wide, so Helm leaves them to you |
| `helm upgrade --install qwen-router … -f router-values.yaml` | installs EPP + Envoy (+ InferencePool) from the release cloned in step A | the cache-aware door |
| `get pods,svc -l app.kubernetes.io/instance=qwen-router` | lists what the release created | finds the Service for the route |
| `get inferencepool` | shows the pool object | confirms the selector `app=qwen-pool` |
| `sed … router-route.yaml \| kubectl apply -f -` | fills in the Service name and port, applies the HTTPRoute | `pool.lab.local` → router |
| `logs … grep picked` | shows routing decisions | proof that the EPP, not Cilium, chose the pod |

### Step E · The same benchmark through the router

🟦 **Run**

```bash
scripts/pool-cache-stats.sh                            # before
python3 tools/prefix_bench.py --url http://pool.lab.local --users $U --rounds 4 --concurrency 8 --out results/routing-llmd.json
scripts/pool-cache-stats.sh                            # after
```

🟩 **Expected:** the same shape of output. Compare with step C:

| Measure | Round-robin (`rr`) | llm-d router (`pool`) |
|---|---|---|
| TTFT p50, round 1 (cold) | | |
| TTFT p50, rounds 2+ | | |
| TTFT p90, rounds 2+ | | |
| Prefix-cache hit rate (Σ hits ÷ Σ queries, this run) | | |
| Requests per pod (balance) | | |
| Wall time | | |

**Measured on dgx-spark-1, 2026-12-15** (48 users × 4 rounds, ~2,913-token contexts, concurrency 8, KV caches 80,592 and 107,824 tokens, FlashInfer attention; hit rate = Σ hits ÷ Σ queries from the before/after counters):

| Measure | Round-robin (`rr`) | llm-d router (`pool`) | Change |
|---|---|---|---|
| TTFT p50, round 1 (cold) | 0.670 s | 0.687 s | same (nobody warm yet) |
| TTFT p50, rounds 2+ | 0.359 s | **0.175 s** | **2.05× faster** |
| TTFT p90, rounds 2+ | 0.624 s | 0.566 s | −9 % |
| TTFT mean, rounds 2+ | 0.334 s | 0.276 s | −17 % |
| Prefix-cache hit rate | 41 % (229,344 / 560,092) | **59 %** (327,712 / 559,315) | +18 points |
| Requests per pod | 96 / 96 | 85 / 108 | still balanced |
| Wall time | 28.8 s | 24.7 s | −14 % |

The median returning user got the first token twice as fast, because the router sent them back to the replica holding their document. The p90 barely moved: those are the requests the router sent elsewhere to balance load, or whose prefix the smaller cache had evicted (the router tracks what it *sent*, not what each pod still holds). Precise prefix routing on vLLM's KV events (§8) targets exactly that tail.

![Measured results: round-robin vs llm-d router](images/ch21-routing-results.jpg)

What a good result looks like: round 1 about equal (nobody is warm yet); rounds 2+ clearly faster through the router; a clearly higher hit rate; requests still split roughly evenly between the two pods (if one pod took almost everything, the prefix scorer overpowers the load scorers). Repeat each door once more with a new seed to see the spread between runs.

### Step F · Restore the lab

🟦 **Run**

```bash
kubectl --context spark-root -n llm-serving delete httproute qwen-router --ignore-not-found
helm uninstall qwen-router --kube-context spark-root -n llm-serving
kubectl --context spark-root delete -k k8s/routing
scripts/vllm-park.sh resume
kubectl --context spark-root -n llm-serving describe quota serving-budget | grep -E 'memory|gpu'
```

🟩 **Expected:** the router, pool and routes gone, `vllm` back `1/1` (the inference CRDs stay: harmless, and step D skips them next time), quota back to ≈ 78 of 90 Gi. The downloaded model stays in `model-cache` (3 GB) for the next run; remove it with `rm -rf /models/hf/models--Qwen--Qwen2.5-1.5B-Instruct` inside any vLLM pod if you want the space back.

| Command | What it does | Why |
|---|---|---|
| `delete httproute qwen-router` | removes the `pool.lab.local` route | it points at a Service that is about to go |
| `helm uninstall qwen-router` | removes EPP, Envoy, their Service and the InferencePool | leaves no router behind |
| `delete -k k8s/routing` | removes the pool, the baseline Service and its route | frees 20 Gi and two slices |
| `scripts/vllm-park.sh resume` | brings r1-7b back and waits until it is Ready | `reasoning-fast` and the fallback for `fast` / `smart` |

## 6. Verify

```bash
# ▶ MacBook · 03-DeepSeek/lab
ls -l results/routing-rr.json results/routing-llmd.json
python3 - <<'EOF'
import json, statistics
for f in ("results/routing-rr.json", "results/routing-llmd.json"):
    d = json.load(open(f)); w = sorted(x["ttft"] for x in d["results"] if x["round"] > 1)
    print(f"{f:32} rounds 2+: {len(w)} requests, TTFT p50 {w[len(w)//2]:.3f} s, mean {statistics.fmean(w):.3f} s, errors {len(d['errors'])}")
EOF
```

✅ **Done when** both result files exist with 0 errors, the §5 step E table is filled from them and from `pool-cache-stats.sh`, the EPP log shows picked pods, and step F has restored `vllm` and the quota.

## 7. Troubleshooting

| You see | Cause | Fix |
|---|---|---|
| `helm show chart`: `unable to locate any tags in provided repository` | an `oci://` chart path that isn't published (the router chart ships in the repo) | use the clone from step A; `LLMD_ROUTER_CHART` points at the local folder |
| `helm show chart`: `path … not found` | this release keeps the chart in another folder | `ls "$LLMD_ROUTER_SRC/config/charts"` and set `LLMD_ROUTER_CHART` to the standalone folder |
| `helm install`: `additional properties … not allowed` / `unknown field` | a key in `router-values.yaml` is spelled differently in this chart version | compare with `/tmp/router-defaults.yaml` (step A), rename the key |
| router pod `ErrImagePull` / `exec format error` | no arm64 build of the EPP or Envoy tag | step A's `crictl pull`; pick a tag with arm64, or build the EPP from source (`Dockerfile.epp`) with `docker buildx --platform linux/arm64` on the Spark, as with llama.cpp in Chapter 20 |
| `qwen-pool` CrashLoopBackOff; `logs --previous` shows `No device code available for GPU ISA 121` / `CUDA_ERROR_UNSUPPORTED_PTX_VERSION` in a `flash_fwd_splitkv` kernel | vLLM chose FlashAttention for this model; that kernel has no GB10 build in the 26.09 image, and its PTX is newer than driver 580 can compile (Qwen3.6 on `vllm-next` uses a different variant, so it works) | `--attention-backend=FLASHINFER` (already in `qwen-pool.yaml`); if FlashInfer fails too, `--attention-backend=TRITON_ATTN` |
| `helm install`: `no matches for kind "InferencePool" in version "inference.networking.k8s.io/v1"` / `ensure CRDs are installed first` | the inference CRDs are not on the cluster | the `apply --server-side -k "$LLMD_ROUTER_SRC/config/crd"` line at the top of step D, then install again |
| router pod `Pending`, `exceeded quota` | `vllm` not parked, or router resources larger than the values file | `scripts/vllm-park.sh park`; check `describe quota` |
| `pool.lab.local` 404 | HTTPRoute not attached or wrong Service/port | `kubectl … get httproute qwen-router -o yaml` → `Accepted` and `ResolvedRefs` True; rerun the `sed` line |
| `pool.lab.local` 503 / `no healthy upstream` | the InferencePool selects no Ready pods (label or port mismatch) | `get inferencepool -o yaml`: selector `app: qwen-pool`, port 8000; pods `1/1` |
| EPP log: metric not found / scrape errors | vLLM 0.29 metric names differ from the chart's defaults | set the EPP's metric-name flags in the values to the names in `curl …/metrics` (e.g. `vllm:kv_cache_usage_perc`, `vllm:num_requests_waiting`) |
| both doors give the same hit rate | the caches are big enough to hold every user on both pods | raise `--users` (1.5–2 × N ÷ prompt tokens) or lower `--gpu-memory-utilization` to 0.06 |
| one pod takes nearly all requests through the router | prefix weight high, load scorers not seeing load | raise `--concurrency`; check the scorer weights in `/tmp/router-defaults.yaml` |
| `prefix_bench.py`: `HTTP 404 … model` | `--model` doesn't match `--served-model-name` | `--model qwen-pool` |

## 8. Scale-out path

- **More replicas, more benefit.** With N replicas a blind spread finds the warm cache 1 time in N; the router's advantage grows with N. A second Spark doubles the pool (one InferencePool can span nodes).
- **Precise prefix routing.** vLLM can publish **KV events** (blocks stored and evicted); llm-d's precise prefix-cache scorer subscribes to them and routes on what each pod really still holds, instead of what the router remembers sending.
- **Prefill/decode disaggregation.** Separate prefill pods (compute-bound) from decode pods (bandwidth-bound) and move the KV cache between them over RDMA (NIXL). On one Spark this is a demonstration, not a speed-up; across two Sparks over the CX-7 link it is the real pattern of large deployments.
- **KV-cache offload.** Keep evicted blocks in CPU memory or on NVMe (LMCache / vLLM KV connectors) so a returning user finds their prefix even after the GPU cache filled: the storage side of this chapter, and Project 2 of the learning plan.
- **Gateway mode.** With a Gateway API implementation that speaks the inference extension (Istio 1.30+, agentgateway, NGINX Gateway Fabric, GKE), the same EPP plugs into the gateway through an InferencePool backend instead of running its own Envoy.

## 9. Checklist

- [ ] Step A: release tag pinned in `versions.env` (`LLMD_ROUTER_REF`), chart cloned; EPP and Envoy images pulled on the Spark (arm64)
- [ ] Step B: `vllm` parked; two `qwen-pool` replicas Ready; KV cache size N recorded
- [ ] Step C: baseline run through `rr.lab.local` saved; per-pod counters before and after
- [ ] Step D: router installed, InferencePool selects the pool, `pool.lab.local` answers, EPP log shows picks
- [ ] Step E: router run saved; the comparison table filled with your numbers
- [ ] Step F: router, pool and routes removed; `vllm` resumed; quota back to normal
- [ ] Write-up: the step E table plus one paragraph on what you saw; it is a portfolio piece
