#!/usr/bin/env bash
# Model shoot-out: runs the full test battery against ONE served model, through a settings proxy
# that forces identical generation settings (temperature, top_p, top_k, max_tokens, thinking).
# Run it once per model (and per thinking mode), then compare with tools/shootout_report.py.
# Full guide: shootout/README.md
#
#   scripts/model_shootout.sh --label qwen4 --url http://localhost:18000 --model qwen4-35b-a3b
#   scripts/model_shootout.sh --label qwen3.6 --url http://localhost:18001 --model qwen3.6-35b-nvfp4 --quick
#
# Options
#   --label NAME        results go to results/shootout/NAME-think (or -nothink)
#   --url URL           the model server (a port-forward), e.g. http://localhost:18000
#   --model NAME        served model name (curl URL/v1/models)
#   --thinking on|off   default on
#   --quick             smaller samples (~1.5 h per model with thinking); default is the full set
#   --runs N            repeat the sampled suites N times (default 1; 3 for a final decision)
#   --suites "..."      subset of: tools vision needle load lm code ab  (default: all)
#   --lm-tasks "..."    subset of the lm suite: ifeval gpqa gsm8k mmlu  (default: all four)
#   --concurrency N     parallel requests per suite (default 4)
#   --port N            settings proxy port (default 18100)
set -euo pipefail
LAB=$(cd "$(dirname "$0")/.." && pwd)
cd "$LAB"

LABEL= URL= MODEL= THINK=on QUICK=0 RUNS=1 SUITES="tools vision needle load lm code ab" CONC=4 PORT=18100
LMTASKS="ifeval gpqa gsm8k mmlu"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --label) LABEL=$2; shift 2 ;; --url) URL=$2; shift 2 ;; --model) MODEL=$2; shift 2 ;;
    --thinking) THINK=$2; shift 2 ;; --quick) QUICK=1; shift ;; --runs) RUNS=$2; shift 2 ;;
    --suites) SUITES=$2; shift 2 ;; --lm-tasks) LMTASKS=$2; shift 2 ;; --concurrency) CONC=$2; shift 2 ;; --port) PORT=$2; shift 2 ;;
    -h|--help) sed -n '2,23p' "$0"; exit 0 ;;
    *) echo "unknown option $1" >&2; exit 2 ;;
  esac
done
[[ -n "$LABEL" && -n "$URL" && -n "$MODEL" ]] || { echo "need --label, --url and --model" >&2; exit 2; }
want() { [[ " $SUITES " == *" $1 "* ]]; }
lmwant() { [[ " $LMTASKS " == *" $1 "* ]]; }
MODE=$([[ $THINK == on ]] && echo think || echo nothink)
OUT="results/shootout/${LABEL}-${MODE}"
mkdir -p "$OUT"
P="http://127.0.0.1:${PORT}"
log() { printf '\n\033[1m== %s ==\033[0m  %s\n' "$1" "$(date +%H:%M:%S)"; }

# --- preflight -------------------------------------------------------------------------------
curl -sf "$URL/v1/models" >/dev/null || { echo "model server $URL not reachable (port-forward running?)" >&2; exit 1; }
served=$(curl -s "$URL/v1/models" | python3 -c 'import json,sys; print(" ".join(m["id"] for m in json.load(sys.stdin)["data"]))')
[[ " $served " == *" $MODEL "* ]] || { echo "server serves [$served], not $MODEL" >&2; exit 1; }
if want lm; then
  command -v lm_eval >/dev/null || { echo "lm_eval missing: pip install -r shootout/requirements.txt" >&2; exit 1; }
  # a token in HF_TOKEN or one saved by `hf auth login` both work for the gated GPQA dataset
  HAVE_HF=$(python3 -c 'from huggingface_hub import get_token; print(1 if get_token() else 0)' 2>/dev/null || echo 0)
  if [[ $HAVE_HF != 1 ]] && lmwant gpqa; then
    echo "note: no Hugging Face token (HF_TOKEN or hf auth login) — GPQA Diamond is gated and will be skipped"
  fi
fi
if want code; then
  command -v evalplus.evaluate >/dev/null || { echo "evalplus missing: pip install -r shootout/requirements.txt" >&2; exit 1; }
fi

# --- settings proxy --------------------------------------------------------------------------
python3 tools/settings_proxy.py --upstream "$URL" --port "$PORT" --model "$MODEL" --thinking "$THINK" \
  --log "$OUT/proxy.jsonl" > "$OUT/proxy.out" 2>&1 &
