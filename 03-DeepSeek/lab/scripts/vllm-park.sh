#!/usr/bin/env bash
# Park or resume the r1-7b `vllm` Deployment (reasoning-fast, and the fallback for fast/smart)
# to free its quota (28 Gi, 1 GPU slice) for an experiment. Same logic as park_vllm /
# resume_vllm in Chapter 07 §5, as a script so it works from any shell (zsh included).
#   scripts/vllm-park.sh park     # scale to 0 (or pause KEDA) and wait until the pod is gone
#   scripts/vllm-park.sh resume   # back to 1 replica and wait until Ready
#   scripts/vllm-park.sh status
set -euo pipefail
CTX=${CTX:-spark-root}; NS=${NS:-llm-serving}
k() { kubectl --context "$CTX" -n "$NS" "$@"; }
has_keda() { k get scaledobject vllm >/dev/null 2>&1; }

case "${1:-status}" in
  park)
    if has_keda; then k annotate scaledobject vllm autoscaling.keda.sh/paused-replicas=0 --overwrite
    else k scale deploy vllm --replicas=0; fi
    while k get pod -l app=vllm -o name | grep -q .; do sleep 5; done
    echo "vllm parked" ;;
  resume)
    if has_keda; then k annotate scaledobject vllm autoscaling.keda.sh/paused-replicas-
    else k scale deploy vllm --replicas=1; fi
    k rollout status deploy/vllm --timeout=20m
    echo "vllm resumed" ;;
  status)
    k get deploy vllm -o jsonpath='{.metadata.name}: {.status.readyReplicas}/{.spec.replicas} ready{"\n"}' ;;
  *) echo "usage: $0 park|resume|status" >&2; exit 2 ;;
esac
