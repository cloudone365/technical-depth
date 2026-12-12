# Lab maintenance log

One page per maintenance session on the DGX Spark lab: what was changed, what broke on the way, and what is still open. Newest first.

| Date | Session | Highlights |
|---|---|---|
| 2026-12-12 | [Maintenance · 2026-12-12](2026-12-12-maintenance.md) | Kubernetes 1.36.8, Open WebUI v0.14.0, 187 GB of models removed, vllm-next restarts 30 % faster, ghost pods after the Nov 1 reboot |

## Return check after a break

Run this first whenever the lab has been left alone for a while.

🟦 **Run**

```bash
# ▶ MacBook
cd ~/Documents/AI_Journey/technical-depth && git status -s && git pull --ff-only
source ~/.venvs/deepseek-lab/bin/activate
ssh dgx-spark-1 'uptime -s; uname -r; free -g | head -2; df -h / | tail -1; nvidia-smi --query-gpu=name,driver_version --format=csv,noheader'
kubectl --context spark-root get nodes
kubectl --context spark-root get pods -A | grep -vE 'Running|Completed'
kubectl --context spark-root -n llm-serving describe quota serving-budget | grep -E 'memory|gpu|cpu'
curl -s -o /dev/null -w 'api %{http_code}\n'   http://api.lab.local/health/liveliness
curl -s -o /dev/null -w 'webui %{http_code}\n' http://webui.lab.local/health
ssh vault01 'vault status | grep -E "Sealed|Version"'
ssh sema01 'docker ps --format "{{.Names}} {{.Status}}"'
```

🟩 **Healthy:** `git pull` is up to date; the node is `Ready`; the unhealthy-pods filter prints only its header (any `Unknown` pod next to a running copy is a ghost from a reboot: force-delete it); quota well under 90 Gi; `api 200`, `webui 200`; Vault `Sealed false`; Semaphore `Up`.

## Rules learned the hard way

- **Upgrade order for Kubernetes:** etcd snapshot → `kubeadm upgrade apply` → drain → kubelet via 19.1 → restart kubelet → **uncordon** → rerun 19.1 if MetalLB failed. Bump the pinned version in the repo so 19.1 never tries to downgrade.
- **Semaphore extra variables are JSON**, e.g. `{"kubeadm_cluster_version": "1.36.8"}`; `key=value` is silently ignored there.
- **Never `crictl rmi --prune`** on the Spark, and **never delete `/models/hf/blobs`** (Qwen3.6's weights).
- **Back up `webui.db` before any Open WebUI upgrade**; switch the image with `kubectl set image`, not by re-applying the manifest.
- **Commit catalog changes the same day.** A flag that exists only in a local `models.yaml` disappears on the next apply from a fresh clone.
