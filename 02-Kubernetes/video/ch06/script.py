# Narration for 02-Kubernetes Chapter 06. One list entry per caption/sentence.
SCENES = [
 ("title", [
  "Kubernetes, step by step, on a DGX Spark. Chapter six: the kube-controller-manager and its controllers.",
  "In ninety minutes you'll watch reconciliation happen, stop the root's controller-manager on purpose, and run your own controller of about 150 lines of Python.",
 ]),
 ("idea", [
  "Everything automatic in Kubernetes is a controller. Replacing a crashed vLLM pod, holding a tenant to its budget, admitting a training gang: all controllers.",
  "Think of a thermostat. It doesn't care how the room got cold. It reads the temperature, compares it with the setting, and switches the heat. Again and again.",
  "This lab runs three controller-managers on one node. To debug any of them, ask: which cluster owns this object, what does it watch, what does it write, and is it the leader?",
 ]),
 ("loop", [
  "Every controller is built the same way.",
  "A reflector lists the objects once, then watches from that resourceVersion, and fills an informer cache.",
  "Event handlers turn adds, updates and deletes into keys on a work queue, which deduplicates, rate-limits and retries.",
  "A worker reconciles one key at a time. It reads from the cache, not the API, and writes back only the difference.",
  "And a Lease, renewed every two seconds, makes sure only one copy is active.",
 ]),
 ("props", [
  "Three properties make this robust, and each one is a debugging clue.",
  "Level-triggered: reconcile looks at the current state, whatever event arrived. A missed event is harmless; the next resync fixes it.",
  "Idempotent: writing the same state twice changes nothing. A controller that writes on every loop is a hot loop, and it shows up as etcd churn and API load.",
  "One leader: two copies fighting over one object is the classic flapping bug. Leases prevent it.",
 ]),
 ("who", [
  "Who reconciles what in the nested lab?",
  "Inside dev-lab's control-plane pod, its own controller-manager handles Deployments, ReplicaSets, Jobs, quota and garbage collection.",
  "The root's controller-manager owns node lifecycle, node IPAM, volume binding, the root quotas, and the Deployments of the platform and the LLM stack.",
  "The syncer sits between them. A tenant's Deployment never reaches the root: there, its pods are bare pods with no ReplicaSet owner.",
 ]),
 ("flow", [
  "Follow one deleted tenant pod.",
  "You delete an echo pod in dev-lab. The ReplicaSet controller and the syncer both see it, and the syncer deletes the host copy at the root.",
  "dev-lab's ReplicaSet controller wants three and has two, so it creates a new pod, and the syncer posts its host copy.",
  "The root scheduler binds it, the kubelet starts it, and the syncer copies the status back. The root's controller-manager is in none of these steps.",
 ]),
 ("labintro", [
  "Now the lab: six tasks, low risk. One step stops the root's controller-manager for about a minute.",
  "Most commands run from your MacBook. The process checks and the manifest move run on the Spark.",
 ]),
 ("t1", [
  "Task one: who is leader? The root's Leases for the controller-manager and the scheduler are held by dgx-spark-1, and renewTime moves every two seconds.",
  "On the Spark, pgrep finds three kube-controller-manager processes: the root's, and one inside each vCluster. Then compare their flags.",
 ]),
 ("t2", [
  "Task two: watch the chain react in dev-lab. Delete one echo pod, and within a second the ReplicaSet controller creates a replacement.",
  "Roll out a new image, see the old ReplicaSet kept at zero for rollback, and undo it. At the root there's no Deployment or ReplicaSet for echo at all.",
 ]),
 ("t3", [
  "Task three: the quota controller. While an Indexed Job runs, dev-lab's tenant-budget and the root's vcluster-budget both count the same pods.",
  "Now stop the root's controller-manager. dev-lab still scales echo down, but the root quota doesn't drop, and a deleted slice-ledger pod isn't replaced.",
  "Move the manifest back, and both recover. Admission charges quota, but only the controller releases it.",
 ]),
 ("t4", [
  "Task four: garbage collection. Delete the echo Deployment with cascade orphan, and its ReplicaSet and pods keep running.",
  "Re-apply the manifest, and the new Deployment adopts the orphan ReplicaSet. No new pods are created.",
 ]),
 ("t5", [
  "Task five: run your own controller. slice-ledger watches every pod on the root, and keeps a ledger of who holds which GB10 slice.",
  "It counts only the pods the root admitted, stays quiet when nothing changes, and can't touch other ConfigMaps.",
  "The tamper test shows its one bug: it compares with its own last write, not the live object. Fixing that is your exercise.",
 ]),
 ("t6", [
  "Task six: the syncer is a controller too. Delete one echo host copy at the root, and the virtual pod goes too, then comes back.",
  "managedFields shows two writers on each host pod, the syncer and the kubelet. And the syncer's requests flow through its own APF lane.",
 ]),
 ("end", [
  "If root objects stop reconciling, check the Lease and the static pod. If only a vCluster stalls, check its control-plane pod. An object that flips back and forth has two owners.",
  "That's chapter six. Next, chapter seven: the kube-scheduler, and how AI batch jobs get placed.",
 ]),
]

SAY = [
 ("kube-controller-manager", "cube controller manager"), ("kube-scheduler", "cube scheduler"),
 ("kubectl", "cube control"), ("kubelet", "cube-let"), ("etcd", "et-see-dee"),
 ("resourceVersion", "resource version"), ("renewTime", "renew time"), ("managedFields", "managed fields"),
 ("IPAM", "I-PAM"), ("APF", "A.P.F."), ("150", "a hundred and fifty"),
]

def spoken(s):
    for a, b in SAY:
        s = s.replace(a, b)
    return s.replace("\u201c", "").replace("\u201d", "")
