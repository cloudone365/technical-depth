# Maintenance · 2026-12-12

| | |
|---|---|
| **Outcome** | Kubernetes 1.36.5 → **1.36.8**, Open WebUI v0.6.30 → **v0.14.0**, three ghost pods removed, **187 GB** of unused models deleted, vllm-next restarts **6 min 17 s → 4 min 28 s**, firmware-inventory playbook fixed, repo and cluster back in step |
| **Downtime** | about 30 min of chat outage during the Kubernetes drain (12:08–12:43 EST); a few minutes for the Open WebUI migration |
| **Systems** | dgx-spark-1 (root cluster `spark-root`), Semaphore on sema01, MacBook clone of this repo |
| **Commits** | `a90b2b3` · `6aef9cc` · `a43f4cf` · `b16d2a2` · `d6884df` · `add761e` |

Lab state before the session: last touched 2026-11-08. The Spark had rebooted on 2026-11-01 at 14:52 (most likely a power cut) and has run DGX OS 7.6 (kernel `7.0.0-1019-nvidia`, driver `580.178.04`) since 2026-10-11.

---

## 1. Ghost pods after the November reboot

**Seen:** `bge-m3`, `vllm` and `vllm-next` each had an old pod in `Unknown` (age 43 d) next to a healthy `1/1` replacement. Kubernetes lost track of the pre-reboot copies and never cleaned them up. A pod in `Unknown` is not finished, so it can keep holding `serving-budget` quota.

🟦 **Run**

```bash
kubectl --context spark-root -n llm-serving delete pod <the three Unknown pods> --grace-period=0 --force
kubectl --context spark-root get pods -A | grep -E 'Unknown|Terminating'      # prints nothing
```

🟩 **Result:** no `Unknown` pods left; quota `requests.memory` afterwards 77.8 Gi of 90 Gi. GPU, driver and all 15 slices were healthy throughout.

## 2. Firmware inventory playbook (28.1) crashed

**Seen:** `Build per-host record` failed with `The filter plugin 'ansible.builtin.first' failed: 'NoneType' object is not iterable`. `ethtool -i` returned no `firmware-version:` line for a CX-7 port, so `regex_search` gave `None`.

**Fix (`a90b2b3`):** non-matches are skipped, unreadable ports are recorded as `cx7_unreadable` and listed in the Summary. The same latent bug in `14.2-nccl-test.yml` (`nccl_busbw`) was fixed. Chapter 28 listing and troubleshooting updated.

## 3. Kubernetes 1.36.5 → 1.36.8

Procedure: [01-Ansible Chapter 19 §4.6](../01-Ansible/19-kubernetes-kubeadm-root-cluster-and-vclusters.md). Order matters: control plane first, kubelet second.

| Step | Command | Result |
|---|---|---|
| Snapshot | `ssh -t dgx-spark-1 'sudo systemctl start etcd-snapshot.service && sudo ls -lt /var/lib/etcd-snapshots \| head -3'` | snapshot taken |
| Control plane | on the Spark: `kubeadm=1.36.8-1.1`, `sudo kubeadm upgrade apply v1.36.8` | `SUCCESS!` |
| Drain | `kubectl --context spark-root drain dgx-spark-1 --ignore-daemonsets --delete-emptydir-data` | stopped on two unowned test pods (see below) |
| Kubelet/kubectl | Semaphore template `19.1 Kubernetes` | `failed=0` on dgx-spark-1 after the pin was bumped |
| Back in service | `systemctl restart kubelet`, `kubectl uncordon dgx-spark-1` | node `Ready`, `v1.36.8` |

**Pitfalls hit, and what to do next time**

| Seen | Cause | Next time |
|---|---|---|
| `ls: cannot open directory '/var/lib/etcd-snapshots': Permission denied` | the folder is root-only (snapshots contain every Secret) | `sudo ls` |
| drain: `cannot delete Pods that declare no controller: vc-dev-lab/dns-default-x-lab-tools-x-dev-lab …` | bare DNS test pods created inside the `dev-lab` vCluster | delete them inside the vCluster: `kubectl --context dev-lab -n lab-tools delete pod dns-default dns-ndots1` |
| 19.1: `Packages were downgraded and -y was used without --allow-downgrades` | the extra variable never reached the play, so the role default 1.36.5 tried to downgrade kubeadm (apt refused; nothing changed) | bump `kubeadm_cluster_version` in the role default (done, `6aef9cc`), or pass Semaphore extra variables as JSON: `{"kubeadm_cluster_version": "1.36.8"}` |
| 19.1: MetalLB `Address pool and L2 advertisement` retried 12× and failed: webhook `connection refused` | the node was still cordoned, so the MetalLB controller (webhook) could not be scheduled | **uncordon before running 19.1**, or rerun 19.1 after the uncordon (it did then pass) |
| chat dead for a few minutes after the uncordon | everything restarted at once; LiteLLM failed its first startup probe (DB not ready), vllm-next needed two starts | wait for all `llm-serving` pods to be `1/1` before testing |

**Repo (`6aef9cc`):** `kubeadm_cluster_version` and `KUBERNETES_VERSION` set to 1.36.8; Chapter 19 and 02-Kubernetes docs updated; Chapter 19 troubleshooting gets the apt downgrade row. The Semaphore image keeps `kubectl` v1.36.5 (client skew is fine).

