# Chapter 01 · Cumulus Linux & NVUE on DSX Air: Your First Leaf/Spine Fabric

> **09-NCP-AIN · Week 1 — Ethernet · Chapter 01 of 10** · ← [Study plan](README.md) · [Chapter 02 · Spectrum-X for RoCE](02-spectrum-x-roce-qos-pfc-ecn-adaptive-routing.md) →

| | |
|---|---|
| **You will build** | A five-node fabric in NVIDIA DSX Air (one spine, two leaves, two servers), configured from empty with NVUE: loopbacks, switch ports, an access VLAN and gateway per leaf, and **BGP unnumbered** between leaves and spine, until server01 pings server02 across the fabric. Then the NVUE config lifecycle: pending, diff, apply, save, history, roll back |
| **Exam domains** | Spectrum Networking 30 % ("use NVIDIA Air to simulate networks"; the base every later Spectrum topic builds on) · Automation 10 % (the NVUE object model that templates and Ansible drive) |
| **Where** | DSX Air in the browser, and SSH from the MacBook |
| **Time** | 90 min |
| **Cost** | DSX Air trial credits for 5 nodes + the out-of-band pair while the simulation runs; stop it at the end (§5 step H) |

---

## 1. Why this matters

Spectrum-X is NVIDIA's Ethernet for AI fabrics, and the switch operating system on it is **Cumulus Linux**: a Debian-based Linux where every switch port is a Linux interface (`swp1`, `swp2`, …) and routing runs in FRR. You configure it with **NVUE** (`nv` commands), an object model of the whole switch. NVUE is also the API the automation chapter drives, so the habits from this chapter carry through the rest of the exam.

Three ideas carry most of the Ethernet half of the exam:

| Idea | In one line | Where it comes back |
|---|---|---|
| **NVUE revisions** | changes go into a *pending* revision; nothing touches the switch until `nv config apply` | every chapter; chapter 05 builds config files and templates from the same model |
| **BGP unnumbered** | leaves and spines peer over IPv6 link-local addresses on the cable itself, so fabric links need no IP plan | chapter 03 adds EVPN on top of exactly these sessions |
| **Leaf/spine, one ASN per leaf** | every leaf has its own private ASN, the spine another; eBGP everywhere | the layout of real AI fabrics (chapter 09), at much larger scale |

## 2. The fabric you will build

```mermaid
flowchart TB
  SP["spine01<br/>lo 10.10.10.101 · AS 65199"]
  L1["leaf01<br/>lo 10.10.10.1 · AS 65101<br/>vlan10 gateway 10.1.10.1/24"]
  L2["leaf02<br/>lo 10.10.10.2 · AS 65102<br/>vlan20 gateway 10.1.20.1/24"]
  S1["server01<br/>10.1.10.101/24"]
  S2["server02<br/>10.1.20.102/24"]
  SP ---|"swp1 ↔ swp51<br/>BGP unnumbered"| L1
  SP ---|"swp2 ↔ swp51<br/>BGP unnumbered"| L2
  L1 ---|"swp1 ↔ eth1<br/>access VLAN 10"| S1
  L2 ---|"swp1 ↔ eth1<br/>access VLAN 20"| S2
  classDef k8s fill:#dbe9ff,stroke:#1f6feb,stroke-width:2px,color:#000
  classDef ext fill:#f6f8fa,stroke:#57606a,color:#000
  class SP,L1,L2 k8s
  class S1,S2 ext
```

Not drawn: DSX Air's **out-of-band network**. With it enabled, Air adds an `oob-mgmt-server` (Ubuntu, `192.168.200.1`) and an `oob-mgmt-switch`, and connects every node's management port (`eth0`) to them. The oob-mgmt-server is your way in: SSH reaches it from the Internet, and from there `ssh leaf01` works by name.

