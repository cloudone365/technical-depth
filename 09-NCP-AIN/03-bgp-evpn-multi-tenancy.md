# Chapter 03 · BGP-EVPN Multi-Tenancy: VXLAN, VRFs & Symmetric Routing

> **09-NCP-AIN · Week 1 — Ethernet · Chapter 03 of 10** · ← [Chapter 02 · Spectrum-X for RoCE](02-spectrum-x-roce-qos-pfc-ecn-adaptive-routing.md) · [Study plan](README.md) · [Chapter 04 · Seeing the fabric](04-netq-wjh-telemetry-and-resource-checks.md) →

| | |
|---|---|
| **You will build** | Two tenants on the Chapter 01–02 fabric: VRF **RED** (L3 VNI 4001) with VLANs 10 and 20 stretched over VXLAN to both leaves behind an **anycast gateway**, and VRF **BLUE** (L3 VNI 4002) with VLAN 30. BGP **EVPN** carries MAC and IP routes between the leaves, **symmetric routing** connects the subnets inside RED, and RED and BLUE can't see each other. Then the three route types the exam asks about, read from a live switch |
| **Exam domain** | Spectrum Networking 30 % ("implement BGP-EVPN for multi-tenancy") |
| **Where** | the same DSX Air simulation |
| **Time** | 90 min |
| **Before you start** | Chapters 01 and 02 done; simulation started. In Step A you check which NVUE syntax your Cumulus release uses for two commands |

---

## 1. Why this matters

An AI cloud runs many customers, or many teams, on one physical fabric. Each needs its own networks, often with overlapping address plans, and no way to reach anyone else's. **EVPN-VXLAN** is how Spectrum fabrics do it, and it's the same design you know from Cisco ACI and NX-OS VXLAN fabrics; only the commands differ.

| Piece | Job | Analogy |
|---|---|---|
| **VXLAN** | carries a tenant's Ethernet frames inside UDP between leaves (the **VTEPs**), over the routed underlay from Chapter 01 | sealed shipping containers on a shared motorway |
| **VNI** | the 24-bit tenant/segment ID in the VXLAN header. **L2 VNI** = one VLAN; **L3 VNI** = one tenant VRF | the label on the container |
| **BGP EVPN** | the control plane: leaves advertise which MACs and IPs live behind them, so nobody floods to learn | the shipping manifest sent ahead of the containers |
| **VRF** | a separate routing table per tenant | separate warehouses that never share stock |
| **Anycast gateway** (VRR) | every leaf answers as the **same** gateway IP and MAC for a subnet | the same shop counter in every branch |
| **Symmetric routing** | both the ingress and egress leaf route; between them the packet travels in the tenant's L3 VNI | each branch handles its own customers, and they trade through one shared account |

### EVPN route types you must know

| Type | Name | Carries | When you see it |
|---|---|---|---|
| **2** | MAC/IP advertisement | one host's MAC, optionally its IP, with the L2 VNI (and the L3 VNI in symmetric routing) | every learned host |
| **3** | Inclusive multicast (IMET) | "I'm a VTEP for this L2 VNI", so BUM traffic is replicated to me | one per VTEP per L2 VNI |
| **5** | IP prefix | a whole subnet in a tenant VRF | subnets you export to EVPN (`route-export to-evpn`), external routes |

(Types 1 and 4 belong to EVPN multihoming, beyond this chapter.)

## 2. What you will build

```mermaid
flowchart TB
  SP["spine01 · AS 65199<br/>underlay; relays EVPN routes over eBGP"]
  subgraph L1["leaf01 · VTEP 10.10.10.1 · AS 65101"]
    R1["VRF RED · L3 VNI 4001<br/>vlan10 gw 10.1.10.1 (anycast)<br/>vlan20 gw 10.1.20.1 (anycast)"]
    B1["VRF BLUE · L3 VNI 4002<br/>vlan30 gw 10.1.30.1"]
  end
  subgraph L2["leaf02 · VTEP 10.10.10.2 · AS 65102"]
    R2["VRF RED · L3 VNI 4001<br/>vlan10 · vlan20 (same anycast gws)"]
    B2["VRF BLUE · L3 VNI 4002<br/>vlan30"]
  end
  S1["server01 · VLAN 10<br/>10.1.10.101"]
  S2["server02 · VLAN 20 (later VLAN 10)<br/>10.1.20.102"]
  SP --- L1
  SP --- L2
  R1 --- S1
  R2 --- S2
  R1 <-.->|"VXLAN tunnel<br/>L2 VNI 10/20 · L3 VNI 4001"| R2
  B1 <-.->|"L3 VNI 4002"| B2
  classDef gpu fill:#e8f5d0,stroke:#76b900,stroke-width:2px,color:#000
  classDef k8s fill:#dbe9ff,stroke:#1f6feb,stroke-width:2px,color:#000
  classDef ext fill:#f6f8fa,stroke:#57606a,color:#000
  classDef blue fill:#e6f1fb,stroke:#185fa5,stroke-width:2px,color:#000
  class R1,R2 gpu
  class B1,B2 blue
  class SP k8s
  class S1,S2 ext
```