## 4. Model cache cleanup: 187 GB

Deleted (no longer served): R1-Distill-Qwen-32B BF16 (62 G), R1-Distill-Qwen-32B-FP8-dynamic (32 G), R1-Distill-Qwen-14B (28 G), QwQ-32B-AWQ (19 G), Qwen2.5-32B-Instruct-AWQ (19 G), Qwen2.5-7B-Instruct (15 G), gpt-oss-20b GGUF (12 G). The local `r1-14b` catalog overlay was removed too.

🟦 **Run** (the command used)

```bash
kubectl --context spark-root -n llm-serving exec deploy/vllm -- sh -c 'rm -rf /models/hf/models--<org>--<name> … ; du -sh /models/hf/models--* /models/gguf/* | sort -h'
```

🟩 **Kept:** R1-7B (`vllm`), bge-m3, Qwen2.5-0.5B (smoke tests), Qwen3.6 NVFP4 (`fast`/`smart`). Disk: 350 GB used of 3.7 TB. `fast-llamacpp` re-downloads its GGUF on its next start.

**Where the files live (learned today):** both vLLM pods use `HF_HOME` = `HF_HUB_CACHE` = `/models/hf` on the `model-cache` claim. vLLM 25.09 keeps weights inside `/models/hf/models--<org>--<name>/`. vLLM 26.09 (newer `huggingface_hub`) keeps Qwen3.6's weights in **`/models/hf/blobs/` (24 G)**, and its `models--…` folder (9.9 M) holds only symlinks. `/models/hf/xet/` (2.2 G) is a download chunk cache. **Never delete `/models/hf/blobs`.** Measure symlinked models with `du -shL …/snapshots/*/`.

## 5. Faster vllm-next restarts

| Experiment | Main weights | init engine | Whole rollout | Verdict |
|---|---|---|---|---|
| Before | 94.8 s (+ 17.5 s MTP head) | 196 s (compile 15.9 s) | 6 min 17 s | — |
| `--safetensors-load-strategy=prefetch` | 93.3 s (+ 13.0 s) | — | — | reverted: the disk is not the bottleneck; the loader's per-tensor NVFP4 work is |
| `VLLM_CACHE_ROOT=/models/hf/vllm-cache` (second start) | unchanged | **101 s** (compile 0.5 s) | **4 min 28 s** | **kept** (`a43f4cf`) |

Remaining restart time: container start ~1 min, weights ~1 min 50 s, CUDA graph capture 63 s + 13 s. Graph capture could only shrink by capturing fewer batch sizes, which costs throughput at 32 users.

## 6. Repo caught up with the cluster

| Commit | What |
|---|---|
| `b16d2a2` | `qwen3.6-35b-nvfp4`: `--enable-auto-tool-choice --tool-call-parser=qwen3_coder`, `max_len: 65536` (running since 2026-11-08, only on the MacBook until today) |
| `d6884df` | `bge-m3`: util 0.03, 5 Gi (running since November) |

The MacBook clone had diverged (local commit vs today's pushes): `git stash -u; git pull --rebase; git push; git stash pop` resolved it without conflicts.

## 7. Open WebUI v0.6.30 → v0.14.0

| Step | Command | Result |
|---|---|---|
| Backup | `kubectl --context spark-root -n llm-serving create job --from=cronjob/webui-backup webui-backup-pre-v014` | `integrity: ok` |
| Pre-pull | `ssh -t dgx-spark-1 'sudo crictl pull ghcr.io/open-webui/open-webui:v0.14.0'` | arm64 image present |
| Switch | `kubectl --context spark-root -n llm-serving set image statefulset/open-webui webui=ghcr.io/open-webui/open-webui:v0.14.0` | database migrated on first start |
| Verify | `curl -s http://webui.lab.local/api/version`; browser: old chats, `fast`/`smart`, a PDF upload | all working |

`set image` instead of `apply -f open-webui.yaml`, because the manifest also carries the session-key Secret with a placeholder value. Keep `webui-backup-pre-v014` for a couple of weeks; a migrated database cannot be read by v0.6.30. Repo pin: `add761e`.

---

## Still open

| Item | Why | Where |
|---|---|---|
| Patch sema01 and vault01 (`apt upgrade`, reboot, unseal Vault) | OS security updates | `ssh <vm> 'apt list --upgradable'` |
| Vault to 2.0.3 or later | security advisory for versions before 2.0.3 | Chapter 17/18 |
| LiteLLM (pinned v1.77.5-stable) | many releases behind | Chapter 12 (back up `litellm-db` first) |
| Container images: `/var/lib/containerd` 157 G, `/var/lib/docker` 88 G | old TensorRT-LLM, vLLM 26.01, SGLang, Triton images and llama.cpp build cache | remove by name with `crictl rmi`; **never** `crictl rmi --prune` (it would delete the locally built `spark-local/llama.cpp:server-sm121`) |
| Rerun 28.1 Firmware inventory | first run after the fix | Semaphore template `28.1` |
| NGC vLLM 26.11 | candidate for the vllm-next test path (Qwen4 support) | 03-DeepSeek Chapter 20 step 3 pattern |
