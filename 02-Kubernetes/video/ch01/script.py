# Narration for 02-Kubernetes Chapter 01. One list entry per caption/sentence.
SCENES = [
 ("title", [
  "Kubernetes, step by step, on a DGX Spark. Chapter one: core architecture and the pod lifecycle.",
  "In seventy-five minutes you'll read the control plane on your Spark, then follow one kubectl apply from your MacBook to a container running on the GB10 GPU.",
 ]),
 ("loops", [
  "Start with one idea. Kubernetes is a set of control loops that share one database.",
  "Every component watches the API server, compares the desired state, the spec, with what it sees, the status, and acts on the difference.",
  "Think of a thermostat: you set the temperature, it measures the room, and it switches the heat on or off until the two match.",
  "Almost every failure you'll debug later is one of these loops getting stuck. So the first skill is knowing which loop owns which step, and where it leaves evidence.",
 ]),
 ("spark", [
  "Your lab differs from a textbook cluster in five ways.",
  "One node is both control plane and worker, so a runaway pod competes with etcd for CPU and memory.",
  "The control plane runs as static pods that the kubelet starts from files on disk.",
  "There are three API servers: the root cluster, plus the dev-lab and dev-llms vClusters running as pods inside it.",
  "CPU and GPU share one pool of 128 GB of unified memory.",
  "And the Grace CPU is ARM, so every image needs an ARM64 build. \u201cexec format error\u201d means you pulled an x86 image.",
 ]),
 ("arch", [
  "Here is the whole picture.",
  "On your MacBook, kubectl talks over HTTPS to the root API server on port 6443.",
  "The API server is the only component that talks to etcd, the database.",
  "The scheduler and the controller-manager are clients of the API server. They use watches, long-lived streams, not polling.",
  "The kubelet watches for pods assigned to this node and asks containerd to run them.",
  "containerd hands off to the NVIDIA runtime, which injects the GPU devices and libraries, and runc starts the process.",
  "The vClusters are clients too: their syncers create pods through the root API, like any controller.",
 ]),
 ("three", [
  "So you have three API servers, but only one scheduler that places pods on the GB10: the root's.",
  "The root stores in etcd and runs the LLM stack. dev-lab and dev-llms store in SQLite and hand their pods down to the root.",
 ]),
 ("alloc", [
  "Not all memory is yours to schedule.",
  "The kernel reports about 121.7 GiB. The kubelet reserves 6 for the operating system, 2 for itself and containerd, and starts evicting pods below 4.",
  "That leaves about 109.7 GiB allocatable, and on a Spark that number is shared by CPU and GPU together.",
 ]),
 ("life", [
  "Now follow one pod.",
  "You apply gpu-smoke to dev-lab. Its API server checks who you are, what you may do, and the tenant quota, then saves it and replies Created.",
  "The syncer copies the pod to the root under a longer name, and the root API server writes it to etcd.",
  "The scheduler sees a pod with no node, picks dgx-spark-1, and posts a binding.",
  "The kubelet sees a pod bound to it, and the device plugin hands it one GPU time-slice.",
  "containerd starts a pause container that owns the network, pulls the ARM64 image, and starts the container.",
  "The NVIDIA hook injects the GPU, nvidia-smi runs, the kubelet reports Succeeded, and the syncer copies the status back to dev-lab.",
 ]),
 ("labintro", [
  "Now the lab: seven tasks, all read-only apart from one test pod.",
  "Watch the label on each terminal: some commands run on the Spark, others on your MacBook.",
 ]),
 ("t1", [
  "Task one. On the Spark, run the preflight script.",
  "Every check should pass. The dotted lines about dev-lab, dev-llms and helm are only information: those live on your MacBook.",
 ]),
 ("t2", [
  "Task two. The control plane is four YAML files in the manifests folder.",
  "Each port has one owner: 6443 the API server, 2379 etcd, 10250 the kubelet.",
  "Delete one mirror pod and it comes straight back. The kubelet owns static pods, not the API server.",
 ]),
 ("t3", [
  "Task three, from your MacBook: ask the API server how healthy it is.",
  "You want readyz check passed, two leader leases held by dgx-spark-1, and ok from dev-lab.",
 ]),
 ("t4", [
  "Task four: watch a pod walk through its lifecycle. Apply the platform, the tenancy, and then the gpu-smoke pod.",
  "On the root, the events run Scheduled, Pulling, Pulled, Created, Started: the same order as the diagram.",
  "The log shows the GB10. Memory reads N/A, which is correct: a unified-memory GPU has no separate framebuffer.",
 ]),
 ("t56", [
  "Tasks five and six, back on the Spark, one layer down. crictl shows one sandbox and one container, under the root name only.",
  "The container's environment holds NVIDIA_VISIBLE_DEVICES, set by the device plugin because the pod asked for one GPU.",
 ]),
 ("t7", [
  "Task seven: read who wrote each copy. In dev-lab, it's kubectl and the syncer.",
  "On the root, only the syncer and the kubelet. The tenant never wrote to the root at all.",
 ]),
 ("end", [
  "If gpu-smoke says unchanged, delete the old one first. If it stays Pending, dev-lab's two GPU slices are in use.",
  "That's chapter one. Next, chapter two opens etcd and reads the raw key for this same pod.",
 ]),
]

SAY = [
 ("gpu-smoke", "GPU smoke"), ("kubectl", "cube control"), ("kubelet", "cube-let"),
 ("containerd", "container-D"), ("crictl", "C.R.I. control"), ("etcd", "et-see-dee"),
 ("nvidia-smi", "NVIDIA S.M.I."), ("NVIDIA_VISIBLE_DEVICES", "NVIDIA visible devices"), ("N/A", "N.A."),
 ("readyz", "ready-zee"), ("runc", "run-C"),
 ("6443", "sixty-four forty-three"), ("2379", "twenty-three seventy-nine"), ("10250", "ten two fifty"),
 ("121.7 GiB", "a hundred and twenty-one point seven gibibytes"), ("109.7 GiB", "a hundred and nine point seven gibibytes"),
 ("128 GB", "a hundred and twenty-eight gigabytes"),
]

def spoken(s):
    for a, b in SAY:
        s = s.replace(a, b)
    return s.replace("\u201c", "").replace("\u201d", "")
