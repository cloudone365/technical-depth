# Model shoot-out: Qwen4-35B-A3B vs Qwen3.6-35B-A3B

A controlled comparison of two served models on the same Spark: public benchmarks, tool calling, vision, long context, load, and a blind A/B on your own prompts. The winner is decided by a rule you fix **before** looking at results.

## How it works

```
 lm-eval ─┐
 EvalPlus ┤                 settings proxy (:18100)                 port-forward
 our suites ┼─► /t/<suite>/v1/... ─► forces temperature, top_p, top_k, ─► :18000 / :18001 ─► vLLM pod
 A/B      ┘                 max_tokens, thinking on/off; logs tokens
                            and answer time per suite (proxy.jsonl)
```

Every harness talks to `tools/settings_proxy.py`, never to the model directly, so both models get identical settings whatever each harness would send by default. lm-eval, for example, caps many tasks at 256–2,048 tokens, which would cut reasoning off.

| Setting forced by the proxy | Thinking on | Thinking off |
|---|---|---|
| temperature / top_p / top_k | 0.6 / 0.95 / 20 | 0.7 / 0.8 / 20 |
| max_tokens | 16,384 | 4,096 |
| thinking | `chat_template_kwargs.enable_thinking` | same, `false` |
| harness stop strings | dropped (vLLM would apply them to the reasoning too) | dropped |
| exceptions | vision + load always run with thinking off; load and needle keep their own max_tokens | |

## The test battery

| Suite | What | Size (full / `--quick`) | Grader |
|---|---|---|---|
| `lm` | GPQA Diamond (gated: needs `HF_TOKEN`) | 198 / 198 | lm-eval, answer letter |
| `lm` | MMLU-Pro, 14 subjects | 980 / 280 | lm-eval |
| `lm` | GSM8K-Platinum (cleaned GSM8K) | full set / 300 | lm-eval |
| `lm` | IFEval (instruction following) | 541 / 541 | lm-eval, prompt-level strict |
| `code` | HumanEval+ / MBPP+ | 164 + 378 / 164 | EvalPlus, runs the code against extra tests |
| `tools` | tool calling: single, choose, parallel, no-call, follow-up | 40 | `tools/tool_suite.py`, schema + argument checks |
| `vision` | 14 synthetic images + your own (`data/vision_own.jsonl`) | 14+ | `tools/vision_suite.py` |
| `needle` | long-context retrieval, 3 depths | 8k/32k/52k / 8k/32k | `tools/needle_test.py` |
| `load` | 1 / 4 / 8 / 16 users, fixed 256-token answers | — | `tools/load_sweep.py` |
| `ab` | 30 of your prompts, blind | 30 | you, then `tools/ab_blind.py reveal` |

## Decision rule (set before running)

Switch to Qwen4 only if **all** hold (`tools/shootout_report.py --candidate`):

1. **Blind A/B:** Qwen4 wins at least as many of your prompts as it loses.
2. **Tool calling:** Qwen4 is not significantly worse (p < 0.05).
3. **Every public benchmark:** Qwen4 is no more than 2 points lower (`--max-drop`).
4. **Speed:** Qwen4's median answer time over the text suites is lower.

---

## 0. One-time setup (on the Spark, so a sleeping laptop can't break a long run)

🟦 **Run**
```bash
# ▶ dgx-spark-1
cd ~/technical-depth && git pull -q && cd 03-DeepSeek/lab
python3 -m venv ~/.venvs/shootout && source ~/.venvs/shootout/bin/activate
pip install -q -r shootout/requirements.txt
lm_eval ls tasks 2>/dev/null | grep -cE "^\|(gpqa_diamond_cot_zeroshot|mmlu_pro|ifeval|gsm8k_platinum_cot_zeroshot) "
```
🟩 **Expected:** the install finishes without errors and the count is `4` (the four lm-eval tasks are found).

GPQA Diamond is gated. Accept its terms once at huggingface.co/datasets/Idavidrein/gpqa (signed in) and create a read token. Then either `hf auth login` once (the token is saved on the Spark) or `export HF_TOKEN=hf_…` in the shell that runs the tests. Without a token, GPQA is skipped and the rest runs; add it later with `--suites lm --lm-tasks gpqa`.

**Your prompts (recommended):** edit `data/ab_prompts.jsonl`. It has 30 seed prompts across voice, contact center, data center, AI networking, Kubernetes, LLM serving, automation, Python, writing and reasoning. Replace them with real questions you ask, keeping one JSON object per line: `{"id": "ab01", "topic": "...", "prompt": "..."}`.

**Your images (optional):** put photos or screenshots in `data/vision/own/` and add lines to `data/vision_own.jsonl`, for example
`{"id": "own-01", "image": "vision/own/rack.jpg", "question": "How many servers are in the rack? Number only.", "answer_any": ["4"]}`.

## 1. Qwen3.6 alone (r1-7b parked, bge-m3 stays)

🟦 **Run**
```bash
# ▶ dgx-spark-1 · 03-DeepSeek/lab — in tmux, so it survives a disconnect
tmux new -s shootout
source ~/.venvs/shootout/bin/activate
scripts/vllm-park.sh park
kubectl --context spark-root -n llm-serving port-forward svc/vllm-next 18001:8000 >/dev/null &
sleep 3; curl -s localhost:18001/v1/models | jq -r '.data[0].id'
scripts/model_shootout.sh --label qwen3.6 --url http://localhost:18001 --model qwen3.6-35b-nvfp4 --quick --concurrency 8
```
🟩 **Expected:** `qwen3.6-35b-nvfp4`, then a section per suite (`== tools ==`, `== vision ==`, …, `== done ==`). Results go to `results/shootout/qwen3.6-think/`. Detach with Ctrl-B, D; come back with `tmux attach -t shootout`.

