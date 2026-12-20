# Narration for 02-Kubernetes Chapter 05. One list entry per caption/sentence.
SCENES = [
 ("title", [
  "Kubernetes, step by step, on a DGX Spark. Chapter five: the datacenter simulation lab.",
  "This is the whole build in one place: a root cluster, two vClusters, a serving tier, a batch tier and observability, with a gate after every layer.",
 ]),
 ("idea", [
  "The goal isn't scale. It's the same shape and the same failure modes as a production GPU platform, small enough to break and rebuild in an afternoon.",
  "Think of a flight simulator: the cockpit, the checklists and the failures are real. Only the sky is pretend.",
  "Every datacenter idea has a stand-in here. The platform cluster is the kubeadm root, the team clusters are vClusters, and the production and batch tiers are the LLM stack.",
 ]),
 ("whole", [
  "Here is the whole picture.",
  "Outside the Spark sit sema01, which runs every playbook through Semaphore, and vault01, which signs short-lived SSH certificates.",
  "On the Spark, the root cluster holds the control plane, the platform tier, and the LLM stack behind Traefik on .115.",
  "Beside it, the vClusters dev-lab and dev-llms run with hard budgets, and their syncers talk to the root API.",
  "And everything is shaped so a second Spark can join later without rework.",
 ]),
 ("build", [
  "Follow one build, from start to finish.",
  "From your MacBook you run template 19.1 in Semaphore. Semaphore gets a fifteen-minute SSH certificate from vault01, and runs kubeadm init on the Spark.",
  "Helm installs Cilium and MetalLB, and Semaphore writes a kubeconfig with the context spark-root.",
  "Templates 20.1 and 20.2 add the GPU Operator and both vClusters, and merge their contexts into the same kubeconfig.",
  "fetch-kubeconfig brings the three contexts to your MacBook. From there on, everything is kubectl.",
 ]),
 ("capacity", [
  "Now the capacity plan for one Spark: 20 CPUs, about 121.7 GiB of unified memory, and 15 GPU time-slices.",
  "The kubelet reserves 3 CPUs and 12 GiB. The platform takes 3 CPUs, about 11.7 GiB and 2 slices. Each vCluster gets 2 CPUs, 4 GiB and 2 slices.",
  "The LLM stack gets the rest: 10 CPUs, 9 slices, and about 90 GiB of memory, shared by serving and batch.",
  "CPU and slices are split exactly. Only memory is shared, and request equals limit, so a pod that doesn't fit waits Pending instead of squeezing a running model.",
 ]),
 ("gates", [
  "The build has ten layers, and each one ends with a gate: a command that must pass before you continue.",
  "Toolchain, root, control plane, platform and vClusters, tenancy, workloads, GPU, serving, batch, and operations.",
  "When a gate fails, stop and fix it. Later layers hide earlier faults.",
 ]),
 ("labintro", [
  "Now the lab: ten layers in nine steps, medium risk. Four to six hours the first time, about forty-five minutes once practised.",
  "Everything is rebuildable, and almost everything runs from your MacBook. Only preflight and the etcd drill run on the Spark.",
 ]),
 ("t0", [
  "Task zero: the toolchain. run-local-checks lints and validates every manifest, checks the budgets and tests the mock LLM. No Spark needed.",
  "It stops at the first failing step. The gate is the last line: all local checks passed.",
 ]),
 ("t1", [
  "Task one: the root cluster. Run 19.1 Kubernetes and 20.1 GPU Operator in Semaphore, then fetch the kubeconfig.",
  "On the Spark, preflight must show 15 allocatable GPU slices, no control-plane taint, and zero failed.",
 ]),
 ("t2", [
  "Task two: harden the control plane. Rewrite every Secret, so each one is stored with the current encryption key.",
  "Then, on the Spark, the etcd drill shows one leader with no alarms and takes a snapshot, and the timer takes one every six hours.",
 ]),
 ("t3", [
  "Task three: the platform. install-addons all puts seven add-ons on the root, one after the other, storage first.",
  "The gate: every root pod Running, both vClusters showing their budgets, and only the two RuntimeClass lines failing for now.",
 ]),
 ("t45", [
  "Tasks four and five: tenancy, policies and workloads. apply-lab goes root first, then dev-lab, then dev-llms.",
  "verify must show serving-budget at 8, 90 and 6, batch and spark-cq at 2, 12 and 3, and every admission line passing.",
 ]),
 ("t6", [
  "Task six: the GPU. verify gpu runs a smoke pod inside dev-lab, which prints NVIDIA GB10.",
  "Then gemm-solo multiplies big bfloat16 matrices on one slice. Record its TFLOPS. Chapter sixteen compares against it.",
 ]),
 ("t7", [
  "Task seven: serving. A prefetch Job downloads a small Qwen model into the shared model cache.",
  "Then vLLM rolls out, and verify checks streaming through Traefik on .115, and one real chat completion.",
 ]),
 ("t8", [
  "Task eight: batch. The gang test checks that Kueue admits one gang whole and holds the other whole, with no partial start.",
  "Then a two-rank DDP job runs an all-reduce sweep with gloo, and ends with correctness OK.",
 ]),
 ("t9", [
  "Task nine: operations. Apply the observability objects, and verify that Prometheus has its targets.",
  "Make a diagnostic bundle before you need one, list the break-fix drills, and do at least three.",
 ]),
 ("end", [
  "If a vCluster is never Ready, storage wasn't installed first. vLLM Pending with insufficient memory means the shared pool is full. A hanging DDP job means Kueue isn't on the root.",
  "That's chapter five. Next, chapter six opens the kube-controller-manager, and the control loops that keep all of this reconciled.",
 ]),
]

SAY = [
 ("kubectl", "cube control"), ("kubelet", "cube-let"), ("kubeadm", "cube admin"), ("kubeconfig", "cube config"), ("etcd", "et-see-dee"),
 ("kube-controller-manager", "cube controller manager"),
 ("sema01", "sema oh one"), ("vault01", "vault oh one"), (".115", " dot one fifteen"),
 ("121.7 GiB", "a hundred and twenty-one point seven gibibytes"), ("11.7 GiB", "eleven point seven gibibytes"), ("90 GiB", "ninety gibibytes"),
 ("12 GiB", "twelve gibibytes"), ("4 GiB", "four gibibytes"),
 ("19.1", "nineteen point one"), ("20.1", "twenty point one"), ("20.2", "twenty point two"),
 ("bfloat16", "B-float sixteen"), ("TFLOPS", "teraflops"), ("Qwen", "Kwen"), ("Kueue", "queue"), ("spark-cq", "spark C.Q."),
 ("gemm-solo", "gem solo"), ("Traefik", "traffic"),
]

def spoken(s):
    for a, b in SAY:
        s = s.replace(a, b)
    return s.replace("\u201c", "").replace("\u201d", "")