| Plan | leaf01 | leaf02 | spine01 |
|---|---|---|---|
| Loopback (router ID) | 10.10.10.1/32 | 10.10.10.2/32 | 10.10.10.101/32 |
| ASN | 65101 | 65102 | 65199 |
| Uplink / downlinks | swp51 → spine | swp51 → spine | swp1 → leaf01, swp2 → leaf02 |
| Server port | swp1, access VLAN 10 | swp1, access VLAN 20 | none |
| Server gateway | vlan10 = 10.1.10.1/24 | vlan20 = 10.1.20.1/24 | none |

## 3. NVUE in five commands

NVUE keeps three versions of the configuration:

```mermaid
flowchart LR
  P["pending<br/>your nv set / nv unset"] -->|"nv config apply"| A["applied<br/>running on the switch"]
  A -->|"nv config save"| S["startup<br/>/etc/nvue.d/startup.yaml<br/>(survives reboot)"]
  P -->|"nv config detach"| X["discarded"]
  classDef k8s fill:#dbe9ff,stroke:#1f6feb,stroke-width:2px,color:#000
  classDef gpu fill:#e8f5d0,stroke:#76b900,stroke-width:2px,color:#000
  classDef ext fill:#f6f8fa,stroke:#57606a,color:#000
  class P ext
  class A k8s
  class S gpu
  class X ext
```

| Command | What it does | Exam angle |
|---|---|---|
| `nv set …` / `nv unset …` | change the **pending** revision only | nothing happens to traffic yet |
| `nv config diff` | pending vs applied, as YAML | check before every apply |
| `nv config apply` | make pending live (asks to confirm; `-y` skips) | the only step that touches the data plane |
| `nv config save` | write the applied config to `/etc/nvue.d/startup.yaml` | what the switch boots with |
| `nv show …` | read state: `nv show interface`, `nv show vrf default router bgp neighbor` | most verification questions |
| `nv config history` | list applied revisions | roll back by applying an older one |
| `nv config show -o commands` | print the whole config as `nv set` lines | the bridge to templates and Ansible (chapter 05) |

Cumulus also accepts the underlying Linux and FRR tools (`ip`, `bridge`, `sudo vtysh`). This chapter uses them only to **look**; changing things outside NVUE makes NVUE's view and the switch disagree.

## 4. Integrations

- **MacBook:** your SSH public key (`~/.ssh/id_ed25519.pub`, the one you already use for the Spark) goes into DSX Air so you can SSH in from the terminal you use for everything else.
- **Semaphore (chapter 05):** the same oob-mgmt-server becomes the Ansible jump host. Leave the out-of-band network enabled.
- **Credits:** a stopped simulation keeps its configuration; a deleted one doesn't. Step H stops it.

## 5. Lab

### Step A · Create the simulation

1. In DSX Air, **Create simulation** → **Build a custom topology** (blank canvas).
2. Add from the palette: **3 Cumulus Linux switches** named `spine01`, `leaf01`, `leaf02`, and **2 Ubuntu servers** named `server01`, `server02`. Use the newest Cumulus Linux version offered and note it down: switches in the same simulation should run the same version.
3. Draw the four links, port to port:

| From | Port | To | Port |
|---|---|---|---|
| leaf01 | swp51 | spine01 | swp1 |
| leaf02 | swp51 | spine01 | swp2 |
| server01 | eth1 | leaf01 | swp1 |
| server02 | eth1 | leaf02 | swp1 |

4. Turn **out-of-band management** on.
5. Create and **start** the simulation. Boot takes a few minutes.
6. **Add your SSH key** once: your name (top right) → **Settings** → **Public Key**, paste the output of `cat ~/.ssh/id_ed25519.pub`, **Add**. Then, in the simulation, **Enable SSH**. Air shows an SSH command for the oob-mgmt-server with a host name and port.

🟩 **Expected:** all five nodes green, and a **Services** entry for SSH with a command like `ssh -p <port> ubuntu@<host>`.

### Step B · Get in, and look around

🟦 **Run**

