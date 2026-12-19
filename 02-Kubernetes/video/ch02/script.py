# Narration for 02-Kubernetes Chapter 02. One list entry per caption/sentence.
SCENES = [
 ("title", [
  "Kubernetes, step by step, on a DGX Spark. Chapter two: the etcd database deep dive.",
  "In two hours you'll read the root cluster's etcd, break Raft in a sandbox, restore the real root from a snapshot, and back up the state etcd doesn't hold.",
 ]),
 ("idea", [
  "etcd is the root cluster's only source of truth. Every Deployment, Secret and quota, and the whole LLM stack, lives in it.",
  "Think of a notary's ledger: nothing counts until it's written in ink, and every entry gets the next page number. In etcd, that number is the revision.",
  "On a Spark, etcd shares one NVMe with model downloads and checkpoint writes. So the number to watch is fsync latency, not capacity.",
  "And this lab has three databases, not one: the root's etcd, plus an SQLite file for each vCluster.",
 ]),
 ("hld", [
  "Here is the picture on dgx-spark-1.",
  "Only the root API server talks to etcd, over gRPC on port 2379, with mutual TLS.",
  "Inside etcd, the Raft log writes each commit to the WAL and calls fdatasync. The MVCC keyspace keeps the objects in a bbolt file.",
  "A systemd timer saves a snapshot every six hours and keeps the newest twenty. You'll copy them off the box.",
  "Prometheus scrapes etcd's metrics on port 2381.",
  "Each vCluster keeps its own objects in SQLite on a PVC. Its syncer reaches etcd only as a client of the root API server.",
 ]),
 ("raft", [
  "How does one write commit? The API server sends a put to the leader.",
  "The leader appends it to its WAL, calls fdatasync, and replicates it to the followers.",
  "As soon as a majority has it, the leader commits, applies it to the keyspace, and replies with the new revision.",
  "Quorum is a majority. One member tolerates no failures, two members tolerate none either, and three tolerate one.",
  "The root runs a single member, so every write in the cluster waits for exactly one fsync on the Spark's NVMe.",
 ]),
 ("stores", [
  "Now the three databases side by side.",
  "spark-root uses stacked etcd. Secrets are encrypted with AES-CBC, the timer takes snapshots, and the drill script restores them.",
  "dev-lab and dev-llms use SQLite on a 5 GiB PVC. Nothing is encrypted, and the backup is a copy of the PVC.",
  "So an etcd restore rolls back the root, but never the vClusters' own objects.",
 ]),
 ("health", [
  "Four numbers tell you whether etcd is healthy.",
  "WAL fsync p99 under ten milliseconds, and backend commit p99 under twenty-five.",
  "The database under half of its 2 GiB quota, and no leader changes on a single member.",
  "The lab's alert rules fire at fifty milliseconds of fsync, and at eighty percent of the quota.",
 ]),
 ("labintro", [
  "Now the lab: eight tasks. Most only read. The restore in task six rolls the root back, so do it when nothing important is running.",
  "The etcd commands run on the Spark, because only the Spark has etcd's client certificate. The kubectl checks can run from your MacBook.",
 ]),
 ("t1", [
  "Task one, on the Spark: meet the stacked etcd. Read its flags from the static pod manifest, then run etcd-drill status.",
  "One member, started, always the leader, and a Raft term that barely moves. There's no one to hold an election against.",
  "The alarm list is empty, there's at least one snapshot, and the timer's next run is less than six hours away.",
 ]),
 ("t2", [
  "Task two: measure the disk the way etcd uses it. fio writes small blocks and calls fdatasync after every one.",
  "In the fdatasync block, the 99th percentile should be well under ten milliseconds.",
  "Then start the fio-ai Job from your MacBook, and run the same test again on the Spark. The tail latency jumps: that's what etcd feels during a checkpoint write.",
 ]),
 ("t3", [
  "Task three: look inside the keyspace. Count the keys by resource: events, pods and leases sit near the top.",
  "Create a Secret on the root and read its raw value. It starts with the aescbc prefix, and hunter2 is nowhere in it.",
 ]),
 ("t3b", [
  "Now follow a tenant's Secret. Create it in dev-lab and mount it into a pod, so the syncer copies it to the root.",
  "The host copy in etcd is encrypted too. But grep dev-lab's SQLite files on its PVC, and hunter2 is there in plain text.",
  "Encryption at rest is a setting of each API server, and every vCluster has its own API server.",
  "Last, MVCC. Annotate the Secret three times: its version is four, and a read one revision back returns three.",
 ]),
 ("t45", [
  "Tasks four and five use a throw-away etcd with three members in Docker. The root's etcd is never touched.",
  "Kill the leader: a new one is elected a little after the one-second election timeout, and writes still work with two of three.",
  "Kill two members: writes fail with no quorum, but a serializable read is still served locally.",
  "Then fill the 32 MiB quota until the NOSPACE alarm fires, and recover: compact, defrag, disarm.",
 ]),
 ("t6", [
  "Task six is the real one. Take a drill snapshot, then make markers after it: a namespace and a ConfigMap on the root, and a namespace in dev-lab.",
  "Restore stops the control plane, keeps the old data folder as your undo, runs etcdutl snapshot restore, and starts everything again.",
  "From your MacBook: the root markers are NotFound, but the Secret from task three and dev-lab's namespace are still there.",
  "The syncer then repairs the host copies for a minute or two. Watch it rather than assume it.",
 ]),
 ("t7", [
  "Task seven, from your MacBook: pull the snapshots, the PKI folder, the encryption config and the kubeadm config in one tarball.",
  "Treat that file like a password. It can decrypt every Secret and mint cluster-admin certificates.",
 ]),
 ("t8", [
  "Task eight: back up dev-lab's own state. Scale its control plane to zero, tar the PVC folder, and scale it back to one.",
  "Tenant pods keep running meanwhile, because they are root pods. Copying a live SQLite file could give you an inconsistent copy.",
 ]),
 ("end", [
  "If writes fail with database space exceeded: compact, defrag, disarm. If kubectl hangs after a restore, check the etcd container, and move the old data folder back.",
  "That's chapter two. Next, chapter three opens the kube-apiserver: users, RBAC, admission in CEL, fair queuing, and audit.",
 ]),
]

SAY = [
 ("etcd-drill", "et-see-dee drill"), ("etcdctl", "et-see-dee control"), ("etcdutl", "et-see-dee util"), ("etcd", "et-see-dee"),
 ("kubectl", "cube control"), ("kubelet", "cube-let"), ("kube-apiserver", "cube API server"), ("kubeadm", "cube admin"),
 ("fdatasync", "F data sync"), ("fsync", "F sync"), ("bbolt", "B bolt"), ("fio-ai", "F.I.O. A.I."), ("fio", "F.I.O."),
 ("aescbc", "AES-CBC"), ("hunter2", "hunter two"), ("NOSPACE", "no space"), ("p99", "P ninety-nine"), ("99th", "ninety-ninth"),
 ("2379", "twenty-three seventy-nine"), ("2381", "twenty-three eighty-one"),
 ("5 GiB", "five gibibyte"), ("2 GiB", "two gibibyte"), ("32 MiB", "thirty-two mebibyte"),
]

def spoken(s):
    for a, b in SAY:
        s = s.replace(a, b)
    return s.replace("\u201c", "").replace("\u201d", "")
