# DGX Spark Documentation

Welcome to the **DGX Spark** project documentation.

## Project Structure

```text
technical-depth/
├── 00-Arch-roadmap-tools/     # Architecture roadmap & tooling notes
├── 01-Ansible/                # [01] Ansible, Semaphore & Vault on the DGX Spark (Steps 01–30) + lab/
├── 02-Kubernetes/             # [02] Kubernetes root cluster + vClusters & AI infrastructure (Steps 01–28) + lab/
├── 03-DeepSeek/               # [03] DeepSeek on DGX Spark (19 chapters) + lab/
├── 04-Qwen/                   # [04] Qwen on DGX Spark (14 chapters) + lab/
├── 05-NeMo/                   # [05] NVIDIA NeMo & Nemotron Ecosystem Mastery (25 Volumes)
├── 06-Gemma/                  # [06] Google Gemma & JAX/XLA MaxText Mastery (25 Volumes)
├── 07-Nvidia/                 # [07] NVIDIA Hardware, Silicon Interlinks & Low-Level Systems (30 Volumes)
├── 08-Storage/                # [08] Storage & High-Performance Data Fabric for AI (25 Volumes)
├── 09-NCP-AIN/                # [09] NCP-AIN exam prep: NVIDIA AI Networking (study plan, DSX Air + Spark labs)
├── 20-C#-GO-RUST/             # Systems-language curriculum (C#, Go, Rust)
├── 99-Lab-Maintenance/        # Maintenance log for the DGX Spark lab (one page per session)
├── nvidia/                    # NVIDIA reference notes
└── README.md                  # Master documentation entrypoint
```

**Certification prep:** the NVIDIA AI Networking (NCP-AIN) study plan, mapped to the exam blueprint and to this repo, is in [**09-NCP-AIN/README.md**](09-NCP-AIN/README.md).

**Lab maintenance:** what was changed on the running lab, and the return check after a break, is in [**99-Lab-Maintenance/README.md**](99-Lab-Maintenance/README.md).

---

## 🚀 [02] NVIDIA AI Infrastructure & Kubernetes Mastery (Steps 01–28)

The module is indexed in [**02-Kubernetes/README.md**](02-Kubernetes/README.md); the build order is the [**step-by-step guide**](02-Kubernetes/00-kubernetes-step-by-step-guide.md).

### Part I: Control Plane & the Nested Lab
| Step | Guide | File |
| :--- | :--- | :--- |
| 01 | **Core Architecture & Pod Lifecycle** | [01-kubernetes-core-architecture.md](02-Kubernetes/01-kubernetes-core-architecture.md) |
| 02 | **etcd Deep Dive (Raft, MVCC, Quotas, Backup & Restore)** | [02-etcd-database-deep-dive.md](02-Kubernetes/02-etcd-database-deep-dive.md) |
| 03 | **kube-apiserver Internals (AuthN, RBAC, CEL Admission, APF, Audit)** | [03-kube-apiserver-internals.md](02-Kubernetes/03-kube-apiserver-internals.md) |
| 04 | **Nested Clusters: kubeadm Root + Two vClusters** | [04-nested-clusters-with-vcluster.md](02-Kubernetes/04-nested-clusters-with-vcluster.md) |
| 05 | **DGX Spark Datacenter Simulation (End-to-End Build & Gates)** | [05-dgx-spark-datacenter-simulation-lab.md](02-Kubernetes/05-dgx-spark-datacenter-simulation-lab.md) |

### Part II: Controllers & Scheduling
| Step | Guide | File |
| :--- | :--- | :--- |
| 06 | **Controllers (Reconciliation Loops, Informers, Your Own Controller)** | [06-kube-controller-manager-and-controllers.md](02-Kubernetes/06-kube-controller-manager-and-controllers.md) |
| 07 | **kube-scheduler & AI Batch Scheduling (Priorities, Kueue Gangs, DRA)** | [07-kube-scheduler-and-ai-batch-scheduling.md](02-Kubernetes/07-kube-scheduler-and-ai-batch-scheduling.md) |

### Part III: Networking
| Step | Guide | File |
| :--- | :--- | :--- |
| 08 | **Networking Deep Dive (CNI, Cilium VXLAN & eBPF, NetworkPolicy, RDMA)** | [08-kubernetes-networking-deep-dive.md](02-Kubernetes/08-kubernetes-networking-deep-dive.md) |
| 09 | **kube-proxy & ClusterIP (iptables, EndpointSlices, conntrack, Headless)** | [09-kube-proxy-and-cluster-ip-mechanics.md](02-Kubernetes/09-kube-proxy-and-cluster-ip-mechanics.md) |
| 10 | **CoreDNS & Service Discovery (the ndots:5 Tax)** | [10-coredns-and-service-discovery.md](02-Kubernetes/10-coredns-and-service-discovery.md) |
| 11 | **Ingress & Gateway API for LLM APIs (Streaming, Canaries, gRPC)** | [11-ingress-controllers-and-gateway-api.md](02-Kubernetes/11-ingress-controllers-and-gateway-api.md) |

