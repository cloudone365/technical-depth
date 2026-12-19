# Narration for 02-Kubernetes Chapter 04. One list entry per caption/sentence.
SCENES = [
 ("title", [
  "Kubernetes, step by step, on a DGX Spark. Chapter four: nested clusters with vCluster.",
  "In an hour you'll build the lab's shape: a kubeadm root that owns the hardware and runs the LLM stack, and two small virtual clusters inside it, dev-lab and dev-llms.",
 ]),
 ("idea", [
  "One Spark can only be one node. But a datacenter has several clusters, each owned by a team, upgraded on its own schedule, and broken without breaking the others.",
  "Think of an apartment building: shared plumbing and power, but every flat has its own front door and its own keys. And the landlord decides how much each flat may use.",
  "Namespaces can't give a team its own CRDs, operators, or a control plane to break. A vCluster can. Real nodes and drains stay at the root.",
 ]),
 ("layers", [
  "The root is upstream Kubernetes, built with kubeadm v1.36: static pods, an etcd you snapshot, and kubeadm upgrade.",
  "Inside, each vCluster v0.37 runs a full API server and controller-manager in one pod, with its data in SQLite on a 5 GiB PVC.",
  "vCluster removed K3s support in v0.33, so this is Kubernetes in Kubernetes: kubeadm outside, vCluster's standard distro inside.",
 ]),
 ("whole", [
  "Here is the whole picture.",
  "Your MacBook holds one kubeconfig with three contexts: spark-root on port 6443, dev-lab on .111, and dev-llms on .112.",
  "The root's control plane runs as static pods, next to the platform: Cilium, MetalLB, the GPU Operator and Prometheus.",
  "The LLM stack lives in ordinary root namespaces, llm-serving and batch, sharing one memory pool of about 90 GiB.",
  "Each vCluster is just a root namespace. Its API server and every tenant pod are real pods there, counted against that namespace's quota and placed by the root scheduler.",
 ]),
 ("llmroot", [
  "Why do the models run on the root? Four reasons.",
  "They get all the memory headroom, with no second control plane on top. Their names are never translated. There's only one quota layer. And serving models is the Spark's main job.",
  "The trade-off: the LLM stack is isolated by namespaces on a shared API server. A mistake with cluster-wide rights on the root can reach the models.",
 ]),
 ("budgets", [
  "Every budget must fit inside what the kubelet leaves: 17 CPUs, about 109.7 GiB, and 15 GPU time-slices.",
  "Each vCluster gets 2 CPUs, 4 GiB and 2 slices. The platform takes 3 CPUs, about 11.7 GiB and 2 slices.",
  "llm-serving gets 8 CPUs and 6 slices, batch 2 and 3. Both draw on the same memory pool, and request equals limit, so the scheduler stops them overcommitting it.",
  "Memory is never overcommitted: on unified memory, a promise the box can't keep ends with the OOM killer.",
 ]),
 ("sync", [
  "What crosses the boundary?",
  "Pods, Services, PVCs, ConfigMaps, Secrets, NetworkPolicies, PriorityClasses and PodDisruptionBudgets go down to the root.",
  "Nodes, StorageClasses and metrics come up from the root. Deployments, Jobs, CRDs and RBAC stay inside.",
  "On the root, a pod gets a longer name: its name, x, its namespace, x, the vCluster. Scripts find it through the annotations, not by building the name.",
 ]),
 ("flow", [
  "Follow one Deployment applied to dev-llms.",
  "dev-llms' own admission checks it, and its controllers create a Pending pod.",
  "The syncer creates the host copy in vc-dev-llms, and the root's admission checks the vCluster budget.",
  "The root scheduler binds it, the kubelet starts it with one GPU slice, and the syncer copies the Running status back.",
  "If the budget is spent, the root refuses the pod right there. It stays Pending inside the vCluster with no scheduler events at all. That's the symptom to recognise.",
 ]),
 ("labintro", [
  "Now the lab: seven tasks, low risk. A vCluster can be deleted and recreated in a minute.",
  "Almost everything runs from your MacBook. Only the backup's tar step runs on the Spark.",
 ]),
 ("t1", [
  "Task one: build it. Fetch the kubeconfig from sema01, then install storage, metrics-server, Prometheus, and the vClusters.",
  "Storage goes first, because each vCluster keeps its SQLite database on a local-nvme PVC.",
  "You get three contexts. verify passes everything except two RuntimeClass lines, which clear after apply-lab in chapter five.",
 ]),
 ("t2", [
  "Task two: look around. The root has one node, and dev-lab sees the same dgx-spark-1, labelled gb10.",
  "Inside dev-lab the node shows 15 slices, although dev-lab may only use 2. Nodes are synced as they are; budgets are enforced by quota.",
  "At the root, dev-lab-0 is the whole vCluster control plane, and no tenant namespace exists there.",
 ]),
 ("t3", [
  "Task three: follow one pod through both clusters. Apply the platform and the networking manifests in dev-lab.",
  "Each pod in lab-tools appears at the root under its longer name, with the same IP.",
  "And the echo Service has the same ClusterIP on both sides. The network is the root's; only the names and the API differ.",
 ]),
 ("t4", [
  "Task four: spend a budget. Break-fix two asks for six pods with one GPU slice each.",
  "Two run, four stay Pending. Their events show exceeded quota on vcluster-budget, and no FailedScheduling: the root scheduler never saw them.",
  "The root quota reads two of two. Reset the drill when you're done.",
 ]),
 ("t5", [
  "Task five: resize dev-llms. Take one slice from serving-budget, and give it to dev-llms' vcluster-budget.",
  "No reinstall, no restart. The patch is temporary; a permanent change goes into the files and must pass budget_check.",
 ]),
 ("t6", [
  "Task six is an exercise: add a third vCluster called train, on .113, paid for by lowering serving-budget.",
  "Helm installs it, the merge script adds a train context, and budget_check must pass with the new row. Until it does, fix whatever it reports.",
 ]),
 ("t7", [
  "Task seven: back up dev-lab. Scale its control plane to zero, tar the PVC folder on the Spark, and scale it back.",
  "An etcd snapshot doesn't contain a vCluster's objects. They live in SQLite, on its PVC.",
 ]),
 ("end", [
  "Pending with no scheduler events means the vCluster budget is spent. If dev-lab times out, check dev-lab-0 and MetalLB's .111. An x509 error means the IP is missing from extraSANs.",
  "That's chapter four. Next, chapter five builds the whole datacenter simulation lab, layer by layer, with a gate after each one.",
 ]),
]

SAY = [
 ("kubectl", "cube control"), ("kubelet", "cube-let"), ("kubeadm", "cube admin"), ("kubeconfig", "cube config"), ("etcd", "et-see-dee"),
 ("v1.36", "version one point thirty-six"), ("v0.37", "version zero point thirty-seven"), ("v0.33", "version zero point thirty-three"),
 ("K3s", "K threes"), ("OOM", "O.O.M."), ("x509", "X five oh nine"), ("extraSANs", "extra SANs"), ("sema01", "sema oh one"),
 (".111", " dot one eleven"), (".112", " dot one twelve"), (".113", " dot one thirteen"), ("6443", "sixty-four forty-three"),
 ("109.7 GiB", "a hundred and nine point seven gibibytes"), ("11.7 GiB", "eleven point seven gibibytes"), ("90 GiB", "ninety gibibytes"),
 ("5 GiB", "five gibibyte"), ("4 GiB", "four gibibytes"), ("budget_check", "budget check"), ("gb10", "GB10"),
]

def spoken(s):
    for a, b in SAY:
        s = s.replace(a, b)
    return s.replace("\u201c", "").replace("\u201d", "")
