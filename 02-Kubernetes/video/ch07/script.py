# Narration for 02-Kubernetes Chapter 07. One list entry per caption/sentence.
SCENES = [
 ("title", [
  "Kubernetes, step by step, on a DGX Spark. Chapter seven: the kube-scheduler, and AI batch scheduling.",
  "In ninety minutes you'll build a priority ladder that lets serving preempt experiments, reproduce a partial-gang deadlock, and fix it with Kueue.",
 ]),
 ("idea", [
  "One GB10 split into 15 time-slices is a small, contended resource, shared by the platform, the LLM stack and two vClusters.",
  "The default scheduler places pods one at a time, first come, first served. That's wrong for AI: serving must beat a notebook, and a two-rank job that gets one slice holds it forever.",
  "Think of a restaurant. A party of four is seated only when a whole table is free. Seating them one chair at a time just blocks chairs nobody can use.",
  "And one fact shapes this chapter: only the root runs a scheduler. The vClusters have API servers and controller-managers, but no scheduler.",
 ]),
 ("hld", [
  "So there are three gates, and each one answers a different question.",
  "Kueue decides when a workload may start: its own quota, fairness, and the whole gang at once.",
  "A ResourceQuota decides whether a pod may exist: batch-budget and serving-budget on the root, vcluster-budget for synced pods.",
  "And the scheduler decides where a pod goes, and who gets evicted. Kueue never binds pods, and quota never preempts anyone.",
 ]),
 ("ladder", [
  "Placement starts with the priority ladder: five classes, the same in all three clusters.",
  "Platform at 100,000, serving at 50,000, interactive at 20,000. Batch at 10,000 and preemptible at 1,000 never preempt anyone, but they can be evicted.",
  "Synced pods carry their priority value, so a serving pod from dev-llms can evict a preemptible pod at the root. That's why tenants must never create PriorityClasses.",
 ]),
 ("gang", [
  "Follow one gang job in the root's batch namespace.",
  "The Job is created suspended. Kueue makes a Workload and asks: do 1.5 CPUs, 6 GiB and 3 slices fit in spark-cq's 2 CPUs, 12 GiB and 3 slices?",
  "They do, so Kueue admits it with the gb10 flavor and unsuspends the Job. The Job controller creates all three pods at once.",
  "The scheduler binds them. When gang-a completes, Kueue releases its slices and admits gang-b, whole.",
 ]),
 ("labintro", [
  "Now the lab: six tasks, low risk. Preemption kills lab pods on purpose.",
  "Everything runs from your MacBook, with kubectl against the root, dev-lab and dev-llms.",
 ]),
 ("t1", [
  "Task one: install Kueue on the root, with the gb10 flavor, the cluster queue spark-cq, and the local queue train.",
  "verify shows batch-budget and spark-cq at 2, 12 GiB and 3: the same numbers twice. And dev-lab has no Kueue at all.",
 ]),
 ("t2", [
  "Task two: see how the scheduler thinks. The root has exactly one scheduler pod.",
  "The root's view of the node counts every slice in use. dev-lab's view of the same node counts only its own pods, so a tenant can't tell whether the GPU is free.",
 ]),
 ("t3", [
  "Task three: priority and preemption. Fill every free slice with preemptible filler pods, then send one pod at serving priority.",
  "The scheduler evicts a filler to make room. Then the same kind of pod from dev-llms does it again, across the cluster boundary. One ladder rules.",
 ]),
 ("t4", [
  "Task four: reproduce the partial-gang deadlock in dev-lab. Two jobs, two ranks each, and a budget of two slices.",
  "Each job gets one slice, and both rank-zeros wait forever. The root quota refused the rank-ones, so they never reached the scheduler. At datacenter scale, that's hundreds of idle GPUs.",
 ]),
 ("t5", [
  "Task five: fix it with Kueue. gang-a and gang-b each need three slices, and spark-cq has three.",
  "Kueue admits one whole, and keeps the other suspended with zero pods. An urgent copy, gang-c, jumps ahead of gang-b in the queue.",
 ]),
 ("t6", [
  "Task six: taints and affinity, ready for a second Spark. Taint the node PreferNoSchedule at the root, and both vClusters see it.",
  "The affinity demo tolerates it and lands on dgx-spark-1. Never use NoSchedule on one Spark: every new pod in all three clusters would stop.",
 ]),
 ("end", [
  "Suspended with no pods means Kueue hasn't admitted the job. Insufficient memory in batch means the models hold the pool. And no preemption victims means nothing lower is left to evict.",
  "That's chapter seven. Next, chapter eight: a deep dive into Kubernetes networking, from Cilium and eBPF to secondary RDMA networks.",
 ]),
]

SAY = [
 ("kube-scheduler", "cube scheduler"), ("kubectl", "cube control"), ("kubelet", "cube-let"),
 ("spark-cq", "spark C.Q."), ("12 GiB", "twelve gibibytes"), ("6 GiB", "six gibibytes"),
 ("eBPF", "E.B.P.F."),
]

def spoken(s):
    for a, b in SAY:
        s = s.replace(a, b)
    return s.replace("\u201c", "").replace("\u201d", "")