### Part IV: Workloads, Storage & Tenancy
| Step | Guide | File |
| :--- | :--- | :--- |
| 12 | **Workload Controllers (StatefulSets, DaemonSets, Indexed Jobs, PDBs)** | [12-advanced-workload-controllers.md](02-Kubernetes/12-advanced-workload-controllers.md) |
| 13 | **Storage for AI (local-path on NVMe, Model Caches, fio, UMA)** | [13-storage-csi-and-high-performance-volumes.md](02-Kubernetes/13-storage-csi-and-high-performance-volumes.md) |
| 14 | **Multi-Tenancy (Two-Layer Quotas, QoS, cgroups v2, Unified Memory)** | [14-multi-tenancy-resource-quotas-and-cgroups.md](02-Kubernetes/14-multi-tenancy-resource-quotas-and-cgroups.md) |

### Part V: GPU Platform
| Step | Guide | File |
| :--- | :--- | :--- |
| 15 | **NVIDIA Hardware & Driver Stack (GB10, NVLink-C2C, CUDA Compatibility)** | [15-nvidia-hardware-and-driver-stack.md](02-Kubernetes/15-nvidia-hardware-and-driver-stack.md) |
| 16 | **Container Toolkit, CDI & GPU Sharing (Time-Slicing, MPS, no MIG)** | [16-nvidia-container-toolkit-and-gpu-virtualization.md](02-Kubernetes/16-nvidia-container-toolkit-and-gpu-virtualization.md) |
| 17 | **GPU Operator, Network Operator & GPU Observability** | [17-nvidia-gpu-operator-and-network-operator.md](02-Kubernetes/17-nvidia-gpu-operator-and-network-operator.md) |

### Part VI: Distributed Training & Fabrics
| Step | Guide | File |
| :--- | :--- | :--- |
| 18 | **Distributed Training & NCCL (torchrun, RoCE over CX-7, Hangs)** | [18-distributed-ai-training-and-nccl.md](02-Kubernetes/18-distributed-ai-training-and-nccl.md) |
| 19 | **From Two Sparks to a SuperPOD (Fabrics, Rails, RoCE vs InfiniBand)** | [19-large-scale-superpod-and-network-fabrics.md](02-Kubernetes/19-large-scale-superpod-and-network-fabrics.md) |

### Part VII: LLM Serving
| Step | Guide | File |
| :--- | :--- | :--- |
| 20 | **vLLM (KV-Cache Budgeting, Probes, Autoscaling, Load Testing)** | [20-vllm-high-throughput-llm-serving.md](02-Kubernetes/20-vllm-high-throughput-llm-serving.md) |
| 21 | **NVIDIA Triton Inference Server (Ensembles, Dynamic Batching)** | [21-nvidia-triton-inference-server.md](02-Kubernetes/21-nvidia-triton-inference-server.md) |
| 22 | **Inference Engines & KServe (SGLang, TensorRT-LLM, Ollama)** | [22-llm-inference-alternatives-and-kserve.md](02-Kubernetes/22-llm-inference-alternatives-and-kserve.md) |
| 23 | **Disaggregated Prefill & Decode (vLLM + NIXL)** | [23-disaggregated-prefill-and-decode-serving.md](02-Kubernetes/23-disaggregated-prefill-and-decode-serving.md) |

### Part VIII: Scale & Resilience
| Step | Guide | File |
| :--- | :--- | :--- |
| 24 | **Accelerators & Compilers (TPU, Trainium, Blackwell, torch.compile)** | [24-hyperscaler-silicon-and-compilers.md](02-Kubernetes/24-hyperscaler-silicon-and-compilers.md) |
| 25 | **Resilience at Scale (Failure Math, Async Checkpoints, SDC Canaries)** | [25-ultra-scale-cluster-resilience-and-fault-tolerance.md](02-Kubernetes/25-ultra-scale-cluster-resilience-and-fault-tolerance.md) |

### Part IX: Operations
| Step | Guide | File |
| :--- | :--- | :--- |
| 26 | **Cluster Diagnostics & Failure Playbook** | [26-cluster-diagnostics-and-failure-scenarios.md](02-Kubernetes/26-cluster-diagnostics-and-failure-scenarios.md) |
| 27 | **Hands-On Workbook (20 Challenges + 60-Minute Rebuild)** | [27-hands-on-practice-exercises-workbook.md](02-Kubernetes/27-hands-on-practice-exercises-workbook.md) |
| 28 | **Production MLOps (GitOps, CI, Promotion, Rollback)** | [28-production-mlops-and-gitops.md](02-Kubernetes/28-production-mlops-and-gitops.md) |

---

## 🧠 [03] DeepSeek on DGX Spark (19 chapters)

Start with [**03-DeepSeek/00-deepseek-step-by-step-guide.md**](03-DeepSeek/00-deepseek-step-by-step-guide.md); the module overview is [03-DeepSeek/README.md](03-DeepSeek/README.md). Runs on the root cluster built by 01-Ansible and 02-Kubernetes.