```bash
# ▶ MacBook
ssh -p <port> ubuntu@<host>              # the command Air shows
# ▶ oob-mgmt-server
ssh cumulus@leaf01                        # first login: password cumulus, then set a new one
```

🟦 **Run** (on leaf01)

```bash
nv show system
nv show interface
nv config history
```

🟩 **Expected:** `nv show system` names the Cumulus Linux version and hostname `leaf01`; `nv show interface` lists `eth0` (management, already up via DHCP), `lo`, and the `swp` ports you cabled; history is empty or holds only the factory revision.

| Command | What it does | Why |
|---|---|---|
| `ssh -p <port> ubuntu@<host>` | reaches the oob-mgmt-server through Air's SSH service | your single way into the simulation |
| `ssh cumulus@leaf01` | hops to the switch over the management network | the oob-mgmt-server resolves node names |
| `nv show system` | version, hostname, uptime | confirms what you're configuring |
| `nv show interface` | every interface with state, speed, addresses | the switch ports are Linux interfaces |
| `nv config history` | applied revisions | the baseline before you change anything |

Repeat the first login on **leaf02** and **spine01** so all three have their new passwords.

### Step C · Leaf01: loopback, ports, VLAN 10 and its gateway

🟦 **Run** (on leaf01)

```bash
nv set system hostname leaf01
nv set interface lo ip address 10.10.10.1/32
nv set interface swp1,swp51
nv set bridge domain br_default vlan 10
nv set interface swp1 bridge domain br_default access 10
nv set interface vlan10 ip address 10.1.10.1/24
nv config diff
nv config apply -y
nv show interface swp1
nv show interface vlan10
```

🟩 **Expected:** `nv config diff` shows the loopback, the bridge, swp1 as an access port in VLAN 10, and the `vlan10` interface; `apply` reports success; `swp1` shows `up` and belongs to `br_default`; `vlan10` carries `10.1.10.1/24`.

| Command | What it does | Why |
|---|---|---|
| `nv set interface lo ip address 10.10.10.1/32` | gives the switch a stable identity address | BGP router ID and the address the fabric routes to |
| `nv set interface swp1,swp51` | enables the two ports you cabled | ports not mentioned in NVUE stay administratively unconfigured |
| `nv set bridge domain br_default vlan 10` | adds VLAN 10 to the switch's default bridge | Cumulus uses one VLAN-aware bridge |
| `… swp1 bridge domain br_default access 10` | makes swp1 an untagged access port in VLAN 10 | server01 doesn't need to know about VLANs |
| `nv set interface vlan10 ip address 10.1.10.1/24` | creates the VLAN's routed interface (SVI) | server01's default gateway |
| `nv config diff` / `apply -y` | review, then make it live | the habit that prevents surprises |

### Step D · Leaf02: the same, for VLAN 20

🟦 **Run** (on leaf02)

```bash
nv set system hostname leaf02
nv set interface lo ip address 10.10.10.2/32
nv set interface swp1,swp51
nv set bridge domain br_default vlan 20
nv set interface swp1 bridge domain br_default access 20
nv set interface vlan20 ip address 10.1.20.1/24
nv config apply -y
```

🟩 **Expected:** apply succeeds; `nv show interface vlan20` shows `10.1.20.1/24`.

### Step E · BGP unnumbered between leaves and spine

🟦 **Run** (on spine01)

```bash
nv set system hostname spine01
nv set interface lo ip address 10.10.10.101/32
nv set interface swp1,swp2
nv set router bgp autonomous-system 65199
nv set router bgp router-id 10.10.10.101
nv set vrf default router bgp neighbor swp1 remote-as external
nv set vrf default router bgp neighbor swp2 remote-as external
nv set vrf default router bgp address-family ipv4-unicast redistribute connected
nv config apply -y
```

🟦 **Run** (on leaf01; on leaf02 use AS **65102** and router ID **10.10.10.2**)

