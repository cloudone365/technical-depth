#!/usr/bin/env bash
# Park or resume EVERY model server in llm-serving, so one experiment gets the whole Spark
# (unified memory + serving-budget quota). Parks r1-7b `vllm` (via vllm-park.sh, KEDA-aware),
# `vllm-next` (fast/smart) and `bge-m3` (embeddings: RAG in Open WebUI stops while parked).
# The stack (litellm, open-webui, qdrant, litellm-db) keeps running. If Argo CD runs, self-heal
# on deepseek-20-apps is paused while parked and turned back on by resume.
#   scripts/solo-park.sh park                     # all three to 0, wait until their pods are gone
#   scripts/solo-park.sh park --keep-embeddings   # only the chat models; bge-m3 (RAG) keeps running
#   scripts/solo-park.sh resume    # back to the replicas they had, wait until Ready
#   scripts/solo-park.sh status
set -euo pipefail
CTX=${CTX:-spark-root}; NS=${NS:-llm-serving}
k() { kubectl --context "$CTX" -n "$NS" "$@"; }
HERE=$(cd "$(dirname "$0")" && pwd)
OTHERS=(vllm-next bge-m3)
[[ "${2:-}" == "--keep-embeddings" ]] && OTHERS=(vllm-next)
ANN=lab.local/parked-replicas
# Argo CD (Chapter 28) self-heals deepseek-20-apps, which owns bge-m3: pause self-heal while parked.
APP=deepseek-20-apps
argo() { kubectl --context "$CTX" -n argocd "$@"; }
has_argo() { argo get application "$APP" >/dev/null 2>&1; }
selfheal() { has_argo && argo patch application "$APP" --type merge \
  -p "{\"spec\":{\"syncPolicy\":{\"automated\":{\"selfHeal\":$1}}}}" >/dev/null && echo "argo $APP selfHeal=$1"; return 0; }

case "${1:-status}" in
  park)
    [[ " ${OTHERS[*]} " == *" bge-m3 "* ]] && selfheal false
    "$HERE/vllm-park.sh" park
    for d in "${OTHERS[@]}"; do
      r=$(k get deploy "$d" -o jsonpath='{.spec.replicas}')
      [[ "$r" == "0" ]] && { echo "$d already parked"; continue; }
      k annotate deploy "$d" "$ANN=$r" --overwrite >/dev/null
      k scale deploy "$d" --replicas=0
    done
    for d in "${OTHERS[@]}"; do
      while k get pod -l "app=$d" -o name | grep -q .; do sleep 5; done
    done
    echo "all models parked"; k describe quota serving-budget | sed -n '/Resource/,$p' ;;
  resume)
    OTHERS=(vllm-next bge-m3)
    for d in "${OTHERS[@]}"; do
      r=$(k get deploy "$d" -o jsonpath="{.metadata.annotations.lab\.local/parked-replicas}")
      k scale deploy "$d" --replicas="${r:-1}"
      k annotate deploy "$d" "$ANN-" >/dev/null 2>&1 || true
    done
    "$HERE/vllm-park.sh" resume
    for d in "${OTHERS[@]}"; do k rollout status deploy/"$d" --timeout=20m; done
    selfheal true
    echo "all models resumed" ;;
  status)
    for d in vllm "${OTHERS[@]}"; do
      k get deploy "$d" -o jsonpath='{.metadata.name}: {.status.readyReplicas}/{.spec.replicas} ready{"\n"}'
    done ;;
  *) echo "usage: $0 park [--keep-embeddings] | resume | status" >&2; exit 2 ;;
esac
