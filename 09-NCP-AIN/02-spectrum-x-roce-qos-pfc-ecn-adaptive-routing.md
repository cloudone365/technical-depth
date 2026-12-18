# Chapter 02 · Spectrum-X for RoCE: QoS, PFC, ECN & Adaptive Routing

> **09-NCP-AIN · Week 1 — Ethernet · Chapter 02 of 10** · ← [Chapter 01 · Cumulus Linux & NVUE](01-cumulus-linux-and-nvue-on-dsx-air.md) · [Study plan](README.md) · [Chapter 03 · BGP-EVPN](03-bgp-evpn-multi-tenancy.md) →

| | |
|---|---|
| **You will build** | RoCE QoS on the Chapter 01 fabric: lossless mode (PFC + ECN) on all three switches, read field by field; a switch to lossy mode and back to see exactly what PFC adds; adaptive routing on the fabric links; then the host side on the Spark's ConnectX-7, to see the settings that must match the switch |
| **Exam domains** | Spectrum Networking 30 % ("configure Spectrum-X switches for RoCE"; "enable and verify QoS, ECN, PFC, adaptive routing") · Troubleshooting 20 % (reading QoS state) |
| **Where** | the Chapter 01 simulation in DSX Air, plus dgx-spark-1 (read-only) |
| **Time** | 75 min |
| **Before you start** | Chapter 01 done; its simulation **started** again in DSX Air. Note the Cumulus version (`nv show system`): commands below use the syntax of 5.15 and later |

---

## 1. Why this matters

GPU-to-GPU traffic in an AI fabric is **RDMA**: the NIC reads and writes the other server's memory directly, without either CPU touching the data. On Ethernet that's **RoCEv2**, RDMA packets inside UDP (port 4791). RDMA was designed for InfiniBand, a network that doesn't drop packets, so RoCE performs badly when packets are lost: one drop can stall a whole transfer while it's resent.

So the switches have to manage congestion before it turns into drops. Three mechanisms do that, and the exam asks about all three:

| Mechanism | What it does | Analogy |
|---|---|---|
| **ECN** (Explicit Congestion Notification) | when a queue passes a threshold, the switch marks packets instead of dropping them; the receiving NIC sends a **CNP** (congestion notification packet) back, and the sender slows down (DCQCN) | a "traffic ahead" sign that makes drivers ease off early |
| **PFC** (Priority Flow Control) | when a buffer is nearly full, the switch tells the upstream port to **pause one priority** (here priority 3) for a moment | a ramp meter that briefly holds one lane, while the other lanes keep moving |
| **Adaptive routing** | instead of hashing each flow onto one fixed path, the switch picks the **least-loaded** uplink per packet | a GPS that reroutes each car around the jam, not just each street |

ECN is the first line of defence; PFC is the safety net that guarantees "no drop" when ECN reacts too slowly. A fabric with both is **lossless RoCE**; one with ECN only is **lossy RoCE**.

**Spectrum-X** is NVIDIA's name for the combination: Spectrum-4 switches with these features tuned together, **plus** SuperNICs (BlueField-3 or ConnectX-8) on the servers. Adaptive routing delivers packets of one flow out of order, and the SuperNIC puts them back in order. That's why the switch and the NIC are sold, and tested, as one platform.

## 2. How a RoCE packet is classified

```mermaid
flowchart LR
  P["RoCE packet<br/>DSCP 26"] --> T["trust DSCP<br/>(port trust mode)"]
  C["CNP packet<br/>DSCP 48"] --> T
  T -->|"DSCP 26 → switch priority 3"| SP3["traffic class 3<br/>RoCE · lossless pool<br/>PFC on · ECN marking"]
  T -->|"DSCP 48 → switch priority 6"| SP6["traffic class 6<br/>CNP · strict priority"]
  T -->|"everything else → priority 0"| SP0["traffic class 0<br/>normal traffic"]
  classDef gpu fill:#e8f5d0,stroke:#76b900,stroke-width:2px,color:#000
  classDef k8s fill:#dbe9ff,stroke:#1f6feb,stroke-width:2px,color:#000
  classDef ext fill:#f6f8fa,stroke:#57606a,color:#000
  class SP3 gpu
  class SP6 k8s
  class P,C,T,SP0 ext
```

The numbers to remember are the defaults Cumulus Linux applies with one command, `nv set qos roce`:

| Setting | Lossless (default) | Lossy |
|---|---|---|
| Port trust | DSCP / PCP | DSCP / PCP |
| RoCE | switch priority 3 → traffic class 3 | same |
| CNP | switch priority 6 → traffic class 6, **strict** | same |
| Scheduling (ETS) | TC 6 strict; TC 3 weighted 50 % | same |
| ECN marking on TC 3 | yes | yes |
| PFC on priority 3 | **yes** | **no** |
| Lossless buffer pool for priority 3 | **yes** | **no** |
| LLDP application TLV advertising RoCE (UDP 4791, priority 3) | yes | yes |

Everything else in RoCE QoS on Cumulus is a variation on this table: a single shared buffer pool (`lossless-single-ipool`), a lossy mode with packet trimming across several traffic classes (`lossy-multi-tc`), or a data-center-interconnect mix (`dci-1`).

**What a virtual switch can and can't show.** DSX Air runs Cumulus VX: the same NVUE model and configuration, but no Spectrum ASIC. You can configure all of this and read it back with `nv show`; buffers, PFC pause frames, ECN marks and adaptive-routing decisions don't happen, because there's no hardware forwarding real traffic. That's what the exam's configuration and verification questions need. Where output shows `operational` values, Air may leave them empty or partial; the `applied` column is what you configured.

## 3. Integrations

- **The Spark's ConnectX-7** is the host end of the same agreement: it must mark RoCE with DSCP 26, honour PFC on priority 3, and run ECN/DCQCN. [01-Ansible Chapter 14](../01-Ansible/14-rocev2-qos-and-nccl.md) sets exactly that with `14.1-roce-qos.yml`; step F here only reads it.
- **Chapter 04** watches the result: NetQ, telemetry histograms, WJH.
- **Chapter 05** turns this chapter's `nv set` lines into a template.

## 4. Lab

### Step A · Baseline: no RoCE configuration yet

🟦 **Run** (on leaf01, via the oob-mgmt-server)

```bash
nv show system | head -5
nv show qos roce
nv show qos mapping default-global dscp 26
```

🟩 **Expected:** the Cumulus version; `nv show qos roce` shows RoCE not configured (no mode, or an empty table); DSCP 26 maps to a default switch priority that is **not** 3.

### Step B · Turn on lossless RoCE

🟦 **Run** (on spine01, leaf01 and leaf02)

```bash
nv set qos roce
nv config diff
nv config apply -y
nv config save
```

🟩 **Expected:** the diff is a single `qos: roce:` block; apply succeeds on each switch. That one line generates trust, mapping, buffers, PFC, ECN and scheduling: the table in §2.

| Command | What it does | Why |
|---|---|---|
| `nv set qos roce` | enables RoCE in the default mode, **lossless** (equivalent to `nv set qos roce mode lossless`) | NVIDIA's validated settings in one step; RoCE is meant to be configured only through NVUE |
| `nv config diff` | shows that NVUE stores the intent (one line), not the hundreds of generated values | what you'd template in chapter 05 |
| `nv config apply -y` | programs the switch | in hardware, this rebuilds buffer pools; on a live fabric, a change window |

### Step C · Read the RoCE state, field by field

🟦 **Run** (on leaf01)

```bash
nv show qos roce
nv show interface swp51 qos roce status
nv show qos mapping default-global dscp 26
nv show qos mapping default-global dscp 48
```

🟩 **Expected:** in `nv show qos roce`:
- `mode` **lossless**
- under `pfc`: `pfc-priority` **3**, rx and tx enabled
- under `congestion-control`: `congestion-mode` **ECN**, an enabled traffic class list that includes **3**, and a min/max threshold pair
- `trust-mode` **pcp,dscp**
- a PCP/DSCP → switch-priority table where DSCP 26 lands on priority 3 and DSCP 48 on priority 6
- a buffer-pool table with a **roce-reserved** pool for priority 3

Fill in this table from your own output; the exam asks for exactly these values:

| Field | Your value |
|---|---|
| RoCE mode | |
| PFC priority | |
| ECN enabled traffic classes | |
| ECN min / max threshold | |
| DSCP → switch priority for RoCE | |
| DSCP → switch priority for CNP | |
| Pool that holds priority 3 | |

| Command | What it does | Why |
|---|---|---|
| `nv show qos roce` | the whole RoCE configuration, with operational and applied columns | the single most useful RoCE verification command |
| `nv show interface swp51 qos roce status` | the same, as programmed on one port | proves the global setting reached the fabric link |
| `nv show qos mapping default-global dscp 26` | which switch priority DSCP 26 maps to | checks classification, the first step in §2 |

### Step D · Lossy vs lossless: see exactly what PFC adds

🟦 **Run** (on leaf01)

```bash
nv set qos roce mode lossy
nv config diff
nv config apply -y
nv show qos roce
```