## 2. Qwen4 alone (both chat models parked, bge-m3 stays)

🟦 **Run**
```bash
# ▶ dgx-spark-1 · 03-DeepSeek/lab
kill %1                                                    # the Qwen3.6 port-forward
scripts/solo-park.sh park --keep-embeddings
kubectl --context spark-root apply -k k8s/experiments/qwen4-35b-a3b
kubectl --context spark-root -n llm-serving rollout status deploy/qwen4-35b-a3b --timeout=30m
kubectl --context spark-root -n llm-serving port-forward svc/qwen4-35b-a3b 18000:8000 >/dev/null &
sleep 3
scripts/model_shootout.sh --label qwen4 --url http://localhost:18000 --model qwen4-35b-a3b --quick --concurrency 8
```
🟩 **Expected:** the same sections; results in `results/shootout/qwen4-think/`.

## 3. Optional: thinking off for both

Repeat steps 1 and 2 with `--thinking off --suites "tools lm code ab"`. This shows whether Qwen3.6's long reasoning is buying it accuracy, or whether both are good enough without thinking for fast answers.

## 4. Put the lab back

```bash
# ▶ dgx-spark-1 · 03-DeepSeek/lab
kill %1 2>/dev/null
kubectl --context spark-root delete -k k8s/experiments/qwen4-35b-a3b
scripts/solo-park.sh resume
```

## 5. Score the blind A/B

```bash
# ▶ dgx-spark-1 · 03-DeepSeek/lab
python3 tools/ab_blind.py sheet results/shootout/ab/qwen4-think.jsonl results/shootout/ab/qwen3.6-think.jsonl
```
Open `results/shootout/ab/sheet.md` (VS Code Markdown preview reads well; copy it to your Mac with `scp` if you prefer). For each prompt, write `1`, `2` or `tie` in the `better` column of `results/shootout/ab/scores.csv`. Don't open `key.json`. Then:
```bash
python3 tools/ab_blind.py reveal
```
🟩 **Expected:** wins per model, ties, and a sign test. p < 0.05 means a real preference; otherwise call it even.

## 6. The report and the verdict

```bash
# ▶ dgx-spark-1 · 03-DeepSeek/lab
python3 tools/shootout_report.py qwen4-think qwen3.6-think --candidate qwen4-think --out results/shootout/report.md
```
🟩 **Expected:** accuracy per test with 95% intervals, the difference with a p-value (`sig` when p < 0.05), cost and speed per suite, the load table, the A/B result, then the four decision checks and **Verdict: SWITCH / KEEP / PENDING**.

For a final decision, rerun the sampled suites with `--runs 3` (results pool across runs and the intervals narrow).

## How long it takes

Most of the time is reasoning tokens, so the model that thinks more takes longer. Rough figures with `--quick --concurrency 8` and thinking on:

| | Qwen4 (~150 tokens per easy answer) | Qwen3.6 (~950 per easy answer) |
|---|---|---|
| tools, vision, needle, load, A/B | ~15 min | ~30 min |
| IFEval + GPQA + GSM8K (300) + MMLU-Pro (280) | ~1–1.5 h | ~3–5 h |
| HumanEval+ | ~10 min | ~30 min |

The full set (no `--quick`) roughly doubles these. Run overnight in tmux.

| Command | What it does |
|---|---|
| `scripts/model_shootout.sh` | starts the proxy, runs every suite for one model, writes `results/shootout/<label>-<think\|nothink>/` |
| `tools/settings_proxy.py` | forces identical settings, drops stop strings, logs tokens and time per suite |
| `tools/tool_suite.py` | 40 tool-calling cases with schema checks |
| `tools/vision_suite.py` | image questions with known answers (thinking off) |
| `tools/needle_test.py --out` | long-context retrieval, now also as JSON |
| `tools/load_sweep.py` | TTFT and tok/s at 1, 4, 8 and 16 users |
| `tools/ab_blind.py collect / sheet / reveal` | blind A/B on your prompts with a sign test |
| `tools/shootout_report.py` | side by side, 95% intervals, p-values, decision rule |
| `tools/make_vision_set.py` | rebuilds the 14 synthetic images (already committed) |

## If something's off

| Symptom | Cause | Fix |
|---|---|---|
| `model server … not reachable` | the port-forward stopped | start it again; check the pod is `1/1` |
| `server serves [x], not y` | wrong `--model` | use the name from `curl …/v1/models` |
| GPQA skipped | no `HF_TOKEN`, or terms not accepted | accept the terms on Hugging Face, export the token |
| lm-eval errors `max_model_len` / context | prompt + 16,384 tokens too long | Qwen3.6's 65,536 fits every task here; lower `--max-tokens` in the proxy only if a task fails |
| Many empty answers in a suite | reasoning hit the 16,384-token cap | check `proxy.jsonl` for completion_tokens = 16384; report it as a model failure, it's the same cap for both |
| Spark freezes | unified memory full | don't run ComfyUI during the shoot-out; keep `free -g` available > 10 GB |
| `exceeded quota` when starting Qwen4 | the chat models are still running | `scripts/solo-park.sh status`, then step 2 again |