| Part | Chapters | Focus |
| :--- | :--- | :--- |
| I · Architecture | [01](03-DeepSeek/01-deepseek-architecture-mla-moe-mtp.md)–[04](03-DeepSeek/04-scaling-beyond-one-spark.md) | MLA, DeepSeekMoE, MTP, FP8 kernels, R1/GRPO, scaling beyond one Spark |
| II · Models on a Spark | [05](03-DeepSeek/05-model-catalog-and-memory-math.md) | Model catalog and memory math on GB10 |
| III · Serving | [06](03-DeepSeek/06-vllm-serving.md)–[09](03-DeepSeek/09-autoscaling-and-queueing.md) | vLLM, SGLang/llama.cpp/TensorRT-LLM, Kubernetes deployment, autoscaling and queueing |
| IV · Fine-tuning | [10](03-DeepSeek/10-lora-qlora-unsloth-and-llama-factory.md)–[11](03-DeepSeek/11-distributed-training-and-rl.md) | LoRA/QLoRA, Unsloth, LLaMA-Factory, FSDP, ZeRO-3, GRPO |
| V · Applications | [12](03-DeepSeek/12-open-webui-and-litellm-gateway.md)–[14](03-DeepSeek/14-tool-calling-and-agents.md) | Open WebUI, LiteLLM, RAG with Qdrant and BGE-M3, tool calling |
| VI · Operations | [15](03-DeepSeek/15-automation-secrets-and-day2.md)–[17](03-DeepSeek/17-troubleshooting-playbook.md) | Ansible + Semaphore, Vault, day-2, telemetry, troubleshooting |
| VII · Choosing models | [18](03-DeepSeek/18-choosing-models-deepseek-vs-others.md)–[19](03-DeepSeek/19-hands-on-workbook.md) | DeepSeek vs other model families, hands-on workbook |

---

## 🌐 [04] Qwen on DGX Spark (14 chapters)

Start with [**04-Qwen/00-qwen-step-by-step-guide.md**](04-Qwen/00-qwen-step-by-step-guide.md); the module overview is [04-Qwen/README.md](04-Qwen/README.md). Reuses the 03 application stack.

| Part | Chapters | Focus |
| :--- | :--- | :--- |
| I · Models | [01](04-Qwen/01-qwen-architecture-and-model-family.md)–[03](04-Qwen/03-vision-language-models.md) | Qwen architecture and family, Coder/Math/reasoning, vision-language |
| II · Serving | [04](04-Qwen/04-serving-qwen-with-vllm-and-sglang.md)–[06](04-Qwen/06-kubernetes-deployment-and-weight-caching.md) | vLLM and SGLang, quantization and local engines, Kubernetes deployment |
| III · Fine-tuning | [07](04-Qwen/07-ms-swift-and-sft.md)–[09](04-Qwen/09-synthetic-data-and-self-play.md) | ms-swift SFT, PEFT and alignment (DPO, SimPO, GRPO), synthetic data |
| IV · Applications | [10](04-Qwen/10-qwen-agent-and-function-calling.md)–[12](04-Qwen/12-open-webui-and-litellm.md) | Qwen-Agent and function calling, RAG, Open WebUI and LiteLLM |
| V · Operations | [13](04-Qwen/13-telemetry-and-troubleshooting.md)–[14](04-Qwen/14-hands-on-workbook.md) | Telemetry and troubleshooting, hands-on workbook |

---

## ⚡ [05] NVIDIA NeMo & Nemotron Ecosystem Mastery (25 Volumes)

The complete 25-volume curriculum is indexed in [**05-NeMo/README.md**](05-NeMo/README.md).

| # | Master Guide | File | Focus Area |
| :--- | :--- | :--- | :--- |
| 01 | **NeMo Ecosystem Master Specification** | [01-nemo-ecosystem-master-curriculum.md](05-NeMo/01-nemo-ecosystem-master-curriculum.md) | Complete 25-volume blueprint: Megatron-Core 3D Parallelism, NeMo Curator, SteerLM multi-attribute alignment, Colang 2.0 Guardrails, and Triton. |
| 02 | **Megatron-Core 3D Parallelism Deep Dive** | [02-megatron-core-3d-parallelism-deep-dive.md](05-NeMo/02-megatron-core-3d-parallelism-deep-dive.md) | Column/Row Tensor Parallelism, Sequence Parallelism, 1F1B pipelining, Distributed Optimizer. |
| 03 | **Transformer Engine & Native FP8 on Blackwell** | [03-transformer-engine-and-native-fp8-on-blackwell.md](05-NeMo/03-transformer-engine-and-native-fp8-on-blackwell.md) | Delayed scaling, amax history tracking, FP8 E4M3 vs E5M2, Blackwell Tensor Cores. |
| 04 | **Nemotron Family: 340B, 70B & Minitron** | [04-nemotron-model-family-340b-70b-and-minitron.md](05-NeMo/04-nemotron-model-family-340b-70b-and-minitron.md) | Base, Instruct, and Reward models, HelpSteer2 dataset, Minitron pruning. |
| 05 | **Minitron: Pruning & Distillation** | [05-minitron-structured-pruning-and-distillation.md](05-NeMo/05-minitron-structured-pruning-and-distillation.md) | Depth/width pruning via cosine redundancy, Taylor expansion, Knowledge Distillation (KD). |

---

## 🔬 [06] Google Gemma & JAX/XLA MaxText Mastery (25 Volumes)

The complete 25-volume curriculum is indexed in [**06-Gemma/README.md**](06-Gemma/README.md).