🟩 **Expected:** the diff changes only `mode`; afterwards `nv show qos roce` shows **no PFC priority** while **ECN stays enabled** and the DSCP mappings stay the same. That's the whole difference between lossy and lossless RoCE: ECN alone, or ECN plus PFC.

Switch back:

🟦 **Run** (on leaf01)

```bash
nv set qos roce mode lossless
nv config apply -y
nv show qos roce | head -12
```

🟩 **Expected:** `pfc-priority 3` is back. `mode lossless` has to be set explicitly here: once a switch has been put in lossy mode, a plain `nv set qos roce` doesn't change the mode.

**Why the choice matters:** PFC guarantees no drops, but a pause can spread upstream (head-of-line blocking, and in bad cases a pause storm or deadlock). Lossy RoCE avoids that by relying on ECN and on NICs that recover quickly from the occasional drop. Spectrum-X's validated design is lossless; lossy with packet trimming is the newer option for very large fabrics. Know both.

### Step E · Adaptive routing on the fabric links

Adaptive routing is turned on globally, then per port. It applies only to the ports that carry spread traffic: here the leaf uplinks and the spine downlinks. It isn't supported on SVIs, bonds, bond members or layer-3 subinterfaces.

🟦 **Run** (on leaf01 and leaf02)

```bash
nv set router adaptive-routing state enabled
nv set interface swp51 router adaptive-routing state enabled
nv config apply -y
```

🟦 **Run** (on spine01)

```bash
nv set router adaptive-routing state enabled
nv set interface swp1,swp2 router adaptive-routing state enabled
nv config apply -y
nv show router adaptive-routing
nv show interface swp1 router adaptive-routing
```

🟩 **Expected:** apply succeeds (in hardware NVUE reloads the forwarding daemon, `switchd`, which briefly interrupts traffic; do it in a change window); `nv show router adaptive-routing` shows it enabled; the interface view shows it enabled with a **link-utilization-threshold**.

| Command | What it does | Why |
|---|---|---|
| `nv set router adaptive-routing state enabled` | enables adaptive routing on the switch | nothing happens per port until this is on |
| `nv set interface swp51 router adaptive-routing state enabled` | lets this port take part in per-packet path choice | AR applies only where there's a choice of paths: the fabric links |
| `nv show interface swp1 router adaptive-routing` | per-port state and the utilisation threshold | the verification the exam expects |

On Cumulus 5.14 and earlier the same commands use `enable on` instead of `state enabled`.

With two leaves and one spine there's only one path between any two servers, so adaptive routing has nothing to choose between here; the point is to learn the configuration. In a real fabric with several spines, it's what keeps large GPU flows from colliding on one uplink while another sits idle.

### Step F · The host side, on the Spark (read-only)

The switch settings only work if the NIC agrees: RoCE marked DSCP 26, PFC on priority 3, ECN on. Look at what the Spark's ConnectX-7 has now:

🟦 **Run**

```bash
# ▶ MacBook
ssh dgx-spark-1 'ofed_info -s 2>/dev/null; dpkg -l | grep -iE "^ii +(doca-|mlnx-)" | awk "{print \$2, \$3}" | head -8'
ssh dgx-spark-1 'rdma link; ip -br link | grep -E "^enp1s0|^enP2p1s0"'
ssh dgx-spark-1 'for i in $(ls /sys/class/net | grep -E "^enp1s0f[01]np[01]$"); do echo "== $i"; mlnx_qos -i $i 2>/dev/null | grep -E "trust state|enabled|buffer" | head -6; cat /sys/class/net/$i/ecn/roce_np/enable/3 2>/dev/null; done'
```

