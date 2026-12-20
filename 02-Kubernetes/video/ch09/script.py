# Narration for 02-Kubernetes Chapter 09. One list entry per caption/sentence.
SCENES = [
 ("title", [
  "Kubernetes, step by step, on a DGX Spark. Chapter nine: kube-proxy, and how a ClusterIP really works.",
  "In seventy-five minutes you'll read a Service straight out of the root's iptables, watch readiness move endpoints, cut a stream on purpose, and follow a LoadBalancer IP to a pod.",
 ]),
 ("idea", [
  "A ClusterIP isn't bound to any interface. It exists only as NAT rules that kube-proxy writes into the kernel.",
  "Each new connection is translated to one ready pod, once. So keep-alive connections stick to one pod, readiness decides membership, and terminating pods keep their open connections.",
  "Think of a company's phone number. Reception connects your call to one free agent, and you stay with that agent until you hang up, however long the call.",
  "And here's the twist: there is exactly one kube-proxy, the root's. A vCluster's Service only works because the syncer copies it to the root.",
 ]),
 ("hld", [
  "Here is the whole path.",
  "A tenant creates Service echo in dev-lab. The syncer copies it to the root, where it gets a ClusterIP from the root's range: the same IP on both sides.",
  "The root's EndpointSlice controller lists the ready pods, and kube-proxy, in iptables mode, turns them into chains.",
  "A packet to the ClusterIP hits KUBE-SERVICES, then the Service's KUBE-SVC chain, which picks one KUBE-SEP: one third, then half of the rest, then the remainder. Each pod gets a third of new connections.",
  "The SEP chain rewrites the destination to the pod's IP, conntrack remembers the choice, and Cilium delivers the packet.",
 ]),
 ("conn", [
  "Follow one new connection from netshoot in dev-lab.",
  "kube-proxy has already written one KUBE-SEP per ready pod. netshoot asks dev-lab's DNS for echo, and gets the ClusterIP.",
  "The SYN enters the host's NAT table. KUBE-SERVICES matches, KUBE-SVC picks a pod, and conntrack records the original destination.",
  "The packet is rewritten to the pod's IP, and every later packet of this connection follows conntrack, with no rule walk at all.",
 ]),
 ("types", [
  "Not every Service works the same way.",
  "A headless Service gets no rules at all: dev-lab's DNS returns the pod IPs. A LoadBalancer, like Traefik on 192.168.0.115, adds a KUBE-EXT chain in front of the same pick.",
  "The lab runs kube-proxy in iptables mode: a linear rule walk for each new connection. IPVS, nftables, or Cilium's eBPF replacement look it up in constant time.",
  "And there is one conntrack table per kernel, shared by every cluster on the node: 65,536 entries per core, about 1.3 million in total.",
 ]),
 ("labintro", [
  "Now the lab: seven tasks, read-only apart from one quarantined pod and one cut stream.",
  "Most commands run from your MacBook. svc-trace.sh, iptables and conntrack run on the Spark.",
 ]),
 ("t1", [
  "Task one: read a Service out of iptables. On the Spark, svc-trace.sh takes the Service as the tenant sees it, and finds the root's chain by its ClusterIP.",
  "The root calls it echo-x-lab-tools-x-dev-lab. Three jumps: probability one third, one half, and none on the last. Each SEP chain rewrites to a pod on 8080.",
 ]),
 ("t2", [
  "Task two: measure the distribution. 300 new connections land about 100 on each pod.",
  "30 requests over one keep-alive connection all land on one pod. That's why vLLM needs a real layer seven balancer in front of it, not just a ClusterIP.",
 ]),
 ("t3", [
  "Task three: readiness controls membership. Relabel one echo pod to app=echo-quarantine, and it leaves the Service.",
  "The ReplicaSet starts a replacement, so there are still three DNAT rules, and the quarantined pod keeps running for debugging. The change crossed six hops in a few seconds.",
 ]),
 ("t4", [
  "Task four: a headless Service. dig returns one ClusterIP for echo, and three pod IPs for echo-headless.",
  "The root copy has no cluster IP, and iptables holds zero rules for it. DNS does the job instead of NAT.",
 ]),
 ("t5", [
  "Task five: conntrack. The maximum is at least 1,310,720, written by kube-proxy.",
  "Each entry keeps the ClusterIP as the original destination, and a pod IP as the reply source. Two thousand short requests raise the count, and it falls again after about two minutes.",
 ]),
 ("t6", [
  "Task six: graceful termination. Start a 400-token stream from the canary, and delete the mock-llm pods three seconds in.",
  "The stream is cut: with no preStop, the pod dies before every client stops using it. The fix is a preStop sleep, and a grace period longer than the longest generation.",
 ]),
 ("t7", [
  "Task seven: the front door. MetalLB gives Traefik 192.168.0.115, and kube-proxy adds a KUBE-EXT chain that jumps to a KUBE-SVC chain.",
  "From dev-lab the curl returns 200, but Hubble shows the caller as the node, not vc-dev-lab: the packet was masqueraded on the way.",
 ]),
 ("end", [
  "No KUBE-SVC chain? The Service wasn't synced, or kube-proxy isn't in iptables mode. One replica hot? That's keep-alive pinning. Drops under load? Check conntrack.",
  "That's chapter nine. Next, chapter ten: CoreDNS, service discovery, and the ndots tax.",
 ]),
]

SAY = [
 ("kubectl", "cube control"), ("kube-proxy", "cube proxy"), ("KUBE-SERVICES", "cube services"), ("KUBE-SVC", "cube S.V.C."),
 ("KUBE-SEP", "cube sep"), ("KUBE-EXT", "cube ext"), ("SEP chain", "sep chain"), ("svc-trace.sh", "the S.V.C. trace script"),
 ("echo-x-lab-tools-x-dev-lab", "echo, x, lab-tools, x, dev-lab"), ("app=echo-quarantine", "app equals echo quarantine"),
 ("192.168.0.115", "one ninety-two, one sixty-eight, zero, one fifteen"), ("nftables", "N.F. tables"),
 ("IPVS", "I.P.V.S."), ("vc-dev-lab", "V.C. dev-lab"), ("eBPF", "E.B.P.F."), ("ndots", "N dots"), ("8080", "eighty eighty"),
 ("65,536", "sixty-five thousand five hundred thirty-six"), ("1,310,720", "one million, three hundred ten thousand, seven hundred twenty"),
]

def spoken(s):
    for a, b in SAY:
        s = s.replace(a, b)
    return s.replace("\u201c", "").replace("\u201d", "")
