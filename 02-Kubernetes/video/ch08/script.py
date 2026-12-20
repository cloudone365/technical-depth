# Narration for 02-Kubernetes Chapter 08. One list entry per caption/sentence.
SCENES = [
 ("title", [
  "Kubernetes, step by step, on a DGX Spark. Chapter eight: a deep dive into Kubernetes networking.",
  "In ninety minutes you'll follow a tenant's pod down to the root pod that carries its traffic, watch packets with Hubble, prove the MTU, and break a NetworkPolicy on purpose.",
 ]),
 ("idea", [
  "The Spark has three very different networks, and Kubernetes only knows about one of them.",
  "The management LAN carries SSH and the API. The pod overlay, run by Cilium, carries pods, Services and DNS. And the CX-7 fabric carries RDMA, invisible unless you add it with Multus.",
  "Think of an office campus. The overlay is the internal mail: every desk has its own address. Between buildings, letters ride in an envelope on the public road. RDMA is a private freight line the mail room never touches.",
  "And one more fact: a vCluster has no network of its own. Every tenant pod is a real root pod, with a root address, on the same root datapath.",
 ]),
 ("hld", [
  "Here is the path on dgx-spark-1.",
  "Each pod has an eth0 with a slash thirty-two address. Its other end is an lxc veth on the host, where Cilium's eBPF program sees every packet.",
  "With one Spark, eBPF finds the destination in its endpoint map and redirects the packet straight to the other pod's veth. No bridge, and no VXLAN.",
  "Traffic for the other node's range goes into cilium_vxlan, on UDP port 8472, over the management NIC. The CX-7 stays free for RDMA.",
  "The Cilium agent compiles policies into eBPF maps and feeds Hubble. Services are still kube-proxy's job: that's chapter nine.",
 ]),
 ("conn", [
  "Now follow one connection between two dev-lab pods.",
  "netshoot sends a SYN to an echo pod. The route goes via cilium_host, and eBPF looks the address up: a local endpoint, with a numeric identity.",
  "It redirects the packet to the echo pod's veth. There, the ingress policy is checked by identity, not by IP: the root's boundary, and the tenant's translated policies.",
  "Allowed. The packet is delivered on eth0, Hubble records FORWARDED, and the reply comes back the same way.",
 ]),
 ("addr", [
  "Two numbers explain most network bugs: the address plan, and the MTU.",
  "Pods get 10.42 addresses, one slash twenty-four per node. Services get 10.43, and the root DNS is 10.43.0.10. Synced vCluster pods share both ranges with the root.",
  "The management LAN has an MTU of 1500. VXLAN adds 50 bytes, so Cilium sets the pod route MTU to 1450, even between pods on the same node.",
  "If two nodes disagree on the MTU, small requests work, and large responses hang.",
 ]),
 ("policy", [
  "Cilium doesn't decide by IP. Each pod gets a security identity: a number derived from its labels.",
  "For a synced vCluster pod those are the root pod's labels: the root namespace vc-dev-lab, the tenant's own labels, and the labels the syncer adds.",
  "So there are two layers on one datapath. The tenant's NetworkPolicies are translated to the root, and the root's vcluster-boundary denies the other vCluster.",
  "A deny always beats an allow, so no tenant policy can reopen the boundary. The LLM stack in llm-serving has one plain root policy.",
 ]),
 ("labintro", [
  "Now the lab: seven tasks, low risk. Breaking the policy is scripted and reversible.",
  "Most commands run from your MacBook. The pod walk and the raw packet captures need the Spark.",
 ]),
 ("t1", [
  "Task one: deploy the tools. netshoot-host on the root, then netshoot, three echo pods and the DNS test pods in dev-lab.",
  "The same pod IPs show up twice: under the tenant's names in dev-lab, and under root names in vc-dev-lab. And Cilium reports OK.",
 ]),
 ("t2", [
  "Task two, on the Spark: walk a pod's path with pod-netns.sh. It finds the echo pod's root copy and enters its network namespace.",
  "The pod has a slash thirty-two, a default route via cilium_host with MTU 1450, and an lxc veth on the host. Cilium sees it in vc-dev-lab, with ingress policy enabled.",
 ]),
 ("t3", [
  "Task three: send one request from netshoot to an echo pod's IP, and ask Hubble. It shows root names, numeric identities, and FORWARDED.",
  "Then tcpdump inside the echo pod's namespace: SYN, SYN-ACK, ACK and HTTP between two pod addresses. No NAT, and no VXLAN header.",
 ]),
 ("t4", [
  "Task four: prove the MTU. eth0 may say 1500, but the route says 1450.",
  "A ping of 1422 bytes, plus 28 bytes of headers, just fits. One byte more, and the pod reports message too long.",
 ]),
 ("t5", [
  "Task five: apply the tenant policies, the serving tier with Traefik, and the boundary. Then start a probe pod in each tenant, and one in dev-llms.",
  "Every test must print a check mark, never LEAK. Beta to alpha is blocked, dev-llms to dev-lab is blocked by the boundary, and both vClusters are blocked from llm-serving.",
 ]),
 ("t6", [
  "Task six: where is it enforced? Not in iptables: there are zero policy chains. The translated policies, the boundary and the drops all live on the root.",
  "Then the drill. breakfix six replaces the serving policy with a default deny, and the gateway times out. Find it with Hubble, fix it, and reset.",
 ]),
 ("t7", [
  "Task seven needs a second Spark. Scale echo to four, and capture the outer VXLAN packets on the management NIC.",
  "The tunnel map points the other node's range at its IP. The overlay stays under 9.4 gigabits, while RDMA on the CX-7 reaches 185 to 195. That's why NCCL never uses eth0.",
 ]),
 ("end", [
  "Large responses hang? Compare the MTU on every node. A LEAK inside dev-lab means the tenant policy wasn't synced. A LEAK between vClusters means the boundary is missing.",
  "That's chapter eight. Next, chapter nine: kube-proxy, and how a ClusterIP really works.",
 ]),
]

SAY = [
 ("kubectl", "cube control"), ("kube-proxy", "cube proxy"), ("NCCL", "nickel"),
 ("cilium_vxlan", "cilium VXLAN"), ("cilium_host", "cilium host"), ("lxc", "L.X.C."),
 ("pod-netns.sh", "the pod net N.S. script"), ("netshoot-host", "netshoot host"), ("tcpdump", "T.C.P. dump"),
 ("10.43.0.10", "ten dot forty-three dot zero dot ten"), ("10.42", "ten dot forty-two"), ("10.43", "ten dot forty-three"),
 ("8472", "eighty-four seventy-two"), ("1500", "fifteen hundred"), ("1450", "fourteen fifty"), ("1422", "fourteen twenty-two"),
 ("9.4 gigabits", "nine point four gigabits"), ("185 to 195", "a hundred eighty-five to a hundred ninety-five"),
 ("eBPF", "E.B.P.F."), ("vc-dev-lab", "V.C. dev-lab"), ("vcluster-boundary", "vCluster boundary"), ("breakfix", "break-fix"),
]

def spoken(s):
    for a, b in SAY:
        s = s.replace(a, b)
    return s.replace("\u201c", "").replace("\u201d", "")