| | leaf01 | leaf02 |
|---|---|---|
| VTEP source (its loopback) | 10.10.10.1 | 10.10.10.2 |
| VLAN 10 ↔ VNI 10, VRF RED | SVI 10.1.10.2, anycast gw 10.1.10.1 | SVI 10.1.10.3, anycast gw 10.1.10.1 |
| VLAN 20 ↔ VNI 20, VRF RED | SVI 10.1.20.2, anycast gw 10.1.20.1 | SVI 10.1.20.3, anycast gw 10.1.20.1 |
| VLAN 30 ↔ VNI 30, VRF BLUE | SVI 10.1.30.2, anycast gw 10.1.30.1 | SVI 10.1.30.3, anycast gw 10.1.30.1 |
| Anycast MAC (both leaves) | 44:38:39:FF:00:AA | 44:38:39:FF:00:AA |

The servers keep their Chapter 01 addresses and gateways; only the leaves change. The spine stays a pure underlay router: it relays EVPN routes but holds no VNIs and no tenant VRFs.

## 3. Integrations

- **Chapter 01's BGP sessions** carry EVPN as a second address family; no new sessions.
- **Chapter 02's RoCE QoS** still applies, as long as the outer VXLAN header keeps the inner packet's DSCP so RoCE stays in priority 3 across the overlay. `nv show nve vxlan` shows the encapsulation DSCP setting; check it in step D.
- **MTU:** VXLAN adds 50 bytes. Cumulus fabric ports default to a 9216-byte MTU, so 1500-byte server frames fit. On real fabrics, keep the underlay MTU above the server MTU + 50.

## 4. Lab

### Step A · Check your release's syntax, and remove Chapter 01's gateways

Three commands changed spelling between Cumulus releases. Ask your switch which one it accepts:

🟦 **Run** (on leaf01)

```bash
nv show system | grep -iE 'build|version'
nv set interface vlan10 ?
```

| What you want | Cumulus 5.16 and earlier | Cumulus 5.17 and later |
|---|---|---|
| put an SVI in a VRF | `nv set interface vlan10 ip vrf RED` | `nv set interface vlan10 vrf RED` |
| anycast gateway address | `nv set interface vlan10 ip vrr address …` | `nv set interface vlan10 ipv4 vrr address …` |
| turn the anycast gateway on | `nv set interface vlan10 ip vrr state up` | `nv set interface vlan10 ipv4 vrr state enabled` |

🟩 **Expected:** the `?` list shows either `ip` only (5.16 and earlier: use the middle column) or `ipv4` and `vrf` (5.17 and later: use the right column). The steps below use the **5.16 spelling**, with the newer one in a comment on the same line.

In Chapter 01 the gateways lived in the default VRF, one per leaf. They move into VRF RED now, so remove the old ones first:

🟦 **Run** (on leaf01)

```bash
nv unset interface vlan10
nv unset interface swp1 bridge domain br_default access
nv config apply -y
```

🟦 **Run** (on leaf02)

```bash
nv unset interface vlan20
nv unset interface swp1 bridge domain br_default access
nv config apply -y
```

🟩 **Expected:** both apply; server01 can no longer reach server02. That's the starting point.

### Step B · VLANs, VNIs and VTEPs on both leaves

🟦 **Run** (on leaf01; on leaf02 use `source address 10.10.10.2`)

```bash
nv set bridge domain br_default vlan 10 vni 10
nv set bridge domain br_default vlan 20 vni 20
nv set bridge domain br_default vlan 30 vni 30
nv set nve vxlan source address 10.10.10.1
nv set nve vxlan arp-nd-suppress enabled
nv set evpn state enabled
nv set vrf default router bgp address-family l2vpn-evpn state enabled
nv set vrf default router bgp neighbor swp51 address-family l2vpn-evpn state enabled
nv config apply -y
```

