# Narration for 02-Kubernetes Chapter 03. One list entry per caption/sentence.
SCENES = [
 ("title", [
  "Kubernetes, step by step, on a DGX Spark. Chapter three: inside the kube-apiserver.",
  "In ninety minutes you'll create real users, write admission policies in CEL, watch fair queuing protect one tenant from another, and find a tenant's pod in the audit log.",
 ]),
 ("idea", [
  "A Spark shared by several teams is a multi-tenant platform. Every guardrail between them is enforced inside an API server's request pipeline.",
  "Think of airport security: a passport check, a queue, a boarding-pass gate and baggage screening, all before anyone reaches the plane.",
  "This lab has three API servers, so three pipelines. A tenant's request crosses two of them: its vCluster's first, then the root's.",
  "Know both, and you can predict which API server rejects a request, with which error, and which log records it.",
 ]),
 ("pipe", [
  "Here is one pipeline.",
  "Authentication asks who you are: a client certificate, a ServiceAccount token, or OIDC. Fail, and you get a 401.",
  "API Priority and Fairness asks whether there's capacity for this kind of caller. It runs after authentication, because FlowSchemas match users and groups. A full queue returns 429.",
  "Authorization, through the Node authorizer and RBAC, asks whether this user may do this verb on this resource. No means 403.",
  "Mutating admission fills in defaults. Then validating admission checks the final object: Pod Security, CEL policies and quotas.",
  "Only then is the object stored, in etcd on the root or SQLite in a vCluster, and the audit log records the response.",
 ]),
 ("twice", [
  "Now the same pipeline, twice, for one tenant pod.",
  "Alice's request passes dev-lab's pipeline: the spark-tenants lane, her RBAC role, restricted Pod Security, the CEL policies and the tenant budget.",
  "dev-lab stores the pod in SQLite and answers Created. Then the syncer sends the host copy to the root.",
  "At the root the caller is the syncer, not Alice: a different lane, the syncer's own RBAC, baseline Pod Security, and the vCluster budget.",
  "If the root refuses it, Alice sees no error from kubectl. The pod just stays Pending, with a sync error event inside dev-lab.",
 ]),
 ("ids", [
  "So who are the callers?",
  "On the root: the kubeadm admin certificate, the ci-deployer ServiceAccount for the LLM stack, and the two vCluster syncers.",
  "In dev-lab: its own admin, plus Alice and Bob, with certificates signed by dev-lab's own CA.",
  "Each vCluster has its own CA, so Alice's certificate means nothing to the root or to dev-llms. That isolation comes for free.",
 ]),
 ("cel", [
  "Four admission policies, written in CEL, run inside the API server, with no webhook server to keep alive.",
  "No latest tag, so rollbacks are reproducible. And at most one GPU slice per container, because each vCluster has only two.",
  "No NVIDIA environment variables that would bypass the GPU quota. And serving workloads need a readiness probe.",
  "The same four run in both vClusters, and on the root for the LLM stack's llm-serving and batch namespaces.",
 ]),
 ("apf", [
  "Fair queuing works on two layers.",
  "In dev-lab, the spark-tenants lane is fair per user, so Alice's loops can't starve Bob.",
  "On the root, the spark-vcluster-syncers lane is fair per vCluster, so dev-lab can't crowd out dev-llms, the kubelet or the GPU Operator.",
 ]),
 ("labintro", [
  "Now the lab: seven tasks, low risk. Audit and encryption were set at kubeadm init, and nothing restarts.",
  "Tasks one and seven read files that exist only on the Spark. Everything else runs from your MacBook.",
 ]),
 ("t1", [
  "Task one, on the Spark: grep the audit and encryption flags out of the API server manifest.",
  "Create a Secret and read it raw from etcd. It starts with the aescbc prefix, and hunter2 is nowhere.",
  "From your MacBook, replace every Secret unchanged, so each one is stored again with the current key.",
 ]),
 ("t2", [
  "Task two: apply tenancy, admission and fair queuing to dev-lab, to dev-llms, and to the root's LLM namespaces.",
  "dev-lab gets namespaces, quotas, roles, the four CEL policies and the tenant lane. The root gets the LLM namespaces, their budgets, and the syncer lane.",
  "Re-applying is safe. dev-lab now lists the four spark admission policies.",
 ]),
 ("t3", [
  "Task three: create real users. make-user signs Alice and Bob through dev-lab's CSR API, valid for seven days.",
  "kubectl auth whoami shows user alice in group team-alpha, read straight from the certificate.",
  "Point the same certificate at the root, and it's Unauthorized. A 401, not a 403: the root doesn't trust dev-lab's CA.",
 ]),
 ("t4", [
  "Task four: probe RBAC before users hit it. The table must read yes, no, no, no, yes.",
  "watch secrets is no on purpose: the tenant role allows Secrets without watch. And Alice's real request into tenant-beta is Forbidden.",
  "On the root, dev-lab's syncer may act only in vc-dev-lab: no in dev-llms' namespace, and no in llm-serving.",
 ]),
 ("t5", [
  "Task five: twelve fixtures, sent as server-side dry runs. Three are allowed, nine are denied, and nothing is created.",
  "Read one denial in full, so you'll recognise it in a pipeline log: the policy, the binding, and the reason.",
 ]),
 ("t6", [
  "Task six: Alice floods dev-lab with thirty-two LIST loops.",
  "dev-lab's spark-tenants queue climbs, and some of Alice's calls may get a 429.",
  "Bob's request stays around a hundred milliseconds, and the root barely notices: tenant LISTs are answered from dev-lab's own database.",
  "Delete the flood file, and within a few seconds pgrep counts zero loops.",
 ]),
 ("t7", [
  "Task seven: Alice creates one pod, and you read the root's audit log on the Spark.",
  "The user is the syncer's ServiceAccount, and the code is 201. Alice's name isn't in the root log: for that, dev-lab needs its own audit policy.",
 ]),
 ("end", [
  "A 401 means the wrong CA or an expired certificate. A 403 means RBAC in the wrong namespace or the wrong cluster. Pending with no events means the root refused the synced copy.",
  "That's chapter three. Next, chapter four builds the nested clusters themselves, with vCluster.",
 ]),
]

SAY = [
 ("kube-apiserver", "cube API server"), ("kubectl", "cube control"), ("kubelet", "cube-let"), ("kubeadm", "cube admin"),
 ("etcd", "et-see-dee"), ("OIDC", "O.I.D.C."), ("whoami", "who am I"), ("ci-deployer", "C.I. deployer"),
 ("aescbc", "AES-CBC"), ("hunter2", "hunter two"), ("make-user", "make user"),
 ("429", "four twenty-nine"), ("401", "four oh one"), ("403", "four oh three"), ("201", "two oh one"),
]

def spoken(s):
    for a, b in SAY:
        s = s.replace(a, b)
    return s.replace("\u201c", "").replace("\u201d", "")
