# 09 · NCP-AIN: NVIDIA-Certified Professional, AI Networking

A study plan for the NCP-AIN exam that uses what this repo already teaches, fills the gaps with hands-on labs, and ends with practice under exam conditions.

> **Exam facts (checked 2026-12-16 on NVIDIA's certification page)** · Professional level · 2 hours · **$500** (the price went up on 1 November 2026, when a **hands-on lab** was added) · pass/fail · English · proctored online via Certiverse · valid 2 years, renewed by retaking · no formal prerequisites; aimed at 2–3 years of data-center networking. Recheck the page before you book: the format changed recently.

---

## 1. The blueprint, and where you will practise each part

| Domain | Weight | What the exam asks you to do | Where in this repo | Hands-on here |
|---|---|---|---|---|
| **NVIDIA Spectrum Networking** | **30 %** | configure Spectrum-X for RoCE; QoS, ECN, PFC, adaptive routing, telemetry; BGP-EVPN multi-tenancy; use NVIDIA Air; diagnose with in-band telemetry and WJH; NetQ; install DOCA; SuperNIC | **new: chapters 01–04** · background: 07-Nvidia [18](../07-Nvidia/18-scale-out-networks-quantum-infiniband-vs-spectrum-x.md), [21](../07-Nvidia/21-dpus-and-smartnics-bluefield-and-doca-sdk.md) · 01-Ansible [14](../01-Ansible/14-rocev2-qos-and-nccl.md) | **DSX Air** (Cumulus Linux switches, NetQ) · **DOCA on the Spark** (its ConnectX-7) |
| **NVIDIA InfiniBand Networking** | **30 %** | initial setup and HA (subnet manager); PKeys for multi-tenancy; QoS and adaptive routing; UFM for link status and bandwidth | **new: chapter 06** · background: 01-Ansible [13](../01-Ansible/13-connectx7-fabric-and-opensm.md) (OpenSM), 07-Nvidia [18](../07-Nvidia/18-scale-out-networks-quantum-infiniband-vs-spectrum-x.md), [30](../07-Nvidia/30-advanced-fabric-management-ufm-cyber-ai-and-mst.md) | no IB switch here: concepts, configs and command output to read; OpenSM if a second Spark or a loop cable is available |
| **Troubleshooting Tools** | **20 %** | `cl-resource-query`, WJH, low-latency path checks, UFM system health, `ib_write_lat/bw`, `ibping`, `ibstat`, `ibdiagnet`, `ibnodes`, `iblinkinfo` | **new: chapter 07** · background: 07-Nvidia [25](../07-Nvidia/25-fabric-diagnostics-and-cluster-recovery-playbook.md) | `perftest` and `ibstat` on the Spark's CX-7 (RoCE) · `cl-resource-query` in DSX Air |
| **Automation and Configuration** | **10 %** | manage Spectrum-X with NVUE (templates, config files); Ansible playbooks for VLANs and RoCE | **new: chapter 05** · background: 01-Ansible (the whole module) | your **Semaphore** runs playbooks against the DSX Air switches |
| **AI Data Center Design and Optimization** | **5 %** | AI factory network architecture; rail-optimized topologies; GPU-to-GPU communication | **new: chapter 09** (summary) · background: 02-Kubernetes [19](../02-Kubernetes/19-large-scale-superpod-and-network-fabrics.md), 07-Nvidia [16](../07-Nvidia/16-nvlink-signaling-and-nvswitch-silicon-generations.md)–[20](../07-Nvidia/20-nccl-collectives-and-nccl-tests-tuning.md) | reading |
| **Kubernetes Integration** | **5 %** | deploy the NVIDIA Network Operator for RDMA; verify it | **new: chapter 08** · background: 02-Kubernetes [17](../02-Kubernetes/17-nvidia-gpu-operator-and-network-operator.md), 01-Ansible [21](../01-Ansible/21-multus-and-secondary-rdma-networks.md) | **your cluster**: Network Operator + an RDMA test pod |

Two-thirds of the score is **Spectrum (Ethernet) and InfiniBand**, and the Ethernet half, Cumulus Linux, NVUE, EVPN, NetQ, WJH, is the part this repo has not covered yet. That is where the new chapters spend most of their time.

## 2. The three practice environments

```mermaid
flowchart LR
  subgraph AIR["NVIDIA DSX Air (cloud, free trial)"]
    SP["spine"] --- L1["leaf01"] & L2["leaf02"]
    L1 --- S1["server01"] & S2["server02"]
    L2 --- S3["server03"] & S4["server04"]
    NQ["NetQ"]
  end
  subgraph LAB["Your lab"]
    SEM["sema01 · Semaphore<br/>Ansible + NVUE"]
    SPK["dgx-spark-1<br/>ConnectX-7 · DOCA · perftest"]
    K8S["spark-root cluster<br/>Network Operator"]
  end
  SEM -->|"SSH to the Air sim"| L1
  SEM -->|"SSH"| SPK
  K8S --- SPK
  classDef gpu fill:#e8f5d0,stroke:#76b900,stroke-width:2px,color:#000
  classDef k8s fill:#dbe9ff,stroke:#1f6feb,stroke-width:2px,color:#000
  classDef ext fill:#f6f8fa,stroke:#57606a,color:#000
  class SP,L1,L2,NQ,S1,S2,S3,S4 ext
  class SEM,K8S k8s
  class SPK gpu
```

| Environment | Covers | Cost | Limits to know |
|---|---|---|---|
| **NVIDIA DSX Air** (formerly NVIDIA Air) | Cumulus Linux switches, NVUE, BGP unnumbered, VXLAN-EVPN, NetQ; ready-made leaf/spine topologies and guided workshops | free trial with compute-hour credits; sign in with an NVIDIA account | virtual switches have no Spectrum ASIC: PFC/ECN/adaptive routing are **configured** and **shown**, not **felt**; WJH and some `cl-resource-query` output are hardware-only. You learn the commands and read real output in the docs |
| **dgx-spark-1** | ConnectX-7: RDMA verbs, `ibstat`, `ibv_devinfo`, `perftest`, `mlxconfig`, `mlnx_qos` (PFC/ECN on the NIC), DOCA install | already yours | one Spark: RDMA tests run as loopback through the NIC; no InfiniBand switch, no UFM |
| **spark-root cluster** | NVIDIA Network Operator, NicClusterPolicy, RDMA shared device plugin, test pods | already yours | same NIC as above |

## 3. Plan: three weeks, about 1.5 hours a day

| Week | Chapters | Goal at the end of the week |
|---|---|---|
| 1 · Ethernet | 01 Cumulus & NVUE on DSX Air · 02 Spectrum-X RoCE: QoS, PFC, ECN, adaptive routing · 03 BGP-EVPN multi-tenancy | you can build a leaf/spine fabric with EVPN tenants in Air from an empty config, and explain every RoCE QoS knob |
| 2 · Operate | 04 NetQ, WJH, telemetry, `cl-resource-query` · 05 NVUE automation and Ansible from Semaphore · 08 Network Operator on your cluster | the same fabric built again by a playbook; a pod on your cluster passing an RDMA test |
| 3 · InfiniBand + exam | 06 InfiniBand: SM, HA, PKeys, QoS, AR, UFM · 07 Troubleshooting toolset · 09 AI factory design · 10 practice exams and timed lab scenarios | ≥ 85 % on the practice sets; two timed lab scenarios done inside the limit; exam booked |

Free NVIDIA Academy courses NVIDIA recommends alongside: **InfiniBand Essentials**, **InfiniBand Network Administration**, **Cumulus Linux Essentials**. Do InfiniBand Essentials in week 3 before chapter 06; it is the one domain you cannot touch with hardware here.

## 4. Chapters

| # | Chapter | Domain | Status |
|---|---|---|---|
| 01 | [Cumulus Linux & NVUE on DSX Air: the first fabric](01-cumulus-linux-and-nvue-on-dsx-air.md) | Spectrum 30 % · Automation 10 % | ready |
| 02 | [Spectrum-X for RoCE: QoS, PFC, ECN, adaptive routing](02-spectrum-x-roce-qos-pfc-ecn-adaptive-routing.md) (+ DOCA and host QoS on the Spark) | Spectrum 30 % | ready |
| 03 | [BGP-EVPN multi-tenancy: VXLAN, VRFs, symmetric routing](03-bgp-evpn-multi-tenancy.md) | Spectrum 30 % | ready |
| 04 | [Seeing the fabric: counters, WJH, telemetry, `cl-resource-query`, NetQ](04-netq-wjh-telemetry-and-resource-checks.md) | Spectrum 30 % · Troubleshooting 20 % | ready |
| 05 | Automation: NVUE config files, templates, Ansible from Semaphore | Automation 10 % | planned |
| 06 | InfiniBand: subnet manager & HA, PKeys, QoS/SL-VL, adaptive routing, UFM | InfiniBand 30 % | planned |
| 07 | The troubleshooting toolset, by symptom | Troubleshooting 20 % | planned |
| 08 | NVIDIA Network Operator: RDMA in Kubernetes, verified | Kubernetes 5 % | planned |
| 09 | AI factory network design: rail-optimized fabrics, GPU-to-GPU paths | Design 5 % | planned |
| 10 | Practice: question bank by domain, timed lab scenarios, exam-day checklist | all | planned |

Each chapter follows the house format: why it matters, a diagram, the exact commands (🟦 **Run** / 🟩 **Expected**), a "what each command does" table, troubleshooting, and a short self-check quiz mapped to the blueprint line it covers.

## 5. Sources

- [NCP-AIN certification page](https://www.nvidia.com/en-us/learn/certification/ai-networking-professional/) (format, price, blueprint)
- [NCP-AIN study guide (PDF)](https://dam-cdn.nvd.orangelogic.com/AssetLink/32ljugfxg1hs1sd42371npw1xmcuo1yo.pdf) (objectives and reading list per domain)
- [NVIDIA DSX Air](https://dsx-air.nvidia.com/login) (free trial sign-up)
- [Cumulus Linux in a virtual environment](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-512/Cumulus-Linux-in-a-Virtual-Environment) (which features a virtual switch supports)