| # | Master Guide | File | Focus Area |
| :--- | :--- | :--- | :--- |
| 01 | **Gemma Ecosystem Master Specification** | [01-gemma-ecosystem-master-curriculum.md](06-Gemma/01-gemma-ecosystem-master-curriculum.md) | Complete 25-volume blueprint: Sliding Window Attention (SWA), Logit soft-capping, Gemini distillation, Google JAX/XLA MaxText, and gemma.cpp. |
| 02 | **Sliding Window Attention (SWA) Mechanics** | [02-sliding-window-attention-mechanics.md](06-Gemma/02-sliding-window-attention-mechanics.md) | Alternating 4k local sliding window and 8k global attention, 50% KV cache savings on even layers. |
| 03 | **Logit Soft-Capping: Math & Implementation** | [03-logit-soft-capping-math-and-implementation.md](06-Gemma/03-logit-soft-capping-math-and-implementation.md) | Double logit soft-capping (50.0 attention, 30.0 vocab), $\tanh$ analytical gradient, zero NaN loss. |
| 04 | **Gemini Ultra Knowledge Distillation** | [04-gemini-ultra-knowledge-distillation.md](06-Gemma/04-gemini-ultra-knowledge-distillation.md) | On-policy distillation, KL divergence vs cross-entropy, temperature invariance proof ($\tau^2$). |
| 05 | **Specialized Gemma Architectures** | [05-specialized-gemma-architectures.md](06-Gemma/05-specialized-gemma-architectures.md) | CodeGemma FIM (`<|fim_prefix|>`), PaliGemma 2 (`<loc0000>`), RecurrentGemma Griffin GLR ($O(1)$ memory). |
| 25 | **Hands-On Gemma Practice Workbook & Mastery Lab** | [25-hands-on-gemma-practice-workbook.md](06-Gemma/25-hands-on-gemma-practice-workbook.md) | 25 production capstone challenges with self-contained executable Python test harness and solutions. |

---

## ⚡ [07] NVIDIA Hardware, Silicon Interlinks & Low-Level Systems (30 Volumes)

The complete 30-volume curriculum is indexed in [**07-Nvidia/README.md**](07-Nvidia/README.md).