🟦 **Run** (on spine01)

```bash
nv set vrf default router bgp address-family l2vpn-evpn state enabled
nv set vrf default router bgp neighbor swp1 address-family l2vpn-evpn state enabled
nv set vrf default router bgp neighbor swp2 address-family l2vpn-evpn state enabled
nv config apply -y
```

| Command | What it does | Why |
|---|---|---|
| `bridge domain br_default vlan 10 vni 10` | maps VLAN 10 to L2 VNI 10 | the VLAN becomes a fabric-wide segment |
| `nve vxlan source address 10.10.10.1` | the leaf's VTEP address: its loopback | the outer source IP of every tunnel; already advertised by BGP |
| `nve vxlan arp-nd-suppress enabled` | the leaf answers ARP for remote hosts it learned through EVPN | less flooding across the fabric |
| `evpn state enabled` | turns on the EVPN control plane; an EVPN instance per extended VLAN | only on the leaves (the VTEPs) |
| `… address-family l2vpn-evpn state enabled` | adds EVPN to the existing BGP sessions | the spine needs this too, to pass routes between leaves |

On 5.14 and earlier, `state enabled` is `enable on`, and `arp-nd-suppress enabled` is `on`.

### Step C · Tenant VRFs, L3 VNIs and anycast gateways

🟦 **Run** (on leaf01; on leaf02 use `.3` as the SVI addresses and `router-id 10.10.10.2`, AS 65102)

```bash
nv set system global anycast-mac 44:38:39:FF:00:AA
nv set vrf RED evpn vni 4001
nv set vrf BLUE evpn vni 4002

nv set interface vlan10 vrf RED                        # 5.17+: nv set interface vlan10 vrf RED
nv set interface vlan10 ip address 10.1.10.2/24
nv set interface vlan10 ip vrr address 10.1.10.1/24       # 5.17+: … vlan10 ipv4 vrr address …
nv set interface vlan10 ipv4 vrr state enabled                   # 5.17+: … vlan10 ipv4 vrr state enabled

nv set interface vlan20 vrf RED
nv set interface vlan20 ip address 10.1.20.2/24
nv set interface vlan20 ip vrr address 10.1.20.1/24
nv set interface vlan20 ipv4 vrr state enabled

nv set interface vlan30 vrf BLUE
nv set interface vlan30 ip address 10.1.30.2/24
nv set interface vlan30 ip vrr address 10.1.30.1/24
nv set interface vlan30 ipv4 vrr state enabled

nv set vrf RED router bgp autonomous-system 65101
nv set vrf RED router bgp router-id 10.10.10.1
nv set vrf RED router bgp address-family ipv4-unicast redistribute connected
nv set vrf RED router bgp address-family ipv4-unicast route-export to-evpn
nv set vrf BLUE router bgp autonomous-system 65101
nv set vrf BLUE router bgp router-id 10.10.10.1
nv set vrf BLUE router bgp address-family ipv4-unicast redistribute connected
nv set vrf BLUE router bgp address-family ipv4-unicast route-export to-evpn
nv config diff | head -40
nv config apply -y
```

Then put each server port back into a VLAN:

🟦 **Run**

```bash
# ▶ leaf01
nv set interface swp1 bridge domain br_default access 10
nv config apply -y
# ▶ leaf02
nv set interface swp1 bridge domain br_default access 20
nv config apply -y
```

🟩 **Expected:** apply succeeds on both leaves; `nv show vrf` lists `RED` and `BLUE` besides `default` and `mgmt`; NVUE has created an internal VLAN interface for each L3 VNI (named like `vlan3159_l3`).

| Command | What it does | Why |
|---|---|---|
| `system global anycast-mac …` | the MAC every leaf uses for anycast gateways | servers see one gateway MAC wherever they are; it must match on all leaves |
| `vrf RED evpn vni 4001` | maps tenant RED to L3 VNI 4001; NVUE builds the L3 VNI VLAN and interface | the transit "account" between leaves in symmetric routing; must match on every VTEP |
| `interface vlan10 ip vrf RED` | moves the SVI into tenant RED | the subnet now belongs to RED's routing table |
| `ip address 10.1.10.2/24` + `ip vrr address 10.1.10.1/24` | a unique SVI address per leaf, plus the shared anycast gateway | servers use .1 everywhere; .2/.3 identify each leaf |
| `vrf RED router bgp … route-export to-evpn` | advertises RED's subnets as **type-5** routes | reachability for silent hosts and for external routes |

