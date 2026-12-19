# Chapter 04 · Seeing the Fabric: Counters, WJH, Telemetry, `cl-resource-query` & NetQ

> **09-NCP-AIN · Week 2 — Operate · Chapter 04 of 10** · ← [Chapter 03 · BGP-EVPN](03-bgp-evpn-multi-tenancy.md) · [Study plan](README.md)

| | |
|---|---|
| **You will build** | The switch's own observability on the Chapter 01–03 fabric: interface counters, **What Just Happened** (WJH) channels, ASIC-monitoring **histograms** and **OpenTelemetry** export, `cl-resource-query`; then a deliberate fault (a dead uplink) traced with those tools from the far side of the fabric. Optional: a separate **NetQ** simulation for fabric-wide `netq check`, `show` and `trace` |
| **Exam domains** | Spectrum Networking 30 % ("diagnose with in-band telemetry and WJH"; "monitor with NetQ") · Troubleshooting 20 % (`cl-resource-query`, WJH) |
| **Where** | the same DSX Air simulation; NetQ in a second, larger one |
| **Time** | 75 min (+ 60 min for the optional NetQ part) |
| **Before you start** | Chapter 03 done; simulation started |

---

## 1. Why this matters

Configuring a fabric is a quarter of the job. The exam, like the job, asks: *a training run slowed down; where in the network?* Cumulus gives you four layers of answer, from "right now on one switch" to "the whole fabric, an hour ago":

| Tool | Answers | Scope | Works in DSX Air? |
|---|---|---|---|
| **counters** (`nv show interface … counters`) | how many packets, errors and drops on this port | one port, now | yes |
| **WJH** (What Just Happened) | *which* packets the ASIC dropped, *why*, and what to do | one switch, last few seconds | configure and show yes; drops need a Spectrum ASIC |
| **ASIC monitoring + OpenTelemetry** | how full each queue was over time (histograms), streamed to a collector | one switch, continuously | configure and show yes; data needs an ASIC |
| **`cl-resource-query`** | how full the ASIC's tables are: routes, MACs, neighbours, ACLs | one switch, now | output on VX is partial |
| **NetQ** | is BGP/EVPN/MTU healthy everywhere, what was it at 03:10, which path does this flow take | the whole fabric, with history | yes, in its own simulation |

The kitchen analogy: counters are the till receipts, WJH is the waiter telling you *which* plate went back and why, histograms are the queue at the pass measured every second, `cl-resource-query` is how much space is left in the fridge, and NetQ is the head chef walking every station with a checklist.

### WJH drop categories (know these cold)

| Channel / trigger | Typical reasons | Usual fix |
|---|---|---|
| **layer-1** (`l1`) | link down, FEC or CRC errors, cable or optic problems | reseat or replace the cable or optic; check speed and FEC settings |
| **forwarding: l2** | ingress VLAN filter, port not in VLAN, STP blocking, source MAC is multicast | VLAN membership, bridge config |
| **forwarding: l3** | TTL expired, blackhole or unresolved route, router interface disabled, unresolved neighbour | routing table, ARP/ND, SVI state |
| **forwarding: tunnel** | VXLAN decap errors, overlay source MAC equals destination | VTEP and VNI config, duplicate MACs |
| **buffer** | tail drop, WRED, port or shared buffer full; latency or congestion over threshold | RoCE QoS (Chapter 02), ECN thresholds, find the hot port |
| **acl** | dropped by an ACL rule | the rule, or the traffic |

WJH runs by default on Cumulus; each drop comes with a **recommended action**, and NetQ can collect WJH drops from every switch.

## 2. Where each tool looks

```mermaid
flowchart LR
  subgraph SW["leaf01 (Cumulus Linux on Spectrum)"]
    ASIC["Spectrum ASIC<br/>queues · tables · drops"]
    WJH["WJH agent<br/>drop reason + action"]
    AM["asic-monitor<br/>histograms · HFT"]
    CNT["counters<br/>nv show interface"]
    RQ["cl-resource-query<br/>table usage"]
    NA["NetQ agent"]
    ASIC --> WJH
    ASIC --> AM
    ASIC --> CNT
    ASIC --> RQ
  end
  AM -->|"OTLP / gNMI"| COL["collector<br/>(Prometheus, Grafana…)"]
  WJH --> NA
  CNT --> NA
  NA -->|"port 31980"| NQ["NetQ server<br/>check · show · trace · history"]
  classDef gpu fill:#e8f5d0,stroke:#76b900,stroke-width:2px,color:#000
  classDef k8s fill:#dbe9ff,stroke:#1f6feb,stroke-width:2px,color:#000
  classDef ext fill:#f6f8fa,stroke:#57606a,color:#000
  class ASIC gpu
  class WJH,AM,CNT,RQ,NA k8s
  class COL,NQ ext
```