🟩 **Expected:**
- a DOCA / MLNX driver version and the DOCA packages present: this is the "install NVIDIA DOCA" blueprint line. If the list is empty, DGX OS is using the inbox driver, and the DOCA host install is a separate step (NVIDIA's DOCA installation guide)
- the RDMA devices (`rocep1s0f0`, …) mapped to their network interfaces
- for each CX-7 port: the **trust state** (`pcp` by default, `dscp` after 01-Ansible 14.1), the PFC **enabled** vector (all `0` by default), and `1` or `0` for ECN on priority 3

| Switch side (lossless) | Host side must match | Where it's set on the Spark |
|---|---|---|
| trust DSCP, DSCP 26 → priority 3 | NIC trust **dscp**, RoCE traffic sent with DSCP 26 | `mlnx_qos --trust dscp`; RoCE ToS via `cma_roce_tos` |
| PFC on priority 3 | `--pfc 0,0,0,1,0,0,0,0` | `mlnx_qos` |
| ECN marking on TC 3, CNP on DSCP 48 | ECN reaction point and notification point enabled on priority 3 | `/sys/class/net/<if>/ecn/roce_rp/` and `roce_np/` |

If you want the host side matching, run `01-Ansible` playbook **14.1 RoCE QoS** from Semaphore: it applies exactly this column, runtime only. With no switch or second Spark on the other end of the cable, nothing changes in practice; it's the configuration that matters for the exam.

### Step G · Save and stop

🟦 **Run** (on each switch)

```bash
nv config save
nv config show -o commands | grep -E 'qos|adaptive'
```

🟩 **Expected:** the RoCE and adaptive-routing lines; copy them to your Mac next to the Chapter 01 output. Then stop the simulation in DSX Air.

## 5. Verify

✅ **Done when:**
- all three switches show RoCE **lossless** with PFC priority 3 and ECN on traffic class 3
- adaptive routing is enabled globally and on swp51 (leaves) and swp1–swp2 (spine)
- you've filled the step C table from your own output
- you can say what changes, and what doesn't, between lossy and lossless mode

## 6. Troubleshooting

| You see | Cause | Fix |
|---|---|---|
| `nv set router adaptive-routing state enabled` rejected | Cumulus 5.14 or earlier | use `nv set router adaptive-routing enable on` (and `enable on` on the interface) |
| AR rejected on an interface | the port is an SVI, bond, bond member or subinterface | enable it on the physical fabric ports only |
| `operational` column empty in `nv show qos roce` | Cumulus VX has no ASIC to report from | read the `applied` column; on hardware both match |
| still lossy after `nv set qos roce` | the switch had been put in lossy mode; a plain `nv set qos roce` keeps the mode | `nv set qos roce mode lossless` |
| on hardware: RoCE traffic lands in traffic class 0 | the host isn't marking DSCP 26, or the port trusts PCP only | check the NIC's trust and ToS (step F); `nv show qos mapping default-global dscp 26` |
| on hardware: PFC pause counters climbing everywhere | congestion spreading upstream (a pause storm), often a slow receiver or ECN thresholds too high | chapter 04: find the source with telemetry and WJH; consider the PFC watchdog |
| `mlnx_qos: command not found` on the Spark | DOCA/MLNX user tools not installed | install the DOCA host packages for your DGX OS release (NVIDIA DOCA installation guide); 01-Ansible 14.1 checks for this too |

## 7. Self-check

1. Which two settings does lossless RoCE add on top of lossy RoCE? *(PFC on switch priority 3, and the dedicated lossless buffer pool for it)*
2. Which DSCP values and switch priorities does Cumulus use by default for RoCE and for CNPs, and how is the CNP class scheduled? *(RoCE DSCP 26 → priority 3; CNP DSCP 48 → priority 6, strict priority)*
3. An ECN-marked packet reaches the receiver. What happens next? *(the receiving NIC sends a CNP to the sender, whose NIC lowers its rate: DCQCN)*
4. Why does adaptive routing need a SuperNIC at the receiving end? *(packets of one flow arrive out of order; the SuperNIC reorders them before the application sees them)*
5. Why isn't adaptive routing configured on the server-facing port swp1? *(there's only one path to a directly attached server; AR needs a choice between equal paths, so it goes on the fabric uplinks and spine downlinks)*
6. What does `nv show qos roce` show you that `nv config diff` doesn't? *(the generated values: buffer pools, thresholds and mappings; the diff only shows the one-line intent)*

## 8. Sources

- [Cumulus Linux 5.19: RDMA over Converged Ethernet (RoCE)](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-519/Layer-1-and-Switch-Ports/Quality-of-Service/RDMA-over-Converged-Ethernet-RoCE/) (modes, defaults, verification)
- [Cumulus Linux 5.16: RDMA over Converged Ethernet (RoCE)](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-516/Layer-1-and-Switch-Ports/Quality-of-Service/RDMA-over-Converged-Ethernet-RoCE/) (sample `nv show qos roce` output)
- [Cumulus Linux 5.19: Quality of Service](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-519/Layer-1-and-Switch-Ports/Quality-of-Service/) (trust, DSCP and PCP mapping)
- [NVUE reference: adaptive routing (set)](https://docs.nvidia.com/networking-ethernet-software/nvue-reference/Set-and-Unset-Commands/Adaptive-Routing) and [(show)](https://docs.nvidia.com/networking-ethernet-software/nvue-reference/Show-Commands/Adaptive-Routing)
- [Cumulus Linux 5.19: Profile-based configuration](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-519/System-Configuration/Profile-Based-Configuration/) (`do-spx`: the Beta one-command Spectrum-X leaf/spine profile, which applies RoCE lossless and adaptive routing for you)