| # | Master Guide | File | Focus Area |
| :--- | :--- | :--- | :--- |
| 01 | **Silicon Packaging & NV-HBI Cross-Die Topology** | [01-silicon-fabrication-packaging-and-cross-die-interlinking.md](07-Nvidia/01-silicon-fabrication-packaging-and-cross-die-interlinking.md) | TSMC 4NP/3nm EUV, reticle limits, CoWoS-L packaging, silicon interposer bridges, and 10 TB/s cross-die NV-HBI. |
| 02 | **SM Microarchitecture, Warps & Tensor Cores** | [02-sm-microarchitecture-warp-schedulers-and-tensor-cores.md](07-Nvidia/02-sm-microarchitecture-warp-schedulers-and-tensor-cores.md) | 4 processing blocks/SM, warp schedulers, 64KB register files, 4th/5th Gen Tensor Cores, and DPX instructions. |
| 03 | **Memory Subsystem: TMA, Crossbar & HBM3e/HBM4** | [03-memory-subsystem-tma-cache-crossbars-and-hbm.md](07-Nvidia/03-memory-subsystem-tma-cache-crossbars-and-hbm.md) | TMA 1D–5D async pipelines, configurable SMem (228KB), 50MB L2 crossbar, and 5120-bit/8192-bit HBM subsystems. |
| 04 | **Micro-Precision Math & Transformer Engines** | [04-micro-precision-math-and-transformer-engines.md](07-Nvidia/04-micro-precision-math-and-transformer-engines.md) | NVFP4 (E2M1 micro-blocks), FP8 (E4M3/E5M2), dynamic format switching, delayed scaling amax history, and compute ceilings. |
| 05 | **Grace & Vera CPUs and NVLink-C2C Superchips** | [05-host-processors-and-nvlink-c2c-superchips.md](07-Nvidia/05-host-processors-and-nvlink-c2c-superchips.md) | Grace CPU (72 ARM Neoverse V2 cores, SVE2, SCF fabric), Vera CPU, and NVLink-C2C 900 GB/s cache-coherent unified physical memory space. |
| 06 | **Open GPU Kernel Drivers (nvidia.ko) & GSP** | [06-open-gpu-kernel-drivers-and-gsp-firmware.md](07-Nvidia/06-open-gpu-kernel-drivers-and-gsp-firmware.md) | `nvidia.ko`, `nvidia-modeset.ko`, IOCTL command buffers, and GSP RISC-V firmware execution loops. |
| 07 | **Unified Virtual Memory (UVM) & Page Faults** | [07-unified-virtual-memory-uvm-and-page-faults.md](07-Nvidia/07-unified-virtual-memory-uvm-and-page-faults.md) | `nvidia-uvm.ko`, hardware page fault engine, ATS/PASID PCIe coherency, and asynchronous prefetching. |
| 08 | **CUDA Driver API vs Runtime API Lifecycles** | [08-cuda-driver-api-vs-runtime-api-execution-lifecycles.md](07-Nvidia/08-cuda-driver-api-vs-runtime-api-execution-lifecycles.md) | `libcuda.so.1` vs `libcudart.so`, context management, `cuMem*` virtual memory APIs, and CDI container boundaries. |
| 09 | **Low-Level System Telemetry: nvidia-smi & NVML**| [09-low-level-system-telemetry-nvidia-smi-and-nvml.md](07-Nvidia/09-low-level-system-telemetry-nvidia-smi-and-nvml.md) | XML dumps, persistence daemon, power capping (`-pl`), clock locking (`-lgc`), and Python `pynvml` bindings. |
| 10 | **Hardware Slicing: MIG, vGPU & Multi-Tenancy** | [10-hardware-slicing-mig-vgpu-and-multi-tenancy.md](07-Nvidia/10-hardware-slicing-mig-vgpu-and-multi-tenancy.md) | Multi-Instance GPU (MIG) physical SM/L2 slicing, GPU/Compute Instances, vGPU on ESXi/KVM, and Run:ai scheduling. |
| 11 | **CUDA Toolchain: nvcc, PTX Virtual ISA & SASS** | [11-cuda-compilation-pipeline-nvcc-ptx-and-sass.md](07-Nvidia/11-cuda-compilation-pipeline-nvcc-ptx-and-sass.md) | Split compilation, PTX virtual intermediate representation, and SASS native machine code disassembly with `cuobjdump`. |
| 12 | **Memory Debugging with compute-sanitizer** | [12-dynamic-memory-debugging-with-compute-sanitizer.md](07-Nvidia/12-dynamic-memory-debugging-with-compute-sanitizer.md) | Dynamic binary instrumentation: `memcheck` (OOB), `racecheck` (RAW/WAR/WAW), `synccheck`, and `initcheck`. |
| 13 | **System-Wide Timeline Tracing with Nsight Systems**| [13-system-wide-timeline-tracing-with-nsight-systems.md](07-Nvidia/13-system-wide-timeline-tracing-with-nsight-systems.md) | Multi-threaded timeline tracing, catching GPU starvation bubbles, stream concurrency, CUDA Graphs, and NVTX. |
| 14 | **SM Microarchitectural Profiling with Nsight Compute** | [14-sm-microarchitectural-profiling-with-nsight-compute.md](07-Nvidia/14-sm-microarchitectural-profiling-with-nsight-compute.md) | Speed-of-Light roofline model, warp stall taxonomy (`stall_memory_throttle`, `stall_barrier`), and register pressure. |
| 15 | **High-Performance GEMM: CUTLASS 3.x & cuBLASLt**| [15-high-performance-gemm-engines-cutlass-and-cublaslt.md](07-Nvidia/15-high-performance-gemm-engines-cutlass-and-cublaslt.md) | Warp-specialized persistent producer-consumer GEMMs, TMA async pipelines, and fused SwiGLU/GELU epilogues. |
| 16 | **NVLink Signaling & NVSwitch Silicon Generations** | [16-nvlink-signaling-and-nvswitch-silicon-generations.md](07-Nvidia/16-nvlink-signaling-and-nvswitch-silicon-generations.md) | 112G/224G PAM4 SerDes, NVSwitch 3/4/6 crossbar routing, and SHARP in-network hardware reduction offload. |
| 17 | **NVSwitch Fabric Manager & Rack Topologies (NVL72)**| [17-nvswitch-fabric-manager-and-rack-topologies.md](07-Nvidia/17-nvswitch-fabric-manager-and-rack-topologies.md) | `nvidia-fabricmanager` daemon, HGX 8-GPU baseboard meshes, and GB200 NVL72 copper backplane spine. |
| 18 | **Scale-Out Networks: Quantum IB vs Spectrum-X** | [18-scale-out-networks-quantum-infiniband-vs-spectrum-x.md](07-Nvidia/18-scale-out-networks-quantum-infiniband-vs-spectrum-x.md) | Quantum-2/X800 credit-based flow control vs Spectrum-4/X800 RoCEv2 (Dynamic Packet Spraying, PFC, ECN, DCQCN). |
| 19 | **Direct Memory Pipelines: GPUDirect RDMA, Storage & P2P**| [19-direct-memory-pipelines-gpudirect-rdma-storage-p2p.md](07-Nvidia/19-direct-memory-pipelines-gpudirect-rdma-storage-p2p.md) | `nvidia-peermem.ko` driver translation, PCIe/NVLink P2P, and GPUDirect Storage (GDS) with `cuFile` bypass. |
| 20 | **NCCL Collectives & nccl-tests Tuning** | [20-nccl-collectives-and-nccl-tests-tuning.md](07-Nvidia/20-nccl-collectives-and-nccl-tests-tuning.md) | AllReduce/AllGather algorithms (Ring, Tree, NVLS), tuning environment flags, and multi-node benchmarking. |
| 21 | **DPUs & SmartNICs: BlueField-3/4 & DOCA SDK** | [21-dpus-and-smartnics-bluefield-and-doca-sdk.md](07-Nvidia/21-dpus-and-smartnics-bluefield-and-doca-sdk.md) | BlueField-3/4 hardware, DOCA Flow match-action acceleration, DOCA GPUNetIO, and virtual NVMe-oF SNAP. |
| 22 | **Datacenter Power (54V Busbars) & Liquid Cooling**| [22-datacenter-infrastructure-54v-busbars-and-liquid-cooling.md](07-Nvidia/22-datacenter-infrastructure-54v-busbars-and-liquid-cooling.md) | 415V 3-phase AC, 54V DC solid copper busbars, PoL VRMs, micro-throttling di/dt mitigation, DLC cold plates, and CDUs. |
| 23 | **Data Center GPU Manager (DCGM) & Monitoring** | [23-data-center-gpu-manager-dcgm-and-monitoring.md](07-Nvidia/23-data-center-gpu-manager-dcgm-and-monitoring.md) | Background `nv-hostengine` daemon, `dcgmi` client commands, policy alerts, and Prometheus `dcgm-exporter`. |
| 24 | **Hardware Diagnostics (NVVS) & XID Forensics** | [24-hardware-diagnostics-nvvs-and-kernel-xid-forensics.md](07-Nvidia/24-hardware-diagnostics-nvvs-and-kernel-xid-forensics.md) | NVVS diagnostic levels 1 to 4, forensic root cause triage for XID 31, 43, 45, 62, 79, and 92, and SDC memory scrubbing. |
| 25 | **Fabric Diagnostics & Cluster Recovery Playbook** | [25-fabric-diagnostics-and-cluster-recovery-playbook.md](07-Nvidia/25-fabric-diagnostics-and-cluster-recovery-playbook.md) | InfiniBand diagnostic toolkit (`ibstat`, `ibdiagnet -r`, `perfquery`), RoCE tools (`ethtool`, `mlnx_qos`), and node recovery runbooks. |
| 26 | **Inference Engines: TensorRT, TRT-LLM & RAPIDS** | [26-inference-engines-tensorrt-and-tensorrt-llm.md](07-Nvidia/26-inference-engines-tensorrt-and-tensorrt-llm.md) | TensorRT graph fusion, In-Flight Batching, PagedAttention, NVFP4 W4A4 micro-block scaling, and RAPIDS cuDF/cuGraph. |
| 27 | **Distributed Training: Megatron-Core 3D Parallelisms** | [27-distributed-training-megatron-core-and-parallelisms.md](07-Nvidia/27-distributed-training-megatron-core-and-parallelisms.md) | 5D Parallelism hierarchy (TP, PP 1F1B bubble mechanics, ZeRO-1/2/3, Ring Attention CP, MoE EP), and Selective Checkpointing. |
| 28 | **Serving Microservices: Triton Architecture & NIM** | [28-serving-microservices-triton-and-nvidia-nim.md](07-Nvidia/28-serving-microservices-triton-and-nvidia-nim.md) | Triton C++ multi-backend, Dynamic Batching priority queues (`max_queue_delay`), BLS, and NVIDIA NIM OCI container runtime. |
| 29 | **Cloud-Native Orchestration: GPU/Net Operators & BCM**| [29-cloud-native-orchestration-gpu-network-operators-and-bcm.md](07-Nvidia/29-cloud-native-orchestration-gpu-network-operators-and-bcm.md) | Kubernetes GPU Operator, CDI device injection, Network Operator (MOFED/Multus RDMA), and Base Command Manager bare-metal PXE. |
| 30 | **Advanced Fabric Management: UFM Cyber-AI & MST** | [30-advanced-fabric-management-ufm-cyber-ai-and-mst.md](07-Nvidia/30-advanced-fabric-management-ufm-cyber-ai-and-mst.md) | UFM Enterprise fat-tree routing, UFM Cyber-AI predictive optical cable degradation, MST `mstflint`/`mstconfig`, and RoCE DCQCN. |