## 3. Integrations

- **Your lab's Prometheus/Grafana** (02-Kubernetes observability) is the kind of collector OpenTelemetry export feeds on real switches; the dashboards from Chapter 16 of 03-DeepSeek are the GPU half of the same picture.
- **Chapter 07** reuses this chapter's tools in a by-symptom drill, together with the InfiniBand ones.

## 4. Lab

### Step A · Counters: the first thing to look at

🟦 **Run** (on leaf01)

```bash
nv show interface swp51 counters
nv show interface swp1 counters
nv show interface swp51 link
```

🟩 **Expected:** rx and tx packet and byte counters climbing on both ports, and the error and drop counters at or near 0; the link view shows the port up, its speed and MTU (9216 by default).

| Command | What it does | Why |
|---|---|---|
| `nv show interface swp51 counters` | packets, bytes, errors and drops on one port | the first check for any "slow" or "lossy" complaint |
| `nv show interface swp51 link` | state, speed, MTU, auto-negotiation | most layer-1 and MTU problems are visible here |

### Step B · WJH: configure the channels and read the drops

🟦 **Run** (on leaf01)

```bash
nv show system wjh
nv show system wjh channel
nv set system wjh channel forwarding trigger l2
nv set system wjh channel forwarding trigger l3
nv set system wjh channel forwarding trigger tunnel
nv set system wjh channel layer-1 trigger l1
nv set system wjh channel buffer trigger buffer
nv config apply -y
nv show system wjh channel forwarding
nv show system wjh packet-buffer
```

