# Narration for 02-Kubernetes Chapter 10. One list entry per caption/sentence.
SCENES = [
 ("title", [
  "Kubernetes, step by step, on a DGX Spark. Chapter ten: CoreDNS, and service discovery.",
  "In sixty minutes you'll map the lab's three DNS servers, measure the ndots tax on model downloads, add a zone to the root's Corefile, and rehearse a DNS outage.",
 ]),
 ("idea", [
  "Model servers resolve names all the time: huggingface.co at startup, nvcr.io for image pulls, the vector database on every RAG call.",
  "With the default ndots of five, any name with fewer than five dots is first tried against every search domain. One lookup of huggingface.co costs six to eight extra queries.",
  "Think of asking a big company's reception for Maria. They check your own team first, then your floor, then the building, and only then the outside phone book.",
  "And cluster DNS isn't one thing here. The root has its CoreDNS, and each vCluster runs its own, which knows only its own API server.",
 ]),
 ("hld", [
  "Here are the resolvers.",
  "A root pod's resolv.conf points at 10.43.0.10: the root's CoreDNS, which watches the root API server.",
  "Its Corefile is a kubeadm ConfigMap: the kubernetes plugin for cluster names, plus the lab's query log, a lab.local zone, and a forward to the node's upstream.",
  "A tenant pod in dev-lab points at dev-lab's own kube-dns ClusterIP instead. The syncer wrote that into the pod, and that CoreDNS watches only dev-lab's API server.",
  "Two resolvers on one network. The difference is the API server each one reads.",
 ]),
 ("conn", [
  "Follow one external lookup from a dev-lab pod.",
  "huggingface.co has one dot, fewer than five, so the search list comes first: lab-tools, then svc, then cluster.local. Each answer is NXDOMAIN, straight from the watch cache.",
  "Only then is the real name tried. dev-lab's CoreDNS forwards it upstream, and returns the addresses.",
  "Sent as A and quad-A queries, that's eight packets for one lookup. With ndots one, it's two.",
 ]),
 ("fixes", [
  "Discovery gives you an A record for each Service, every pod IP for a headless Service, and SRV records for named ports. But only inside the cluster that owns them.",
  "For the ndots tax there are three fixes. Best: write external names with a trailing dot, which costs nothing.",
  "Next: set ndots to one in the pod's dnsConfig. The syncer keeps it, and short in-cluster names still work.",
  "At datacenter scale: NodeLocal DNSCache on every node, which also keeps UDP queries out of conntrack.",
 ]),
 ("labintro", [
  "Now the lab: five tasks, low risk. The outage drill breaks name resolution for root pods for about five minutes.",
  "Everything runs from your MacBook, against the root and dev-lab.",
 ]),
 ("t1", [
  "Task one: inspect the resolvers. The root pod uses 10.43.0.10, with a platform-tools search path.",
  "The dev-lab pods use dev-lab's kube-dns, another 10.43 address, with a lab-tools search path. On the root, their dnsPolicy is None: the syncer wrote it. Note dev-lab's forward line.",
 ]),
 ("t2", [
  "Task two: the root's Corefile belongs to kubeadm, so you edit it directly. Save the original, then apply the lab version with query logging and the lab.local zone.",
  "The reload plugin picks it up within thirty seconds, with no restart. Then stream the CoreDNS log into a file, in the background.",
 ]),
 ("t3", [
  "Task three: measure the amplification. One lookup of huggingface.co from netshoot-host shows up in the root's log as eight queries.",
  "Every one is NXDOMAIN except the last: the real name, with NOERROR.",
 ]),
 ("t3b", [
  "The tenant pods ask dev-lab's CoreDNS, so the root log can't see them. Count them on the wire with tcpdump instead: dns-default sends eight.",
  "dns-ndots1 sends two: A and quad-A for the real name. Time fifty lookups each, and ndots one is faster.",
 ]),
 ("t4", [
  "Task four: records, and where they stop. In dev-lab, echo gives a ClusterIP, echo-headless gives three pod IPs, and the SRV record points at port 80.",
  "A root name from dev-lab is empty, and so is a dev-lab name from the root. The root's own name for echo gives the same ClusterIP: one Service, two names, two DNS servers.",
 ]),
 ("t5", [
  "Task five: the outage drill. breakfix seven scales the root's CoreDNS to zero. Root pods fail by name, but the same Service by IP still answers: it's DNS, not the network.",
  "dev-lab still resolves its own names, because its CoreDNS is still up. Read the answer, reset to two replicas, and turn the query log off again.",
 ]),
 ("end", [
  "Everything fails by name in root pods? Check CoreDNS, then try by IP. A tenant can't resolve a root Service? That's by design. Slow first requests? The ndots tax.",
  "That's chapter ten. Next, chapter eleven: ingress controllers, and the Gateway API.",
 ]),
]

SAY = [
 ("kubectl", "cube control"), ("kubeadm", "cube A.D.M."), ("kube-dns", "cube D.N.S."), ("huggingface.co", "hugging face dot co"),
 ("nvcr.io", "N.V.C.R. dot I.O."), ("resolv.conf", "resolve dot conf"), ("10.43.0.10", "ten dot forty-three dot zero dot ten"),
 ("10.43", "ten dot forty-three"), ("lab.local", "lab dot local"), ("cluster.local", "cluster dot local"), ("dnsConfig", "D.N.S. config"),
 ("dnsPolicy", "D.N.S. policy"), ("dns-default", "D.N.S. default"), ("dns-ndots1", "D.N.S. N dots one"), ("ndots", "N dots"),
 ("netshoot-host", "netshoot host"), ("tcpdump", "T.C.P. dump"), ("SRV", "S.R.V."), ("DNSCache", "D.N.S. cache"), ("breakfix", "break-fix"),
 ("svc", "S.V.C."), ("NOERROR", "no error"), ("Corefile", "Core file"),
]

def spoken(s):
    for a, b in SAY:
        s = s.replace(a, b)
    return s.replace("\u201c", "").replace("\u201d", "")