---

## 💾 [08] Storage & High-Performance Data Fabric for AI (25 Volumes)

The complete 25-volume curriculum is indexed in [**08-Storage/README.md**](08-Storage/README.md).

### Part I: Low-Level Storage Architectures, NVMe-oF & Kernel Bypass
| # | Master Guide | File | Focus Area |
| :--- | :--- | :--- | :--- |
| 01 | **The Storage Wall & Ingestion Bandwidth Math** | [01-storage-wall-and-ingestion-bandwidth-math.md](08-Storage/01-storage-wall-and-ingestion-bandwidth-math.md) | Ingestion rooflines, multimodal $64\text{ GB/s}$ requirements, small-file poison, and dataloader worker starvation math. |
| 02 | **NVMe Internals, PCIe Gen5 & Flash Physics** | [02-nvme-internals-pcie-gen5-and-flash-physics.md](08-Storage/02-nvme-internals-pcie-gen5-and-flash-physics.md) | SQ/CQ paired queues, doorbell registers, SLC/TLC/QLC physics, Write Amplification Factor (WAF), and EDSFF E1.S/E3.S. |
| 03 | **NVMe-oF: RDMA vs. TCP Transport Mechanics** | [03-nvme-of-rdma-vs-tcp-transport-mechanics.md](08-Storage/03-nvme-of-rdma-vs-tcp-transport-mechanics.md) | Capsule commands, NVMe/RDMA vs NVMe/TCP, BDP queue depth formula, and SPDK polled-mode user-space drivers. |
| 04 | **GPUDirect Storage (GDS) & cuFile Architecture** | [04-gpudirect-storage-gds-and-cufile-architecture.md](08-Storage/04-gpudirect-storage-gds-and-cufile-architecture.md) | Direct DMA from NVMe to GPU HBM, `nvidia-fs.ko`, `libcufile.so`, C++ API, and `gdscheck` hardware verification. |
| 05 | **Linux VFS, Page Cache & Direct I/O Mechanics** | [05-linux-vfs-page-cache-and-direct-io-mechanics.md](08-Storage/05-linux-vfs-page-cache-and-direct-io-mechanics.md) | Page Cache double-buffering trap, dirty ratio flush stalls, `O_DIRECT` 4KB alignment, and high-performance `io_uring`. |