🟩 **Expected:** WJH shown enabled (it's on by default); three channels, **forwarding**, **layer-1** and **buffer**, with their triggers; `packet-buffer` lists recent drops with a **reason** and a **recommended action**. In DSX Air it's empty or the agent reports no ASIC: the VX switch has no Spectrum drop engine. On hardware this is the command you run first when someone says "packets are disappearing".

| Command | What it does | Why |
|---|---|---|
| `nv set system wjh channel forwarding trigger l3` | adds layer-3 drops to the forwarding channel | channels group drop types; you choose what each one reports |
| `nv set system wjh channel buffer trigger buffer` | a separate channel for buffer (congestion) drops | the RoCE-relevant one: tail drops and WRED |
| `nv show system wjh packet-buffer` | the recent drops with reason, severity and recommended action | WJH's main output |

On Cumulus 5.18 and later the agent is `nv-wjh.service`; on 5.17 and earlier it's `what-just-happened.service`. Newer releases also add **drop filters** (only report drops for one IP or drop reason) and **latency and congestion thresholds** per traffic class.

### Step C · ASIC monitoring: histograms and OpenTelemetry export

Histograms sample a queue's depth many times a second and count how often it fell in each size bin: the picture of microbursts that counters average away.

🟦 **Run** (on leaf01)

```bash
nv set system telemetry state enabled
nv set interface swp51 telemetry histogram egress-buffer traffic-class 3
nv set system telemetry export otlp state enabled
nv set system telemetry histogram export state enabled
nv config apply -y
nv show system telemetry
nv show interface swp51 telemetry histogram egress-buffer
nv set system telemetry export otlp ?
```

🟩 **Expected:** telemetry enabled; an egress-buffer histogram configured on swp51 for **traffic class 3** (RoCE, from Chapter 02); OTLP export enabled; the last line lists the destination options. A destination is where a real switch would stream to (an OpenTelemetry collector feeding Prometheus or similar). In Air the histogram has no samples, because nothing measures a virtual queue.

| Command | What it does | Why |
|---|---|---|
| `nv set system telemetry state enabled` | starts the ASIC monitoring service (histograms and high-frequency telemetry) | nothing is collected until this is on |
| `… swp51 telemetry histogram egress-buffer traffic-class 3` | measures the RoCE egress queue on the uplink | where congestion shows first in an AI fabric |
| `nv set system telemetry export otlp state enabled` | streams metrics over OpenTelemetry | gets the data off the switch into your monitoring |
| `… histogram export state enabled` | includes histogram data in that stream | otherwise only interface statistics are exported |

On the exam, "in-band telemetry" also means Spectrum-X's own loop: switches signal congestion inside the traffic (ECN marks, CNPs, and on Spectrum-X additional telemetry to the SuperNIC), and the NIC adapts in microseconds. What you configured here is the **out-of-band** view for people and dashboards.

### Step D · `cl-resource-query`: how full is the ASIC?

🟦 **Run** (on leaf01, then spine01)

```bash
sudo cl-resource-query
```

🟩 **Expected:** a table of hardware resources (IPv4 and IPv6 host and route entries, MAC entries, ECMP next hops, ACL entries…) with **used / max** and a percentage. On Cumulus VX expect zeros, a short list or a message that the platform has no ASIC; read a real example in the docs and note which line you'd watch for each of these: lots of EVPN hosts (MAC and host entries), a big routing table (route entries), many ECMP paths (next-hop groups).

The question this answers: *the configuration is right, so why aren't new routes or MACs programmed?* When a table is full, the control plane still learns entries but the ASIC can't hold them, and traffic to them falls back to the CPU or drops.

### Step E · A real fault, traced from the far side

Break leaf02's only uplink, and find it from leaf01 without logging into leaf02:

🟦 **Run**

```bash
# ▶ leaf02
nv set interface swp51 link state down
nv config apply -y
# ▶ leaf01
nv show vrf default router bgp neighbor
sudo vtysh -c 'show evpn vni'
sudo vtysh -c 'show bgp l2vpn evpn route type multicast'
sudo vtysh -c 'show ip route vrf RED' | grep 10.1.20
# ▶ spine01
nv show interface swp2 link
nv show vrf default router bgp neighbor
# ▶ server01
ping -c 2 -W 1 10.1.20.102
```

🟩 **Expected, as a chain of evidence:**
- leaf01's BGP session to the spine is still **Established**, so leaf01 itself is fine
- `show evpn vni` now shows **0 remote VTEPs** for VNIs 10, 20 and 30, and the type-3 routes from 10.10.10.2 are gone
- VRF RED has lost `10.1.20.0/24` and server02's host route
- on spine01, **swp2 is down** and the neighbor on swp2 isn't Established
- server01's ping fails

That's the method: start from the symptom (ping), look at the overlay (remote VTEP gone), then the underlay (session down), and the spine tells you which link. Restore it:

🟦 **Run**

```bash
# ▶ leaf02
nv unset interface swp51 link state
nv config apply -y
# ▶ server01  (after ~30 s)
ping -c 3 10.1.20.102
```

🟩 **Expected:** BGP and EVPN return within seconds, and the ping succeeds.

On real hardware the same fault leaves fingerprints in the tools above: the **layer-1** WJH channel records the link-down drops, the port's counters stop, and NetQ raises a BGP session event and fails `netq check bgp`.

### Step F · Save and stop

🟦 **Run** (on leaf01)

```bash
nv config save
nv config show -o commands | grep -E 'wjh|telemetry'
```

Copy the lines to your Mac with the earlier chapters' output, and stop the simulation.

### Step G (optional) · NetQ: the fabric-wide view

NetQ needs a **NetQ server** in the simulation, and DSX Air can't add nodes to a simulation that has already started. So it's a second simulation, and a large one: NVIDIA's guide gives the NetQ server **16 vCPUs, 64 GB of memory and 500 GB of disk**. Check your credit balance first; stop it as soon as you're done.

1. Follow NVIDIA's [Create a NetQ Simulation in DSX Air](https://docs.nvidia.com/networking-ethernet-software/cumulus-netq-53/More-Documents/Create-a-NetQ-Simulation-in-DSX-Air/): build a small topology, export it as JSON, add the `netq-master` node, and create the simulation with the ZTP script the guide provides.
2. On each switch, point the agent at the server:

🟦 **Run** (on each switch, after NetQ has fully booted)

```bash
netq config add agent server netq-master port 31980 vrf mgmt && netq config restart agent
```

3. Then, from any switch:

🟦 **Run**

```bash
netq show agents
netq check agents
netq check bgp
netq check evpn
netq check mtu
netq show bgp
netq show evpn
netq show wjh-drop
netq trace <server-ip> from <leaf> vrf <vrf>
netq check bgp around 30m
```

🟩 **Expected:** every agent **Fresh**; each `check` prints a summary (total, checked, failed and warning nodes) and the tests it ran; `trace` lists every path between the two points and flags any break; `around 30m` re-runs the same check against the state from half an hour ago.

| Command | What it does | Why |
|---|---|---|
| `netq show agents` / `check agents` | which switches report, and whether they're **fresh** or **rotten** (silent for 2 minutes) | a rotten agent means missing data, not a healthy switch |
| `netq check bgp` / `evpn` / `mtu` | runs NetQ's validation tests across every switch | one command instead of logging into each switch |
| `netq show wjh-drop` | WJH drops collected from the whole fabric | finds which switch is dropping, not just whether one is |
| `netq trace … from …` | every path between two endpoints, with breaks | the fabric-wide traceroute |
| `… around 30m` / `between` | the same check or show at an earlier time | NetQ keeps history; "what changed at 03:10?" |

If you skip the NetQ simulation, still learn the four command families (`check`, `show`, `config`, `trace`), what **fresh** and **rotten** mean, and the `around` / `between` time options; the exam tests the ideas, not the UI.

## 5. Verify

✅ **Done when:**
- WJH has forwarding, layer-1 and buffer channels configured on leaf01, and you can name the reasons each one reports
- an egress-buffer histogram is configured for traffic class 3 on swp51, and OTLP export is enabled
- you've run `cl-resource-query` and can say which line you'd watch for EVPN hosts, for routes, and for ECMP
- you traced step E's dead link from leaf01 and spine01, in the order symptom → overlay → underlay → link
- (optional) `netq check bgp` and `netq check evpn` pass, and you've run one `netq trace`

## 6. Troubleshooting

| You see | Cause | Fix |
|---|---|---|
| `nv show system wjh packet-buffer` empty or an error | no Spectrum ASIC in Cumulus VX | expected in Air; read the sample output in the WJH docs |
| a WJH `trigger` value rejected | the trigger names differ by release | `nv set system wjh channel forwarding trigger ?` |
| telemetry commands rejected | older release: before 5.12 the global settings lived under `nv set service telemetry` | use the docs for your exact version |
| `cl-resource-query` prints little or nothing | VX has no ASIC tables | expected in Air |
| after step E, BGP doesn't come back | `link state down` still set | `nv show interface swp51 link`; `nv unset interface swp51 link state` and apply |
| NetQ agents **rotten** | wrong server name, VRF or port in the agent config, or NetQ still booting | `sudo netq config show agent`; the command in step G uses VRF `mgmt` and port 31980 |
| NetQ simulation won't start | not enough credits or resources for the 16-vCPU server | check the balance; stop other simulations |

## 7. Self-check

1. Which WJH channel would show drops caused by a full RoCE queue, and what's the usual fix? *(the buffer channel; tail drop or WRED. Check RoCE QoS and ECN thresholds, and find the hot port)*
2. Counters say an uplink is only 40 % utilised on average, but RoCE flows see latency spikes. Which tool shows why? *(an egress-buffer histogram on that port and traffic class: microbursts that averages hide)*
3. `cl-resource-query` shows the MAC table at 99 %. What happens to new hosts? *(the control plane learns them, but the ASIC can't install them, so their traffic isn't forwarded in hardware)*
4. What does a **rotten** NetQ agent mean? *(it hasn't reported for about two minutes; NetQ has no current data for that switch)*
5. Which NetQ option answers "was BGP healthy an hour ago"? *(`around 1h`, or `between` for a range)*
6. In step E, why did leaf01 lose the routes to VLAN 20 even though its own uplink was up? *(leaf02's VTEP became unreachable, so its type-2, type-3 and type-5 routes were withdrawn)*

## 8. Sources

- [Cumulus Linux 5.19: What Just Happened](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-519/Monitoring-and-Troubleshooting/Network-Troubleshooting/Mellanox-WJH/) (channels, triggers, drop filters, thresholds)
- [NVUE reference: WJH show commands](https://docs.nvidia.com/networking-ethernet-software/nvue-reference/Show-Commands/WJH) and [set commands](https://docs.nvidia.com/networking-ethernet-software/nvue-reference/Set-and-Unset-Commands/WJH)
- [Cumulus Linux 5.19: ASIC monitoring](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-519/Monitoring-and-Troubleshooting/ASIC-Monitoring/) (histograms, high-frequency telemetry)
- [Cumulus Linux 5.15: Open Telemetry export](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-515/Monitoring-and-Troubleshooting/Open-Telemetry-Export)
- [NVUE reference: telemetry (set)](https://docs.nvidia.com/networking-ethernet-software/nvue-reference/Set-and-Unset-Commands/Telemetry) and [(show)](https://docs.nvidia.com/networking-ethernet-software/nvue-reference/Show-Commands/Telemetry)
- [NetQ 5.3: Create a NetQ simulation in DSX Air](https://docs.nvidia.com/networking-ethernet-software/cumulus-netq-53/More-Documents/Create-a-NetQ-Simulation-in-DSX-Air/)
- [NetQ 5.3: command line overview](https://docs.nvidia.com/networking-ethernet-software/cumulus-netq-53/NetQ-Overview/NetQ-Command-Line-Overview/) and [check reference](https://docs.nvidia.com/networking-ethernet-software/cumulus-netq-53/More-Documents/NetQ-CLI-Reference-Manual/check/)