PROXY=$!
trap 'kill $PROXY 2>/dev/null || true' EXIT
for _ in $(seq 1 30); do curl -sf "$P/v1/models" >/dev/null && break; sleep 0.5; done
head -1 "$OUT/proxy.out"
{ echo "label=$LABEL mode=$MODE model=$MODEL url=$URL quick=$QUICK runs=$RUNS started=$(date -Is)"
  head -1 "$OUT/proxy.out"; } > "$OUT/run-info.txt"

if [[ $QUICK == 1 ]]; then
  MMLU_LIMIT=20; GSM_LIMIT=300; CODESETS="humaneval"; NEEDLE_LEN="8000 32000"
else
  MMLU_LIMIT=70; GSM_LIMIT=""; CODESETS="humaneval mbpp"; NEEDLE_LEN="8000 32000 52000"
fi

lm_task() {  # task [limit] [extra flags...]
  local task=$1 limit=$2; shift 2
  local args=(--model local-chat-completions
    --model_args "model=$MODEL,base_url=$P/t/$task/v1/chat/completions,num_concurrent=$CONC,max_retries=3,tokenized_requests=False,timeout=3600"
    --tasks "$task" --apply_chat_template --log_samples --output_path "$RUN/lm/$task")
  [[ -n "$limit" ]] && args+=(--limit "$limit")
  lm_eval "${args[@]}" "$@" 2>&1 | tee "$RUN/lm/$task.log" | grep -E "^\|.*(exact_match|strict_acc)" || true
}

for r in $(seq 1 "$RUNS"); do
  RUN="$OUT/run$r"; mkdir -p "$RUN/lm"
  log "run $r/$RUNS" "$LABEL ($MODE) → $RUN"
  if want tools; then
    log tools "40 tool-calling scenarios"
    python3 tools/tool_suite.py --url "$P/t/tools" --model "$MODEL" --concurrency "$CONC" --out "$RUN/tools.json"
  fi
  if want vision; then
    log vision "14 images + your own (thinking forced off)"
    python3 tools/vision_suite.py --url "$P/t/vision" --model "$MODEL" --out "$RUN/vision.json"
  fi
  if want needle && [[ $r == 1 ]]; then
    log needle "long context: $NEEDLE_LEN tokens × 3 depths"
    python3 tools/needle_test.py --url "$P/t/needle" --model "$MODEL" --lengths $NEEDLE_LEN \
      --depths 0.1 0.5 0.9 --max-tokens 8192 --out "$RUN/needle.json"
  fi
  if want load && [[ $r == 1 ]]; then
    log load "1 / 4 / 8 / 16 users (thinking forced off)"
    python3 tools/load_sweep.py --url "$P/t/load" --model "$MODEL" --out "$RUN/load.json"
  fi
  if want lm; then
    if lmwant ifeval; then log lm "IFEval (541)"; lm_task ifeval ""; fi
    if lmwant gpqa && [[ ${HAVE_HF:-0} == 1 ]]; then
      log lm "GPQA Diamond (198, gated)"
      lm_task gpqa_diamond_cot_zeroshot ""
    fi
    if lmwant gsm8k; then log lm "GSM8K-Platinum ${GSM_LIMIT:-full}"; lm_task gsm8k_platinum_cot_zeroshot "$GSM_LIMIT"; fi
    if lmwant mmlu; then
      log lm "MMLU-Pro ($MMLU_LIMIT per subject × 14)"
      lm_task mmlu_pro "$MMLU_LIMIT" --fewshot_as_multiturn
    fi
  fi
  if want code; then
    for ds in $CODESETS; do
      log code "EvalPlus $ds+"
      evalplus.evaluate --model "$MODEL" --dataset "$ds" --backend openai --base-url "$P/t/code/v1" \
        --greedy --root "$RUN/evalplus" 2>&1 | tee "$RUN/evalplus-$ds.log" | grep -E "pass@1|humaneval|mbpp" | tail -4 || true
    done
  fi
done

if want ab; then
  log ab "30 blind A/B prompts (answers collected; scoring happens after both models)"
  python3 tools/ab_blind.py collect --url "$P/t/ab" --model "$MODEL" --label "${LABEL}-${MODE}" \
    --out "results/shootout/ab/${LABEL}-${MODE}.jsonl"
fi

echo "finished=$(date -Is)" >> "$OUT/run-info.txt"
log done "$OUT"
echo "next: run the other model, then  python3 tools/shootout_report.py <labelA>-$MODE <labelB>-$MODE --candidate <label>-$MODE"