### Part II: Modern AI Parallel File Systems
| # | Master Guide | File | Focus Area |
| :--- | :--- | :--- | :--- |
| 06 | **WekaFS Architecture & Matrix Distributed Engine** | [06-wekafs-architecture-and-matrix-distributed-engine.md](08-Storage/06-wekafs-architecture-and-matrix-distributed-engine.md) | User-space microkernel, distributed hash table metadata, Snap-to-Object tiering, and native GPUDirect Storage. |
| 07 | **VAST Data Universal Storage & DASE Architecture** | [07-vast-data-universal-storage-and-dase-architecture.md](08-Storage/07-vast-data-universal-storage-and-dase-architecture.md) | Disaggregated Shared Everything (DASE), stateless C-nodes, D-node JBOFs, SCM write buffers, and similarity dedup. |
| 08 | **Lustre File System at Exascale (MDS, OSS, LNet)** | [08-lustre-file-system-at-exascale-mds-oss-and-lnet.md](08-Storage/08-lustre-file-system-at-exascale-mds-oss-and-lnet.md) | MDS/MDT metadata targets, OSS/OST object storage, `lfs setstripe` striping math, and LNet multi-rail RDMA. |
| 09 | **IBM Spectrum Scale (GPFS) & Network Shared Disks**| [09-ibm-spectrum-scale-gpfs-and-network-shared-disks.md](08-Storage/09-ibm-spectrum-scale-gpfs-and-network-shared-disks.md) | NSD block servers, token management byte-range locking, failure groups, and ILM policy-driven flash tiering. |
| 10 | **Comparative Benchmark: Weka vs VAST vs Lustre vs GPFS**| [10-comparative-benchmark-weka-vast-lustre-gpfs.md](08-Storage/10-comparative-benchmark-weka-vast-lustre-gpfs.md) | Definitive architectural comparison matrix, `ior`/`mdtest` performance ceilings, and Model Flops Utilization (MFU) penalties. |

### Part III: Distributed Object Storage & Cloud-Native Storage Fabrics
| # | Master Guide | File | Focus Area |
| :--- | :--- | :--- | :--- |
| 11 | **High-Performance Object Storage: MinIO & SIMD** | [11-high-performance-object-storage-minio-and-simd.md](08-Storage/11-high-performance-object-storage-minio-and-simd.md) | Zero-database metadata, Reed-Solomon $GF(2^8)$ AVX-512 SIMD erasure coding, and S3 multipart streaming. |
| 12 | **Ceph Distributed Storage: RADOS, BlueStore & CRUSH**| [12-ceph-distributed-storage-rados-bluestore-crush.md](08-Storage/12-ceph-distributed-storage-rados-bluestore-crush.md) | RADOS cluster architecture, CRUSH mathematical placement algorithm, and BlueStore raw block storage engine. |
| 13 | **Kubernetes Storage & Cloud-Native CSI for AI** | [13-kubernetes-cloud-native-storage-csi-for-ai.md](08-Storage/13-kubernetes-cloud-native-storage-csi-for-ai.md) | CSI gRPC lifecycle, RWO local NVMe vs RWX parallel filesystems, and `WaitForFirstConsumer` volume binding. |
| 14 | **Data Caching Engines: Alluxio, JuiceFS & GPU Cache**| [14-data-caching-alluxio-juicefs-and-gpu-cache.md](08-Storage/14-data-caching-alluxio-juicefs-and-gpu-cache.md) | Decoupled metadata engines (Redis/TiKV), NVMe chunk caching, effective bandwidth math, and KvikIO/DALI cache. |
| 15 | **Flash-Optimized Data Loaders: WebDataset & DALI** | [15-flash-optimized-data-loaders-webdataset-and-dali.md](08-Storage/15-flash-optimized-data-loaders-webdataset-and-dali.md) | Streaming `.tar` sharding, Megatron binary mmap (`.bin`/`.idx`), and NVIDIA DALI hardware GPU image/video decoding. |