### Step D · Verify the overlay

🟦 **Run** (on leaf01)

```bash
nv show evpn
nv show nve vxlan
sudo vtysh -c 'show bgp l2vpn evpn summary'
sudo vtysh -c 'show evpn vni'
sudo vtysh -c 'show bgp l2vpn evpn route type multicast'
```

🟩 **Expected:**
- EVPN enabled; VXLAN source address 10.10.10.1
- the EVPN neighbor (swp51) **Established** with prefixes received
- `show evpn vni`: L2 VNIs **10, 20, 30** and L3 VNIs **4001** (VRF RED) and **4002** (VRF BLUE), each with **1** remote VTEP
- type-3 routes from 10.10.10.2 for VNIs 10, 20 and 30: leaf02 has announced itself as a VTEP for each segment

### Step E · Routing inside RED, across the fabric

🟦 **Run**

```bash
# ▶ server01  (VLAN 10, gateway 10.1.10.1 now on both leaves)
ping -c 3 10.1.20.102
traceroute -n 10.1.20.102
# ▶ leaf01
sudo vtysh -c 'show bgp l2vpn evpn route type macip'
sudo vtysh -c 'show ip route vrf RED'
```

🟩 **Expected:**
- the ping succeeds; traceroute shows `10.1.10.1`, then the egress leaf's address in RED, then `10.1.20.102`. The spine doesn't appear: it only carries the VXLAN packet
- type-2 routes for server01's and server02's MACs, **with** their IPs, each carrying two VNIs (the L2 VNI and **4001**)
- in VRF RED: `10.1.20.102/32` learned via EVPN with next hop **10.10.10.2** (leaf02's VTEP), going over the L3 VNI interface

That's **symmetric routing**: leaf01 routes server01's packet into L3 VNI 4001, and leaf02 routes it out into VLAN 20.

### Step F · The same subnet on two leaves (L2 stretch)

Move server02 into VLAN 10 for a moment:

🟦 **Run**

```bash
# ▶ leaf02
nv set interface swp1 bridge domain br_default access 10
nv config apply -y
# ▶ server02
sudo ip addr flush dev eth1
sudo ip addr add 10.1.10.102/24 dev eth1
# ▶ server01
ping -c 3 10.1.10.102
ip neigh show 10.1.10.102
# ▶ leaf01
sudo vtysh -c 'show evpn mac vni 10'
```

🟩 **Expected:** the ping works with **no gateway** involved (same subnet); server01's neighbour table shows server02's real MAC; leaf01 lists server02's MAC in VNI 10 as **remote**, behind VTEP 10.10.10.2. That's pure layer-2 extension over VXLAN.

Put it back:

🟦 **Run**

```bash
# ▶ leaf02
nv set interface swp1 bridge domain br_default access 20
nv config apply -y
# ▶ server02
sudo ip addr flush dev eth1
sudo ip addr add 10.1.20.102/24 dev eth1
sudo ip route replace 10.1.10.0/24 via 10.1.20.1
```

### Step G · Tenant isolation

🟦 **Run**

```bash
# ▶ leaf01
sudo vtysh -c 'show ip route vrf RED' | grep 10.1.30 || echo "no BLUE routes in RED"
sudo vtysh -c 'show ip route vrf BLUE'
sudo vtysh -c 'show bgp l2vpn evpn route type prefix'
# ▶ server01
ping -c 2 -W 1 10.1.30.1
```

🟩 **Expected:** `no BLUE routes in RED`; BLUE has only 10.1.30.0/24; type-5 routes for RED's subnets carry route-targets for RED, BLUE's for BLUE; **server01 can't reach BLUE's gateway**.

The route-targets are the isolation: each VRF imports only routes tagged with its own RT. Cumulus derives them automatically (ASN:VNI) unless you set them. Leaking between tenants is a deliberate route-target import, and the exam likes asking how you would allow it.

### Step H · Save and stop

🟦 **Run** (on each switch)

```bash
nv config save
nv config show -o commands > /tmp/$(hostname)-ch03.txt && wc -l /tmp/$(hostname)-ch03.txt
```

Copy the output to your Mac with the Chapter 01–02 files; Chapter 05 turns all three into templates. Stop the simulation.

## 5. Verify

✅ **Done when:**
- `show evpn vni` on both leaves lists L2 VNIs 10, 20, 30 and L3 VNIs 4001, 4002, each with one remote VTEP
- server01 (VLAN 10) reaches server02 (VLAN 20) through VRF RED, and the route on leaf01 points at VTEP 10.10.10.2
- RED has no route to BLUE's subnet
- you can name the route type behind each of: a remote MAC, a remote VTEP for a VNI, a remote subnet

## 6. Troubleshooting

| You see | Cause | Fix |
|---|---|---|
| `nv set interface vlan10 ip vrr …` rejected | Cumulus 5.17 or later | the right-hand column of step A's table (`ipv4 vrr`, `vrf RED`) |
| EVPN summary shows no neighbors | `l2vpn-evpn` not enabled on the neighbor, or only at the global level | both: `address-family l2vpn-evpn state enabled` globally **and** on the neighbor, on leaves **and** spine |
| `show evpn vni` shows 0 remote VTEPs | type-3 routes not arriving: EVPN off on the other leaf, or the VTEP loopback not reachable in the underlay | `show bgp l2vpn evpn route type multicast`; ping the other loopback (`ping -I 10.10.10.1 10.10.10.2`) |
| L3 VNI shows `Down` | VRF mapping missing on one leaf, or `vrf RED evpn vni` differs between leaves | the same VRF ↔ L3 VNI on every VTEP |
| server can't ping its gateway after the change | the port lost its VLAN in step A, or `vrr state` isn't up | `nv show interface swp1`; `nv show interface vlan10` shows the VRR address |
| routed ping fails, same-subnet ping works | symmetric routing incomplete: L3 VNI missing, or no type-2 routes with IPs | `show evpn vni 4001`; `show bgp l2vpn evpn route type macip` should show IP + two VNIs |
| a duplicate-address warning | the same MAC or IP seen behind two VTEPs, often a leftover address on a server | `show evpn mac vni <vni> duplicate`; clean up the server |

## 7. Self-check

1. A route carries a MAC address, an IP address, VNI 10 and VNI 4001. Which route type, and what does the second VNI tell you? *(type 2; symmetric routing in the VRF whose L3 VNI is 4001)*
2. Why doesn't spine01 need `evpn state enabled` or any VNIs? *(it isn't a VTEP; it only relays EVPN routes in BGP, and forwards VXLAN as ordinary IP)*
3. What would break if leaf02 used `vrf RED evpn vni 5001`? *(the VRF ↔ L3 VNI mapping must match on every VTEP; routed traffic in RED between the leaves would fail)*
4. Name the two settings that must be identical on every leaf for the anycast gateway. *(the gateway IP, `vrr address`, and the anycast MAC)*
5. In asymmetric routing, which leaf routes, and why does Cumulus recommend symmetric instead? *(only the ingress leaf routes, so every leaf needs every VLAN of the tenant; symmetric routes on both ends via the L3 VNI, so each leaf needs only its local VLANs, and it supports multihoming)*
6. How do you let RED reach one BLUE subnet? *(import BLUE's route-target into RED, or leak that prefix between the VRFs)*

## 8. Sources

- [Cumulus Linux 5.19: EVPN basic configuration](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-519/Network-Virtualization/Ethernet-Virtual-Private-Network-EVPN/Basic-Configuration/)
- [Cumulus Linux 5.19: Inter-subnet routing](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-519/Network-Virtualization/Ethernet-Virtual-Private-Network-EVPN/Inter-subnet-Routing/) (symmetric routing, L3 VNI, VRF mapping)
- [Cumulus Linux 5.19: EVPN configuration examples](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-519/Network-Virtualization/Ethernet-Virtual-Private-Network-EVPN/Configuration-Examples/) (`ipv4 vrr`, `vrf RED`, anycast MAC)
- [Cumulus Linux 5.16: Inter-subnet routing](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-516/Network-Virtualization/Ethernet-Virtual-Private-Network-EVPN/Inter-subnet-Routing/)
- [Cumulus Linux 5.9: Virtual Router Redundancy (VRR)](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-59/Layer-2/Virtual-Router-Redundancy-VRR) (`ip vrr` syntax)
- [NVUE reference: EVPN](https://docs.nvidia.com/networking-ethernet-software/nvue-reference/Set-and-Unset-Commands/EVPN) and [BGP EVPN](https://docs.nvidia.com/networking-ethernet-software/nvue-reference/Set-and-Unset-Commands/BGP-EVPN)
- [NX-OS to NVUE EVPN translation](https://docs.nvidia.com/networking-ethernet-software/knowledge-base/Configuration-and-Usage/Network-Configuration/NX-OS-to-NVUE-EVPN) (useful if you think in NX-OS)