```bash
nv set router bgp autonomous-system 65101
nv set router bgp router-id 10.10.10.1
nv set vrf default router bgp neighbor swp51 remote-as external
nv set vrf default router bgp address-family ipv4-unicast redistribute connected
nv config apply -y
```

🟦 **Run** (on spine01, after both leaves are done)

```bash
nv show vrf default router bgp neighbor
sudo vtysh -c 'show ip bgp summary'
sudo vtysh -c 'show ip route bgp'
```

🟩 **Expected:** two neighbors, `swp1` and `swp2`, in state **Established**; the summary shows each leaf's ASN (65101, 65102) and a few received prefixes; the BGP routes include `10.1.10.0/24` via swp1 and `10.1.20.0/24` via swp2, plus both leaf loopbacks.

| Command | What it does | Why |
|---|---|---|
| `nv set router bgp autonomous-system 65199` | turns BGP on with this switch's ASN | one ASN per leaf, one for the spine layer |
| `… neighbor swp1 remote-as external` | peers **on the interface itself**, using IPv6 link-local addresses learned from router advertisements | that's "unnumbered": no /31s to plan on fabric links |
| `remote-as external` | accepts any ASN different from ours | eBGP without typing each leaf's number on the spine |
| `redistribute connected` | advertises the loopback and SVI subnets | how VLAN 10 and 20 become reachable fabric-wide |
| `nv show vrf default router bgp neighbor` | NVUE's view of the sessions | the exam's standard verification command |
| `vtysh -c 'show ip bgp summary'` | FRR's own view | the same truth from the routing daemon |

### Step F · Servers: addresses, gateways, and the end-to-end test

The servers are plain Ubuntu. Their login is shown in the Air node panel. Run these from the oob-mgmt-server (`ssh server01`, `ssh server02`); the addresses are runtime-only, which is fine for a lab.

🟦 **Run**

```bash
# ▶ server01
sudo ip link set eth1 up
sudo ip addr add 10.1.10.101/24 dev eth1
sudo ip route add 10.1.20.0/24 via 10.1.10.1
# ▶ server02
sudo ip link set eth1 up
sudo ip addr add 10.1.20.102/24 dev eth1
sudo ip route add 10.1.10.0/24 via 10.1.20.1
# ▶ server01
ping -c 3 10.1.20.102
traceroute -n 10.1.20.102
```

🟩 **Expected:** three replies; the traceroute shows `10.1.10.1` (leaf01), then a spine hop, then `10.1.20.1` (leaf02), then `10.1.20.102`.

Routes are added only for the fabric subnets, not as a default route, because `eth0` on each server is the management network and keeps its own default route.

### Step G · The config lifecycle, on purpose

This is what NVUE questions test: what is pending, what is applied, what survives a reboot, and how you go back.

🟦 **Run** (on leaf01)

```bash
nv config save
sudo head -20 /etc/nvue.d/startup.yaml
nv set interface swp1 bridge domain br_default access 20      # a deliberate mistake
nv config diff
nv config detach                                              # throw the pending change away
nv config diff                                                # empty again
nv config history
nv config show -o commands
```

🟩 **Expected:**
- `startup.yaml` holds your configuration as YAML
- the first `diff` shows only `access: 20`; after `detach` the diff is empty, and server01 never lost connectivity
- `history` lists the revisions you applied in steps C and E
- `show -o commands` prints the whole configuration as `nv set` lines, ready to replay on another switch

Now break and recover a live setting:

🟦 **Run** (on leaf01)

```bash
nv unset vrf default router bgp neighbor swp51
nv config apply -y
nv show vrf default router bgp neighbor          # empty: leaf01 is cut off
nv config history                                # note the revision before this one
nv config apply --help | head -20                # how this release takes a revision to re-apply
```

Restore it by re-adding the neighbor (`nv set vrf default router bgp neighbor swp51 remote-as external` + `nv config apply -y`), or by re-applying the earlier revision the way `--help` describes. Then confirm the session is **Established** again and that server01 still pings server02.