### Part IV: Exascale Checkpointing & Fault Resilience
| # | Master Guide | File | Focus Area |
| :--- | :--- | :--- | :--- |
| 16 | **The Checkpointing Wall in Foundation Model Training**| [16-the-checkpointing-wall-in-foundation-model-training.md](08-Storage/16-the-checkpointing-wall-in-foundation-model-training.md) | Model state sizing ($16\Phi$ bytes), cluster MTBF scaling laws, and Young & Daly optimal checkpoint interval equations. |
| 17 | **Asynchronous & Non-Blocking Checkpointing Engines**| [17-asynchronous-and-non-blocking-checkpointing-engine.md](08-Storage/17-asynchronous-and-non-blocking-checkpointing-engine.md) | Dedicated CUDA side-streams, host pinned memory staging (<500ms barrier), and PyTorch DCP `async_save`. |
| 18 | **Distributed Checkpointing in TorchTitan & Megatron** | [18-torchtitan-and-megatron-distributed-checkpointing.md](08-Storage/18-torchtitan-and-megatron-distributed-checkpointing.md) | 3D/4D parallelism sharding, global `.metadata` manifests, and dynamic resharding across differing TP topologies. |
| 19 | **Storage Fault Tolerance & Automated Recovery** | [19-storage-fault-tolerance-and-automated-recovery.md](08-Storage/19-storage-fault-tolerance-and-automated-recovery.md) | Exascale bit-rot physics, SIMD $xxHash64$ integrity, `renameat2` atomic two-phase commit, and self-healing rollbacks. |
| 20 | **Disaster Recovery, CoW Snapshots & Multi-Region Sync**| [20-disaster-recovery-snapshots-and-multi-region-sync.md](08-Storage/20-disaster-recovery-snapshots-and-multi-region-sync.md) | Redirect-on-Write (RoW) metadata snapshots, sustained WAN replication bandwidth math, and immutable WORM locks. |

### Part V: Production SRE, Performance Tuning & Forensics
| # | Master Guide | File | Focus Area |
| :--- | :--- | :--- | :--- |
| 21 | **Storage Benchmarking Masterclass: fio, IOR & mdtest**| [21-storage-benchmarking-masterclass-fio-ior-mdtest.md](08-Storage/21-storage-benchmarking-masterclass-fio-ior-mdtest.md) | Little's Law queue depth scaling, MPI-IO clustered streaming (FPP vs SSF), and extreme metadata stress profiling. |
| 22 | **Storage Network Tuning: RoCEv2, PFC, ECN & MTU 9000** | [22-storage-network-tuning-rocev2-pfc-ecn-jumbo-frames.md](08-Storage/22-storage-network-tuning-rocev2-pfc-ecn-jumbo-frames.md) | Lossless Ethernet fabrics, PFC headroom buffer sizing, DCQCN congestion loop, and MTU 9000 jumbo frames. |
| 23 | **Production Storage Telemetry: Prometheus & eBPF** | [23-production-storage-telemetry-prometheus-and-ebpf.md](08-Storage/23-production-storage-telemetry-prometheus-and-ebpf.md) | The Tail-at-Scale Law in AI training, microsecond eBPF kernel block tracing (`biolatency`), and straggler detection. |
| 24 | **Storage Forensics: Drive Flaps, Bit-Rot & Split-Brain**| [24-storage-forensics-drive-flaps-bit-rot-split-brain.md](08-Storage/24-storage-forensics-drive-flaps-bit-rot-split-brain.md) | PCIe Gen5 to Gen1 link flapping ($252\times$ collapse), NVMe SMART forensics, and kernel D-state hung task call traces. |
| 25 | **Hands-On Storage Mastery Lab & Test Harness** | [25-hands-on-storage-mastery-lab-and-test-harness.md](08-Storage/25-hands-on-storage-mastery-lab-and-test-harness.md) | Capstone verification lab, architecture synthesis, and automated 25-challenge Python test harness guide. |

### 🛠️ Storage Verification & Diagnostic Tooling
- **Automated Verification Harness:** `08-Storage/storage_systems_mastery_harness.py` (25/25 challenges passing, 100% mathematical & architectural validation).
- **Production Straggler Detector:** `08-Storage/storage_straggler_detector.py` (Real-time detection of slow drives, PCIe flaps, hung D-states, and dirty page thrashing).

---

## 📚 [01] Ansible & Configuration Management

One numbered path, Step 00 → Step 30: start with the [**step-by-step guide**](01-Ansible/00-ansible-step-by-step-guide.md); the module overview is [**01-Ansible/README.md**](01-Ansible/README.md).

| Part | Steps | Starts with |
| :--- | :--- | :--- |
| I — Management plane & Ansible foundations | 01–09 | [Step 01 · Management plane: Semaphore UI + Vault](01-Ansible/01-management-plane-semaphore-and-vault.md) |
| II — Node provisioning | 10–12 | [Step 10 · NVIDIA driver stack](01-Ansible/10-nvidia-driver-stack-and-fabric-manager.md) |
| III — Fabric & storage | 13–16 | [Step 13 · ConnectX-7 fabric](01-Ansible/13-connectx7-fabric-and-opensm.md) |
| IV — Secrets & platforms | 17–24 | [Step 17 · Vault server](01-Ansible/17-vault-server-deep-dive.md) |
| V — Production operations | 25–30 | [Step 25 · Testing & CI](01-Ansible/25-testing-linting-and-ci.md) |

## 🗺️ Roadmaps & Quick References

- [Ansible Step-by-Step Beginner's Guide](01-Ansible/00-ansible-step-by-step-guide.md)
- [Ansible, Tower & HashiCorp Vault learning roadmap](01-Ansible/README.md#learning-roadmap)

## 🔧 Project Files

- [Ansible lab: layout & quick start](01-Ansible/lab/README.md)
- [Inventory](01-Ansible/lab/inventory/hosts.yml)
- [Ansible config](01-Ansible/lab/ansible.cfg)
- [GPU telemetry playbook](01-Ansible/lab/playbooks/12.1-telemetry.yml)
- [Validation (health) playbook](01-Ansible/lab/playbooks/30.1-validate.yml)