| Command | What it does | Why |
|---|---|---|
| `nv config save` | writes the applied config to `startup.yaml` | applied ≠ persistent; know which one you have |
| `nv config detach` | discards the pending revision | the safe exit from a half-made change |
| `nv config history` | applied revisions, newest first | your rollback list |
| `nv config show -o commands` | the config as replayable commands | the starting point for chapter 05's templates |

### Step H · Stop the simulation

In DSX Air, **stop** the simulation (or set a sleep date). Its state is kept for chapter 02, which adds RoCE QoS to exactly this fabric.

## 6. Verify

✅ **Done when:**
- spine01 shows both BGP neighbors **Established**
- server01 reaches server02 through leaf01 → spine01 → leaf02
- you can explain, without notes, the difference between pending, applied and startup, and which command moves configuration between them
- `nv config show -o commands` output from each switch is saved on your Mac (chapter 05 turns it into templates)

## 7. Troubleshooting

| You see | Cause | Fix |
|---|---|---|
| `Permission denied (publickey)` to the oob-mgmt-server | SSH key not in your Air profile, or added after the simulation started | add the key in Settings, then **Enable SSH** again (or restart the simulation) |
| `nv config apply` fails with a validation error | a typo or a value NVUE's model rejects | read the message: it names the path; fix with `nv set`/`nv unset`, or `nv config detach` and redo |
| BGP neighbor stuck in `Active` / `Connect` | the port isn't enabled on one side (`nv set interface swp51` missing), the cable is drawn to another port, or the other side isn't configured yet | `nv show interface swp51` on both ends: both `up`; check the link table in Air |
| BGP up but server ping fails | missing `redistribute connected`, server route missing, or server port in the wrong VLAN | `vtysh -c 'show ip route'` on each leaf; `nv show interface swp1` shows the access VLAN |
| ping works, traceroute shows `* * *` for the spine | the spine answers from a link-local address; normal with unnumbered fabrics | nothing to fix |
| a command from the docs isn't accepted | NVUE syntax changed between releases (for example `on`/`off` became `enabled`/`disabled` around 5.15) | use the documentation for the exact version from step A; `nv set … ?` lists what this release accepts |

## 8. Self-check

1. You ran six `nv set` commands but no `nv config apply`. What is the switch forwarding with? *(the previously applied revision; pending changes don't touch the data plane)*
2. What does `remote-as external` accept, and why is it convenient on a spine? *(any ASN different from the local one; the spine needs no per-leaf ASN list)*
3. In BGP unnumbered, which addresses carry the TCP session? *(IPv6 link-local addresses on the interface, learned via router advertisements; IPv4 routes use IPv6 next hops, RFC 5549)*
4. Which file does a Cumulus switch read at boot for NVUE, and which command writes it? *(`/etc/nvue.d/startup.yaml`; `nv config save`)*
5. A colleague edited `/etc/frr/frr.conf` by hand on an NVUE-managed switch. What's the risk? *(the next `nv config apply` regenerates the file from NVUE's model and silently removes the edit)*

## 9. Sources

- [DSX Air quick start](https://docs.nvidia.com/dsx-air/quick-start.md) (custom topologies, SSH keys, services)
- [DSX Air out-of-band management network](https://docs.nvidia.com/dsx-air/oob-management-network.md) (oob-mgmt-server, name resolution)
- [Cumulus Linux: Basic BGP configuration](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux/Layer-3/Border-Gateway-Protocol-BGP/Basic-BGP-Configuration/) (ASN, unnumbered neighbors, startup.yaml)
- [Cumulus Linux 5.19: BGP configuration example](https://docs.nvidia.com/networking-ethernet-software/cumulus-linux-519/Layer-3/Border-Gateway-Protocol-BGP/Configuration-Example/) (reference leaf/spine)
- [NVUE command reference: BGP](https://docs.nvidia.com/networking-ethernet-software/nvue-reference/Set-and-Unset-Commands/BGP) (syntax and version history)
