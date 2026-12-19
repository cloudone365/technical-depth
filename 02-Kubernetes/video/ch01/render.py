import json, math, os, subprocess, sys
import cairocffi as cairo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from script import SCENES

W, H, FPS = 1920, 1080, 30
LEAD, GAP, TAIL, FADE = 0.7, 0.45, 1.0, 0.35
SANS, MONO = "Inter", "DejaVu Sans Mono"

BG = (0.051, 0.067, 0.090)
PANEL = (0.086, 0.106, 0.133)
LINE = (0.188, 0.212, 0.239)
TXT = (0.902, 0.929, 0.953)
MUT = (0.545, 0.580, 0.620)
BLUE = (0.122, 0.435, 0.922)
TEAL = (0.055, 0.486, 0.525)
GREEN = (0.463, 0.725, 0.0)
PURP = (0.510, 0.314, 0.875)
AMBER = (0.749, 0.529, 0.0)
GRAY = (0.341, 0.376, 0.416)
RED = (0.855, 0.212, 0.200)
SPARKC = (0.463, 0.725, 0.0)   # terminal label colour for the Spark
MACC = (0.35, 0.62, 1.0)       # ... for the MacBook

def hexa(c, a=1.0): return (*c, a)

# ---------- timing ----------
def load_durations():
    try:
        return json.load(open("durations.json"))
    except Exception:
        return {}

def timeline():
    d = load_durations()
    out, g = [], 0.0
    for sid, lines in SCENES:
        t = LEAD; cues = []
        for i, s in enumerate(lines):
            dur = d.get(f"{sid}_{i}", len(s) / 15.0)
            cues.append((t, dur)); t += dur + GAP
        total = t - GAP + TAIL
        out.append(dict(id=sid, lines=lines, cues=cues, dur=total, start=g)); g += total
    return out, g

# ---------- drawing helpers ----------
def ease(x): x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
def ap(t, t0, d=0.45): return ease((t - t0) / d)

def font(ctx, size, bold=False, mono=False):
    ctx.select_font_face(MONO if mono else SANS, cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)

def tw(ctx, s): return ctx.text_extents(s)[4]

def text(ctx, x, y, s, size=26, col=TXT, a=1.0, bold=False, mono=False, align="l"):
    font(ctx, size, bold, mono)
    w = tw(ctx, s)
    if align == "c": x -= w / 2
    elif align == "r": x -= w
    ctx.set_source_rgba(*col, a); ctx.move_to(x, y); ctx.show_text(s)
    return w

def wrap(ctx, s, maxw, size, bold=False, mono=False):
    font(ctx, size, bold, mono)
    words, lines, cur = s.split(" "), [], ""
    for w in words:
        nxt = (cur + " " + w).strip()
        if tw(ctx, nxt) <= maxw or not cur: cur = nxt
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines

def para(ctx, x, y, s, maxw, size=24, col=TXT, a=1.0, lh=1.35, bold=False, mono=False, align="l"):
    for i, ln in enumerate(wrap(ctx, s, maxw, size, bold, mono)):
        text(ctx, x, y + i * size * lh, ln, size, col, a, bold, mono, align)
    return len(wrap(ctx, s, maxw, size, bold, mono))

def rrect(ctx, x, y, w, h, r=14):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0); ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi); ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()

def box(ctx, x, y, w, h, fill, a=1.0, stroke=None, r=14, lw=2, dash=None, fa=None):
    rrect(ctx, x, y, w, h, r)
    ctx.set_source_rgba(*fill, (fa if fa is not None else 1.0) * a); ctx.fill_preserve()
    if stroke:
        ctx.set_source_rgba(*stroke, a); ctx.set_line_width(lw)
        if dash: ctx.set_dash(dash)
        ctx.stroke(); ctx.set_dash([])
    else: ctx.new_path()

def node(ctx, x, y, w, h, col, title, sub=None, a=1.0, t=0, t0=0):
    if a <= 0: return
    dy = (1 - a) * 14
    box(ctx, x, y + dy, w, h, col, a, stroke=tuple(min(1, c * 1.35 + .05) for c in col), lw=2)
    fc = (0, 0, 0) if col == GREEN else (1, 1, 1)
    if sub:
        text(ctx, x + w / 2, y + dy + h / 2 - 4, title, 24, fc, a, bold=True, align="c")
        text(ctx, x + w / 2, y + dy + h / 2 + 26, sub, 18, fc, a * .85, mono=True, align="c")
    else:
        text(ctx, x + w / 2, y + dy + h / 2 + 9, title, 24, fc, a, bold=True, align="c")

def group(ctx, x, y, w, h, label, a=1.0, col=LINE, dash=None, fill=PANEL, bottom=False):
    if a <= 0: return
    box(ctx, x, y, w, h, fill, a, stroke=col, lw=2, dash=dash, fa=.7)
    text(ctx, x + 18, y + h - 16 if bottom else y + 30, label, 19, MUT, a, mono=True)

def polyline_len(pts):
    return [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]

def point_on(pts, f):
    seg = polyline_len(pts); L = sum(seg); d = f * L
    for i, s in enumerate(seg):
        if d <= s or i == len(seg) - 1:
            k = d / s if s else 0
            return (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * k, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * k)
        d -= s

def arrow(ctx, pts, col=MUT, a=1.0, t=0, t0=0, label=None, lpos=None, dash=None, both=False, flow=True, lw=3):
    """Draws the polyline growing from t0, then a dot flowing along it."""
    if a <= 0 and t < t0: return
    grow = ease((t - t0) / 0.6)
    if grow <= 0: return
    seg = polyline_len(pts); L = sum(seg); d = grow * L
    ctx.set_source_rgba(*col, 0.95); ctx.set_line_width(lw)
    if dash: ctx.set_dash(dash)
    ctx.move_to(*pts[0]); rem = d
    for i, s in enumerate(seg):
        if rem >= s: ctx.line_to(*pts[i + 1]); rem -= s
        else:
            k = rem / s if s else 0
            ctx.line_to(pts[i][0] + (pts[i + 1][0] - pts[i][0]) * k, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * k); break
    ctx.stroke(); ctx.set_dash([])
    def head(p, q):
        ang = math.atan2(p[1] - q[1], p[0] - q[0]); s = 14
        ctx.move_to(*p)
        ctx.line_to(p[0] - s * math.cos(ang - .45), p[1] - s * math.sin(ang - .45))
        ctx.line_to(p[0] - s * math.cos(ang + .45), p[1] - s * math.sin(ang + .45))
        ctx.close_path(); ctx.set_source_rgba(*col, 1); ctx.fill()
    if grow >= 1:
        head(pts[-1], pts[-2])
        if both: head(pts[0], pts[1])
        if flow:
            f = ((t - t0 - 0.6) / 1.8) % 1.0
            px, py = point_on(pts, f)
            ctx.arc(px, py, 6, 0, 2 * math.pi); ctx.set_source_rgba(1, 1, 1, 0.9); ctx.fill()
    if label and grow > 0.5:
        la = ease((grow - .5) * 2)
        lx, ly = lpos if lpos else point_on(pts, .5)
        font(ctx, 17, mono=True); w = tw(ctx, label)
        box(ctx, lx - w / 2 - 8, ly - 17, w + 16, 26, BG, la, r=6, fa=.92)
        text(ctx, lx, ly + 2, label, 17, col if col != MUT else TXT, la, mono=True, align="c")

def check(ctx, x, y, col=GREEN, a=1.0, s=22):
    ctx.set_source_rgba(*col, a); ctx.set_line_width(4)
    ctx.move_to(x, y + s * .55); ctx.line_to(x + s * .38, y + s * .9); ctx.line_to(x + s, y + s * .1); ctx.stroke()

def square(ctx, x, y, col, s=22, a=1.0):
    box(ctx, x, y, s, s, col, a, r=4)

# ---------- scene drawings ----------
def sc_title(ctx, t, c):
    a = ap(t, .2, .8)
    text(ctx, 140, 300, "02-KUBERNETES  ·  PART I  ·  CONTROL PLANE & THE NESTED LAB", 24, GREEN, a, bold=True)
    text(ctx, 140, 400, "Chapter 01", 92, TXT, a, bold=True)
    text(ctx, 140, 480, "Kubernetes Core Architecture & Pod Lifecycle", 52, TXT, ap(t, .5, .8))
    text(ctx, 140, 545, "on a DGX Spark", 52, MUT, ap(t, .7, .8))
    chips = [("75 min", BLUE), ("Risk: none (read-only + 1 test pod)", TEAL),
             ("Clusters: spark-root · dev-lab", PURP), ("dgx-spark-1 · GB10 · 128 GB unified", GREEN)]
    x = 140
    for i, (s, col) in enumerate(chips):
        b = ap(t, 1.0 + i * .2)
        font(ctx, 24, bold=True); w = tw(ctx, s) + 40
        box(ctx, x, 610, w, 52, col, b, fa=.22, stroke=col, r=26)
        text(ctx, x + 20, 645, s, 24, TXT, b, bold=True); x += w + 18
    # the path the chapter traces
    t1 = c[1][0]
    hops = [("MacBook", GRAY), ("dev-lab API", GRAY), ("root API", BLUE), ("scheduler", BLUE), ("kubelet", TEAL), ("containerd", TEAL), ("GB10", GREEN)]
    x0, y0, bw = 140, 760, 200
    for i, (s, col) in enumerate(hops):
        b = ap(t, t1 + .3 + i * .45)
        node(ctx, x0 + i * 240, y0, bw, 70, col, s, a=b)
        if i: arrow(ctx, [(x0 + i * 240 - 38, y0 + 35), (x0 + i * 240 - 4, y0 + 35)], MUT, b, t, t1 + .3 + i * .45, flow=False)

def sc_loops(ctx, t, c):
    cx, cy, R = 560, 520, 230
    a = ap(t, .2)
    ctx.set_source_rgba(*LINE, a); ctx.set_line_width(6); ctx.arc(cx, cy, R, 0, 2 * math.pi); ctx.stroke()
    t1 = c[1][0]
    if t > t1:
        ang = math.radians(-90 + ((t - t1) * 70) % 360)
        ctx.arc(cx + R * math.cos(ang), cy + R * math.sin(ang), 12, 0, 2 * math.pi)
        ctx.set_source_rgba(1, 1, 1, ap(t, t1)); ctx.fill()
    labels = [("WATCH", "the API server", BLUE, -90), ("COMPARE", "spec vs status", AMBER, 30), ("ACT", "on the difference", GREEN, 150)]
    for i, (h, s, col, ang) in enumerate(labels):
        b = ap(t, t1 + i * 1.2)
        x = cx + R * math.cos(math.radians(ang)); y = cy + R * math.sin(math.radians(ang))
        box(ctx, x - 140, y - 55, 280, 110, col, b, stroke=col, fa=.9)
        fc = (0, 0, 0) if col == GREEN else (1, 1, 1)
        text(ctx, x, y - 6, h, 32, fc, b, bold=True, align="c")
        text(ctx, x, y + 30, s, 22, fc, b, align="c")
    text(ctx, cx, cy - 8, "control loop", 30, MUT, a, bold=True, align="c")
    text(ctx, cx, cy + 30, "× every component", 24, MUT, a, align="c")
    # thermostat analogy
    t2 = c[2][0]; b = ap(t, t2)
    box(ctx, 1020, 250, 800, 400, PANEL, b, stroke=LINE)
    text(ctx, 1060, 310, "Analogy · a thermostat", 30, TXT, b, bold=True)
    rows = [("spec", "You set 21 °C", BLUE), ("status", "The room is 18 °C", AMBER), ("act", "Heat ON until they match", GREEN)]
    for i, (k, v, col) in enumerate(rows):
        bb = ap(t, t2 + .5 + i * .9)
        square(ctx, 1060, 360 + i * 85, col, 28, bb)
        text(ctx, 1110, 383 + i * 85, k, 26, col, bb, bold=True, mono=True)
        text(ctx, 1260, 383 + i * 85, v, 28, TXT, bb)
    t3 = c[3][0]; b = ap(t, t3)
    box(ctx, 1020, 690, 800, 150, (0.20, 0.10, 0.08), b, stroke=RED)
    text(ctx, 1060, 745, "A failure = a loop that's stuck", 30, TXT, b, bold=True)
    text(ctx, 1060, 795, "Find which loop owns the step, then read its evidence.", 24, MUT, b)

def sc_spark(ctx, t, c):
    text(ctx, 100, 165, "Textbook cluster", 30, MUT, ap(t, .2), bold=True)
    text(ctx, 640, 165, "Your DGX Spark lab", 30, GREEN, ap(t, .2), bold=True)
    text(ctx, 1290, 165, "So what?", 30, AMBER, ap(t, .2), bold=True)
    rows = [("3+ control-plane VMs + workers", "ONE node: control plane AND worker", "a runaway pod competes with etcd"),
            ("control plane tucked away", "static pods from /etc/kubernetes/manifests", "visible in kubectl AND crictl"),
            ("one cluster", "3 API servers: root + dev-lab + dev-llms", "a tenant pod passes 2 API servers"),
            ("GPU memory separate from RAM", "128 GB unified: CPU + GPU share it", "memory pressure starves the GPU"),
            ("x86-64", "ARM64 · Grace 10× X925 + 10× A725", "exec format error = amd64-only image")]
    for i, (a_, b_, c_) in enumerate(rows):
        b = ap(t, c[i + 1][0]); y = 200 + i * 145; dy = (1 - b) * 16
        box(ctx, 80, y + dy, 1760, 125, PANEL, b, stroke=LINE)
        text(ctx, 110, y + dy + 72, a_, 26, MUT, b)
        box(ctx, 620, y + dy + 18, 640, 89, TEAL, b, fa=.35, stroke=TEAL)
        para(ctx, 645, y + dy + 70, b_, 600, 26, TXT, b, bold=True)
        para(ctx, 1290, y + dy + 70, c_, 530, 26, AMBER, b)
        arrow(ctx, [(560, y + 62), (612, y + 62)], MUT, b, t, c[i + 1][0], flow=False)

# architecture coordinates
A = dict(mac=(60, 450, 300, 150), api=(480, 235, 280, 95), etcd=(480, 375, 200, 90),
         sch=(800, 235, 290, 95), cm=(800, 360, 290, 95),
         vapi=(1190, 235, 620, 95), vlab=(1190, 360, 300, 80), vllm=(1510, 360, 300, 80),
         kl=(470, 580, 300, 100), ct=(830, 580, 300, 100), nv=(1190, 580, 320, 100), rc=(1560, 580, 260, 100),
         kp=(470, 770, 260, 90), cil=(750, 770, 260, 90), gpu=(1190, 770, 320, 100))

def sc_arch(ctx, t, c):
    cu = [x[0] for x in c]
    b0 = ap(t, cu[1])
    group(ctx, 420, 140, 1440, 800, "dgx-spark-1 · 192.168.0.100 · DGX OS 7 (Ubuntu 24.04 ARM64)", b0, col=TEAL, bottom=True)
    group(ctx, 450, 185, 670, 300, "static pods", b0)
    node(ctx, *A["mac"], GRAY, "MacBook", "kubectl", a=ap(t, cu[0] + .3))
    text(ctx, 210, 640, "contexts:", 18, MUT, ap(t, cu[0] + .3), mono=True, align="c")
    text(ctx, 210, 665, "spark-root · dev-lab · dev-llms", 16, MUT, ap(t, cu[0] + .3), mono=True, align="c")
    node(ctx, *A["api"], BLUE, "kube-apiserver", ":6443", a=b0)
    arrow(ctx, [(360, 490), (480, 300)], MUT, 1, t, cu[1] + .4, "HTTPS + cert", (400, 400))
    # etcd
    b = ap(t, cu[2]); node(ctx, *A["etcd"], AMBER, "etcd", ":2379", a=b)
    arrow(ctx, [(580, 330), (580, 375)], AMBER, 1, t, cu[2] + .2, both=True, flow=False)
    if t > cu[2] + .6:
        k = ap(t, cu[2] + .6)
        box(ctx, 750, 490, 380, 66, (0.25, 0.18, 0.0), k, stroke=AMBER, r=10)
        text(ctx, 940, 517, "Rule: ONLY the API server", 20, TXT, k, bold=True, align="c")
        text(ctx, 940, 543, "talks to etcd", 20, TXT, k, bold=True, align="c")
    # scheduler / controller-manager / daemonsets
    b = ap(t, cu[3]); node(ctx, *A["sch"], BLUE, "kube-scheduler", ":10259", a=b)
    node(ctx, *A["cm"], BLUE, "controller-manager", ":10257", a=ap(t, cu[3] + .4))
    arrow(ctx, [(800, 282), (762, 282)], BLUE, 1, t, cu[3] + .3, "watch", (781, 222) if False else None)
    arrow(ctx, [(800, 407), (762, 320)], BLUE, 1, t, cu[3] + .7)
    if t > cu[3] + 1.2: text(ctx, 945, 350, "watch (long-lived stream)", 17, BLUE, ap(t, cu[3] + 1.2), mono=True, align="c")
    group(ctx, 450, 735, 590, 150, "DaemonSets", ap(t, cu[3] + .8))
    node(ctx, *A["kp"], PURP, "kube-proxy", "iptables", a=ap(t, cu[3] + .9))
    node(ctx, *A["cil"], PURP, "Cilium", "VXLAN :8472", a=ap(t, cu[3] + 1.0))
    # kubelet -> containerd
    b = ap(t, cu[4]); node(ctx, *A["kl"], TEAL, "kubelet", "systemd · :10250", a=b)
    arrow(ctx, [(725, 580), (725, 332)], TEAL, 1, t, cu[4] + .3, "watch my pods", (625, 555))
    node(ctx, *A["ct"], TEAL, "containerd", "systemd · CRI", a=ap(t, cu[4] + .6))
    arrow(ctx, [(770, 630), (830, 630)], TEAL, 1, t, cu[4] + .9, flow=False)
    if t > cu[4] + 1: text(ctx, 800, 700, "CRI gRPC", 17, TEAL, ap(t, cu[4] + 1), mono=True, align="c")
    # nvidia + runc + GPU
    b = ap(t, cu[5]); node(ctx, *A["nv"], GREEN, "nvidia runtime", "default runtime", a=b)
    arrow(ctx, [(1130, 630), (1190, 630)], GREEN, 1, t, cu[5] + .2, flow=False)
    node(ctx, *A["rc"], TEAL, "runc", "→ processes", a=ap(t, cu[5] + .5))
    arrow(ctx, [(1510, 630), (1560, 630)], TEAL, 1, t, cu[5] + .7, flow=False)
    node(ctx, *A["gpu"], GREEN, "GB10 GPU", "/dev/nvidia*", a=ap(t, cu[5] + .9))
    arrow(ctx, [(1350, 680), (1350, 770)], GREEN, 1, t, cu[5] + 1.1, "inject devices + libs", (1350, 725), dash=[8, 6])
    # vClusters
    b = ap(t, cu[6])
    group(ctx, 1160, 185, 680, 285, "vCluster pods (vc-dev-lab, vc-dev-llms)", b, dash=[8, 5])
    node(ctx, *A["vapi"], GRAY, "vCluster API + syncer", ":443 via MetalLB", a=b)
    node(ctx, *A["vlab"], GRAY, "dev-lab · .111", a=ap(t, cu[6] + .2))
    node(ctx, *A["vllm"], GRAY, "dev-llms · .112", a=ap(t, cu[6] + .3))
    arrow(ctx, [(1290, 235), (1290, 168), (700, 168), (700, 235)], GRAY if False else (0.75, 0.78, 0.82), 1, t, cu[6] + .5, "syncer: create pods", (1010, 168))
    arrow(ctx, [(250, 450), (250, 108), (1700, 108), (1700, 235)], MACC, 1, t, cu[6] + .9, "tenant contexts", (980, 108), dash=[10, 6])

def sc_three(ctx, t, c):
    cols = [("root", "kube-apiserver", "etcd", "static pod", "node, platform, GPU, LLM stack", BLUE),
            ("dev-lab", "vCluster", "SQLite (PVC)", "pod dev-lab-0 · ns vc-dev-lab", "tenants: alpha, beta, lab-tools", GRAY),
            ("dev-llms", "vCluster", "SQLite (PVC)", "pod dev-llms-0 · ns vc-dev-llms", "LLM manifests in llm-sandbox", GRAY)]
    for i, (n, k, st, rn, use, col) in enumerate(cols):
        b = ap(t, .3 + i * .35); x = 110 + i * 590; y = 160 + (1 - b) * 16
        box(ctx, x, y, 540, 390, PANEL, b, stroke=col, lw=3)
        box(ctx, x, y, 540, 80, col, b, fa=.85, r=14)
        text(ctx, x + 30, y + 52, n, 36, (1, 1, 1), b, bold=True)
        text(ctx, x + 510, y + 50, k, 22, (1, 1, 1), b * .85, align="r")
        for j, (lab, val) in enumerate([("stores in", st), ("runs as", rn), ("use it for", use)]):
            text(ctx, x + 30, y + 140 + j * 85, lab, 20, MUT, b, mono=True)
            text(ctx, x + 30, y + 175 + j * 85, val, 25, TXT, b)
    t1 = c[1][0]
    for i in (1, 2):
        arrow(ctx, [(110 + i * 590 + 270, 555), (110 + i * 590 + 270, 640), (380 + (i - 1) * 60, 640), (380 + (i - 1) * 60, 705)],
              (0.75, 0.78, 0.82), 1, t, t1 + .4 * i)
    text(ctx, 1265, 625, "syncers hand pods down to the root", 20, MUT, ap(t, t1 + 1), mono=True, align="c")
    b = ap(t, c[0][0] + 1.5)
    box(ctx, 110, 705, 540, 120, BLUE, b, stroke=BLUE, fa=.9)
    text(ctx, 380, 755, "kube-scheduler (root)", 30, (1, 1, 1), b, bold=True, align="c")
    text(ctx, 380, 795, "the ONLY scheduler", 22, (1, 1, 1), b, align="c")
    arrow(ctx, [(650, 765), (1150, 765)], GREEN, 1, t, c[0][0] + 2.0)
    node(ctx, 1150, 715, 380, 100, GREEN, "GB10 · dgx-spark-1", a=ap(t, c[0][0] + 2.3))
    text(ctx, 1560, 770, "vClusters run no scheduler", 22, MUT, ap(t, c[0][0] + 2.6))

def sc_alloc(ctx, t, c):
    t1, t2 = c[1][0], c[2][0]
    text(ctx, 120, 200, "Memory · what the scheduler can hand out", 34, TXT, ap(t, .2), bold=True)
    X, Y, Wd, Hh = 120, 260, 1680, 110
    scale = Wd / 121.7
    segs = [("system-reserved 6 Gi", 6, GRAY), ("kube-reserved 2 Gi", 2, PURP), ("eviction 4 Gi", 4, RED)]
    b = ap(t, c[0][0] + .3)
    box(ctx, X, Y, Wd, Hh, TEAL, b, r=10)
    text(ctx, X + 24, Y + 68, "Capacity ≈ 121.7 GiB", 34, (1, 1, 1), b, bold=True)
    x = X + Wd
    for i, (lab, gib, col) in enumerate(segs):
        k = ap(t, t1 + 1.6 + i * 1.6, .7); w = gib * scale
        x -= w
        if k > 0:
            box(ctx, x, Y, w, Hh, col, k, r=4)
            ly = Y + Hh + 45 + (2 - i) * 40
            text(ctx, x + w / 2 - 14, ly, "− " + lab, 24, col if col != GRAY else TXT, k, bold=True, align="r")
            ctx.set_source_rgba(*(col if col != GRAY else MUT), k); ctx.set_line_width(2); ctx.move_to(x + w / 2, Y + Hh); ctx.line_to(x + w / 2, ly - 8); ctx.stroke()
    k = ap(t, t2)
    if k > 0:
        box(ctx, X, Y, x - X, Hh, GREEN, k, r=10)
        text(ctx, X + 24, Y + 68, "Allocatable ≈ 109.7 GiB", 34, (0, 0, 0), k, bold=True)
        box(ctx, X, 520, 980, 70, (0.12, 0.2, 0.0), k, stroke=GREEN, r=10)
        text(ctx, X + 24, 565, "shared by CPU AND GPU (unified memory)", 28, TXT, k, bold=True)
    # CPU row
    b = ap(t, t1 + .8)
    text(ctx, 120, 700, "CPU", 34, TXT, b, bold=True)
    for i in range(20):
        col = TEAL
        if i >= 17: col = GRAY if i < 19 else PURP
        kk = ap(t, t1 + 1.6 + (0 if i < 17 else (i - 16) * .5)) if i >= 17 else b
        box(ctx, 120 + i * 84, 730, 72, 72, col if i >= 17 and kk > 0 else TEAL, b, r=8)
    text(ctx, 120, 850, "20 cores  −2 system  −1 kube  =  17 allocatable", 28, TXT, ap(t, t1 + 2.6))
    text(ctx, 120, 900, "set by 01-Ansible: systemReserved · kubeReserved · evictionHard", 22, MUT, ap(t, t1 + 2.6), mono=True)

LANES = [("kubectl", GRAY), ("dev-lab API\n+ syncer", GRAY), ("root API", BLUE), ("etcd", AMBER),
         ("scheduler", BLUE), ("kubelet", TEAL), ("containerd", TEAL), ("nvidia + runc", GREEN)]
MSGS = [  # (cue, from, to, label)
    (1, 0, 1, "POST pod (tenant-beta)"), (1, 1, 1, "authn → RBAC → quota → SQLite"), (1, 1, 0, "201 Created (Pending)"),
    (2, 1, 2, "syncer: create …-x-tenant-beta-x-dev-lab"), (2, 2, 3, "write /registry/pods/…"),
    (3, 4, 2, "watch: unscheduled pod"), (3, 4, 2, "POST binding → dgx-spark-1"),
    (4, 5, 2, "watch: pod bound to me"), (4, 5, 5, "device plugin: 1 GPU slice"),
    (5, 5, 6, "RunPodSandbox (pause, netns)"), (5, 5, 6, "PullImage ARM64 + Start"),
    (6, 6, 7, "OCI create · NVIDIA_VISIBLE_DEVICES"), (6, 7, 5, "running"), (6, 5, 2, "PATCH status Succeeded"), (6, 1, 1, "syncer copies status back")]

def sc_life(ctx, t, c):
    lx = [130 + i * 237 for i in range(8)]
    for i, (n, col) in enumerate(LANES):
        b = ap(t, .2 + i * .08)
        box(ctx, lx[i] - 105, 110, 210, 66, col, b, fa=.9, r=10)
        ls = n.split("\n"); fc = (0, 0, 0) if col == GREEN else (1, 1, 1)
        for j, l in enumerate(ls):
            text(ctx, lx[i], 150 + (j - (len(ls) - 1) / 2) * 24, l, 21, fc, b, bold=True, align="c")
        ctx.set_source_rgba(*LINE, b); ctx.set_line_width(2); ctx.set_dash([6, 6])
        ctx.move_to(lx[i], 176); ctx.line_to(lx[i], 940); ctx.stroke(); ctx.set_dash([])
    by = {}
    for m in MSGS: by.setdefault(m[0], []).append(m)
    n = 0
    for cue, ms in sorted(by.items()):
        t0, d = c[cue]
        for j, (cu, f, to, lab) in enumerate(ms):
            ts = t0 + j * max(.6, d / len(ms) * .85)
            y = 215 + n * 48; n += 1
            if t < ts: continue
            col = LANES[f][1] if LANES[f][1] != GRAY else (0.75, 0.78, 0.82)
            num_a = ap(t, ts)
            ctx.arc(28 + 18, y, 16, 0, 2 * math.pi); ctx.set_source_rgba(*col, num_a); ctx.fill()
            text(ctx, 46, y + 7, str(n), 18, (0, 0, 0) if col == GREEN else (1, 1, 1), num_a, bold=True, align="c")
            if f == to:
                x = lx[f]
                arrow(ctx, [(x, y - 8), (x + 40, y - 8), (x + 40, y + 10), (x + 4, y + 10)], col, 1, t, ts, flow=False, lw=2)
                text(ctx, x + 52, y + 7, lab, 18, TXT, ap(t, ts + .3), mono=True)
            else:
                x1, x2 = lx[f], lx[to]; sgn = 1 if x2 > x1 else -1
                arrow(ctx, [(x1, y), (x2 - sgn * 4, y)], col, 1, t, ts, flow=False, lw=2)
                font(ctx, 18, mono=True); w = tw(ctx, lab)
                mx = (x1 + x2) / 2
                mx = max(70 + w / 2, min(W - 20 - w / 2, mx))
                k = ap(t, ts + .3)
                box(ctx, mx - w / 2 - 6, y - 26, w + 12, 22, BG, k, r=4, fa=.9)
                text(ctx, mx, y - 9, lab, 18, TXT, k, mono=True, align="c")

TASKS = [("1", "Preflight", "spark"), ("2", "Static pods", "spark"), ("3", "API health", "mac"), ("4", "Pod lifecycle", "mac"),
         ("5", "CRI layer", "spark"), ("6", "OCI spec · GPU", "spark"), ("7", "Who wrote it", "mac")]

def where_badge(ctx, x, y, where, a=1.0, size=22):
    col = SPARKC if where == "spark" else MACC
    s = "▶ dgx-spark-1" if where == "spark" else "▶ MacBook"
    font(ctx, size, bold=True, mono=True); w = tw(ctx, s) + 24
    box(ctx, x, y, w, size + 18, col, a, fa=.18, stroke=col, r=8)
    text(ctx, x + 12, y + size + 3, s, size, col, a, bold=True, mono=True)
    return w

def sc_labintro(ctx, t, c):
    text(ctx, 120, 190, "Lab · trace a pod end to end", 44, TXT, ap(t, .2), bold=True)
    text(ctx, 120, 240, "read-only apart from one test pod: tenant-beta/gpu-smoke", 26, MUT, ap(t, .4))
    for i, (n, name, wh) in enumerate(TASKS):
        b = ap(t, .6 + i * .25); x = 120 + (i % 4) * 430; y = 300 + (i // 4) * 280
        box(ctx, x, y + (1 - b) * 14, 400, 240, PANEL, b, stroke=LINE)
        text(ctx, x + 28, y + 80, "Task " + n, 26, MUT, b, bold=True)
        text(ctx, x + 28, y + 130, name, 34, TXT, b, bold=True)
        k = ap(t, c[1][0] + .3 + i * .2)
        where_badge(ctx, x + 28, y + 165, wh, max(b * .35, k))
    b = ap(t, c[1][0] + 2)
    square(ctx, 1430, 615, BLUE, 26, b); text(ctx, 1470, 637, "Run  = a command block", 24, TXT, b)
    square(ctx, 1430, 665, GREEN, 26, b); text(ctx, 1470, 687, "Expected = what you should see", 24, TXT, b)

# ---------- terminal scenes ----------
def term_style(line):
    if line.startswith("[PASS]"): return GREEN
    if line.startswith("[WARN]"): return AMBER
    if line.startswith("[FAIL]"): return RED
    if line.startswith("[....]") or line.startswith("#") or line.startswith("…"): return MUT
    return (0.80, 0.83, 0.87)

TERMS = {
 "t1": dict(title="Task 1 · Preflight", where="spark", path="~/technical-depth/02-Kubernetes/lab", items=[
   (0, "cmd", "cd ~/technical-depth/02-Kubernetes/lab"),
   (0, "cmd", "scripts/preflight.sh"),
   (0, "out", ["[PASS] arch aarch64", "[PASS] 20 CPU cores (10 X925 + 10 A725)", "[PASS] MemTotal 121 GiB (unified CPU+GPU pool)",
               "[PASS] cgroup v2", "[PASS] swap off", "[PASS] GPU NVIDIA GB10, compute capability 12.1", "[PASS] containerd active",
               "[PASS] containerd default runtime: nvidia", "[PASS] kubelet active", "[PASS] kubeadm v1.36.8",
               "[PASS] root API server /readyz (context spark-root)", "[PASS] dgx-spark-1 schedulable (no control-plane taint)",
               "[PASS] Cilium agent ready", "[PASS] dgx-spark-1 allocatable nvidia.com/gpu=15 (time-slices)"]),
   (1, "out", ["[....] context dev-lab not in ~/.kube/config (normal on the Spark)", "[....] context dev-llms not in ~/.kube/config (normal on the Spark)",
               "[....] helm not on this machine (fine on the Spark)", "… passed, … warnings, 0 failed"])],
   side=[("cd …/02-Kubernetes/lab", "the repo copy on the Spark"), ("scripts/preflight.sh", "read-only checks: host, root cluster, GPU slices, disk"),
         ("[PASS]", "check passed"), ("[....]", "information only: vClusters and helm are checked from the MacBook"), ("[FAIL]", "names the 01-Ansible playbook to re-run")]),
 "t2": dict(title="Task 2 · Control plane as static pods", where="spark", path="~", items=[
   (0, "cmd", "ls /etc/kubernetes/manifests/"),
   (0, "out", ["etcd.yaml  kube-apiserver.yaml  kube-controller-manager.yaml  kube-scheduler.yaml"]),
   (0, "cmd", "sudo crictl ps --name 'kube-|etcd' -o table"),
   (0, "out", ["CONTAINER  STATE    NAME", "…          Running  kube-apiserver", "…          Running  etcd", "…          Running  kube-scheduler", "…          Running  kube-controller-manager"]),
   (1, "cmd", "sudo ss -ltnp | grep -E ':(6443|10250|10257|10259|2379|2381) '"),
   (1, "out", ["LISTEN  *:6443             users:((\"kube-apiserver\",…))", "LISTEN  127.0.0.1:2379     users:((\"etcd\",…))",
               "LISTEN  127.0.0.1:2381     users:((\"etcd\",…))", "LISTEN  127.0.0.1:10257    users:((\"kube-controller\",…))",
               "LISTEN  127.0.0.1:10259    users:((\"kube-scheduler\",…))", "LISTEN  *:10250            users:((\"kubelet\",…))"]),
   (2, "cmd", "kubectl --context spark-root -n kube-system delete pod kube-scheduler-dgx-spark-1"),
   (2, "out", ["pod \"kube-scheduler-dgx-spark-1\" deleted"]),
   (2, "cmd", "kubectl --context spark-root -n kube-system get pods | grep scheduler"),
   (2, "out", ["kube-scheduler-dgx-spark-1   1/1   Running   …   4s     # back already"])],
   side=[("ls /etc/kubernetes/manifests", "the 4 files kubeadm wrote"), ("crictl ps", "the same 4 as running containers"),
         ("ss -ltnp", "which process owns each port"), ("delete pod …", "the mirror pod returns: the kubelet owns static pods")]),
 "t3": dict(title="Task 3 · Ask the API server how healthy it is", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context spark-root get --raw='/readyz?verbose' | tail -8"),
   (0, "out", ["…", "[+]poststarthook/apiservice-discovery-controller ok", "[+]shutdown ok", "readyz check passed"]),
   (1, "cmd", "kubectl --context spark-root get lease -n kube-system"),
   (1, "out", ["NAME                      HOLDER                 AGE", "kube-controller-manager   dgx-spark-1_<uuid>     …",
               "kube-scheduler            dgx-spark-1_<uuid>     …"]),
   (1, "cmd", "kubectl --context dev-lab get --raw='/readyz'"),
   (1, "out", ["ok"])],
   side=[("get --raw /readyz", "the API server's own health checks"), ("get lease", "who holds leadership for scheduler and controller-manager"),
         ("--context dev-lab", "the vCluster's own API server")]),
 "t4": dict(title="Task 4 · Watch a pod's lifecycle", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context dev-lab apply -k manifests/dev-lab/00-platform && kubectl --context dev-lab apply -k manifests/dev-lab/10-tenancy"),
   (0, "out", ["namespace/tenant-alpha created", "namespace/tenant-beta created", "…"]),
   (0, "cmd", "kubectl --context dev-lab apply -f manifests/dev-lab/70-gpu/gpu-smoke.yaml"),
   (0, "out", ["pod/gpu-smoke created"]),
   (1, "out", ["# terminal B · the platform's view"]),
   (1, "cmd", "kubectl --context spark-root -n vc-dev-lab get events -w | grep gpu-smoke"),
   (1, "out", ["Normal  Scheduled  …  assigned vc-dev-lab/gpu-smoke-x-tenant-beta-x-dev-lab to dgx-spark-1",
               "Normal  Pulling    …  nvcr.io/nvidia/cuda:13.0.1-base-ubuntu24.04", "Normal  Pulled     …  in 14.2s",
               "Normal  Created    …  Created container: smi", "Normal  Started    …  Started container smi"]),
   (2, "cmd", "kubectl --context dev-lab -n tenant-beta logs gpu-smoke"),
   (2, "out", ["GPU 0: NVIDIA GB10 (UUID: GPU-xxxxxxxx-…)", "name, compute_cap, driver_version, memory.total [MiB]", "NVIDIA GB10, 12.1, 580.xx, [N/A]"])],
   side=[("apply -k 00-platform, 10-tenancy", "tenants, PriorityClasses, quotas, RBAC, NetworkPolicies"), ("apply -f gpu-smoke.yaml", "1 GPU slice, 100m CPU, 128Mi, runs nvidia-smi once"),
         ("get events -w", "the root's view, same order as the diagram"), ("logs gpu-smoke", "[N/A] memory is correct on a UMA GPU")]),
 "t56": dict(title="Tasks 5–6 · One layer down: CRI and OCI", where="spark", path="~", items=[
   (0, "cmd", "sudo crictl pods --name gpu-smoke"),
   (0, "out", ["POD ID  STATE     NAME                                NAMESPACE", "…       NotReady  gpu-smoke-x-tenant-beta-x-dev-lab   vc-dev-lab"]),
   (0, "cmd", "POD=$(sudo crictl pods --name gpu-smoke -q | head -1)"),
   (0, "cmd", "sudo crictl ps -a --pod \"$POD\""),
   (0, "out", ["CONTAINER  STATE   NAME", "…          Exited  smi"]),
   (1, "cmd", "CID=$(sudo crictl ps -a --pod \"$POD\" -q | head -1)"),
   (1, "cmd", "sudo crictl inspect \"$CID\" | jq -r '.info.runtimeType, (.info.config.envs[]? | select(.key|test(\"NVIDIA\")) | \"\\(.key)=\\(.value)\")'"),
   (1, "out", ["io.containerd.runc.v2", "NVIDIA_VISIBLE_DEVICES=GPU-<uuid>"])],
   side=[("crictl pods", "the sandbox (pause) owns the network namespace"), ("crictl ps -a --pod", "the smi container joins it: one IP per pod"),
         ("crictl inspect", "runtime + NVIDIA env set by the device plugin")]),
 "t7": dict(title="Task 7 · Who wrote each copy?", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context dev-lab get --raw /api/v1/namespaces/tenant-beta/pods/gpu-smoke | jq '.metadata.managedFields[].manager'"),
   (0, "out", ["\"kubectl-client-side-apply\"", "\"…syncer…\"        # writes status back"]),
   (1, "cmd", "kubectl --context spark-root -n vc-dev-lab get pod gpu-smoke-x-tenant-beta-x-dev-lab -o json | jq '[.metadata.managedFields[].manager]'"),
   (1, "out", ["[ \"…syncer…\", \"kubelet\" ]       # never your kubectl"])],
   side=[("managedFields (dev-lab)", "you + the syncer"), ("managedFields (root)", "only the syncer + kubelet"),
         ("→ Chapter 02", "reads the raw etcd key of the root copy")]),
}

def build_term(spec, c):
    """Returns list of (start_time, kind, text, type_dur) with times from cue starts."""
    ev, cur, last_cue = [], 0, -1
    for cue, kind, val in spec["items"]:
        if cue != last_cue:
            cur = max(cur, c[cue][0] + (.4 if cue == 0 else 0)); last_cue = cue
        if kind == "cmd":
            d = min(1.6, .25 + len(val) * .018)
            ev.append((cur, "cmd", val, d)); cur += d + .35
        else:
            for ln in val:
                ev.append((cur, "out", ln, 0)); cur += .09
            cur += .35
    return ev

def sc_term(ctx, t, c, sid):
    spec = TERMS[sid]
    a = ap(t, .1)
    text(ctx, 60, 140, spec["title"], 36, TXT, a, bold=True)
    X, Y, Wt, Ht = 60, 170, 1200, 770
    box(ctx, X, Y, Wt, Ht, (0.03, 0.04, 0.055), a, stroke=LINE, r=12)
    box(ctx, X, Y, Wt, 48, PANEL, a, r=12)
    for i, col in enumerate([(1, .37, .34), (1, .74, .18), (.16, .79, .25)]):
        ctx.arc(X + 26 + i * 24, Y + 24, 7, 0, 2 * math.pi); ctx.set_source_rgba(*col, a); ctx.fill()
    wc = SPARKC if spec["where"] == "spark" else MACC
    hl = ("▶ dgx-spark-1 (ssh dgx-spark-1) · " if spec["where"] == "spark" else "▶ MacBook · ") + spec["path"]
    text(ctx, X + 110, Y + 31, hl, 19, wc, a, bold=True, mono=True)
    # Run badge
    square(ctx, X + Wt - 210, Y + 13, BLUE, 22, a); text(ctx, X + Wt - 178, Y + 31, "Run", 19, TXT, a, bold=True)
    ev = build_term(spec, c)
    shown_out = any(e[1] == "out" and t >= e[0] and not e[2].startswith("#") for e in ev)
    if shown_out:
        k = ap(t, min(e[0] for e in ev if e[1] == "out"))
        square(ctx, X + Wt - 130, Y + 13, GREEN, 22, k); text(ctx, X + Wt - 98, Y + 31, "Expected", 19, TXT, k, bold=True)
    FS, LH = 20, 29
    font(ctx, FS, mono=True); cw = tw(ctx, "M"); maxc = int((Wt - 50) / cw)
    rows = []
    for st, kind, val, d in ev:
        if t < st: break
        if kind == "cmd":
            n = int(len(val) * min(1, (t - st) / d)); s = "$ " + val[:n]
            parts = [s[i:i + maxc] for i in range(0, max(len(s), 1), maxc)]
            for p in parts: rows.append((p, (0.95, 0.96, 0.97), True))
            if (t - st) < d + .3 and int(t * 2.5) % 2 == 0: rows.append(("CURSOR", None, None))
        else:
            parts = [val[i:i + maxc] for i in range(0, len(val), maxc)] or [""]
            for p in parts: rows.append((p, term_style(val), False))
    maxrows = int((Ht - 80) / LH)
    rows = [r for r in rows if r[0] != "CURSOR"] if (rows and rows[-1][0] != "CURSOR") else rows
    cursor = rows and rows[-1][0] == "CURSOR"
    if cursor: rows = rows[:-1]
    vis = rows[-maxrows:]
    for i, (s, col, iscmd) in enumerate(vis):
        y = Y + 85 + i * LH
        if iscmd and s.startswith("$ "):
            text(ctx, X + 25, y, "$", FS, GREEN, a, bold=True, mono=True)
            text(ctx, X + 25 + 2 * cw, y, s[2:], FS, col, a, bold=True, mono=True)
        else:
            text(ctx, X + 25, y, s, FS, col, a, bold=iscmd, mono=True)
    if cursor and vis:
        y = Y + 85 + (len(vis) - 1) * LH
        x = X + 25 + len(vis[-1][0]) * cw
        box(ctx, x + 2, y - FS + 2, cw, FS + 4, (0.9, 0.9, 0.9), 1, r=1)
    # side panel
    PX = 1300
    text(ctx, PX, 140, "What each command does", 30, TXT, a, bold=True)
    cmd_times = [e[0] for e in ev if e[1] == "cmd"]
    y = 175
    for i, (cmd, what) in enumerate(spec["side"]):
        tt = cmd_times[min(i, len(cmd_times) - 1)] if cmd_times else 0
        if i >= len(cmd_times): tt = ev[-1][0] if ev else 0
        k = ap(t, tt)
        lines = wrap(ctx, what, 500, 22)
        hgt = 60 + len(lines) * 30
        box(ctx, PX, y, 560, hgt, PANEL, max(.25, k) * a, stroke=LINE)
        text(ctx, PX + 20, y + 36, cmd, 19, BLUE if cmd[0] != "[" else term_style(cmd), max(.35, k), bold=True, mono=True)
        for j, l in enumerate(lines): text(ctx, PX + 20, y + 70 + j * 30, l, 22, TXT, max(.25, k))
        y += hgt + 16

def sc_end(ctx, t, c):
    t0, t1 = c[0][0], c[1][0]
    text(ctx, 120, 180, "If something's off", 36, AMBER, ap(t, t0), bold=True)
    items = [("gpu-smoke says “unchanged”", "an old pod is left over → delete it, apply again"),
             ("gpu-smoke stays Pending", "dev-lab's 2 root GPU slices are in use (Ch 04 §6.4)")]
    for i, (h, d) in enumerate(items):
        b = ap(t, t0 + .4 + i * 2.2)
        box(ctx, 120, 210 + i * 140, 860, 120, PANEL, b, stroke=AMBER)
        text(ctx, 150, 260 + i * 140, h, 28, TXT, b, bold=True)
        text(ctx, 150, 302 + i * 140, d, 23, MUT, b)
    text(ctx, 1060, 180, "You can now…", 36, GREEN, ap(t, t0 + .2), bold=True)
    checks = ["read the 4 static pods and their ports", "check API health and leader leases",
              "trace gpu-smoke through 2 API servers", "find the GPU in the CRI / OCI layer", "tell who wrote each copy of the pod"]
    for i, s in enumerate(checks):
        b = ap(t, t0 + .4 + i * .3)
        check(ctx, 1065, 210 + i * 62, GREEN, b); text(ctx, 1110, 232 + i * 62, s, 26, TXT, b)
    b = ap(t, t1)
    box(ctx, 120, 600, 1680, 220, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 170, 680, "NEXT", 26, MACC, b, bold=True)
    text(ctx, 170, 745, "Chapter 02 · etcd database deep dive", 52, TXT, b, bold=True)
    text(ctx, 170, 795, "read the raw etcd key of this same pod", 26, MUT, b)

DRAW = dict(title=sc_title, loops=sc_loops, spark=sc_spark, arch=sc_arch, three=sc_three, alloc=sc_alloc,
            life=sc_life, labintro=sc_labintro, end=sc_end)
SECTION = dict(title="Intro", loops="The big idea", spark="DGX Spark vs textbook", arch="Architecture", three="Three API servers",
               alloc="Capacity vs allocatable", life="Pod lifecycle", labintro="Lab", t1="Lab · Task 1", t2="Lab · Task 2",
               t3="Lab · Task 3", t4="Lab · Task 4", t56="Lab · Tasks 5–6", t7="Lab · Task 7", end="Wrap-up")

def frame(ctx, sc, t, gtot):
    ctx.set_source_rgb(*BG); ctx.paint()
    c = sc["cues"]
    if sc["id"] in TERMS: sc_term(ctx, t, c, sc["id"])
    else: DRAW[sc["id"]](ctx, t, c)
    # header
    ctx.set_source_rgba(*BG, 1); ctx.rectangle(0, 0, W, 78); ctx.fill()
    text(ctx, 60, 50, "02-Kubernetes · Chapter 01 · Core Architecture & Pod Lifecycle", 22, MUT)
    s = SECTION[sc["id"]]; font(ctx, 22, bold=True); w = tw(ctx, s) + 36
    box(ctx, W - 60 - w, 20, w, 42, TEAL, 1, fa=.3, stroke=TEAL, r=21)
    text(ctx, W - 60 - w / 2, 49, s, 22, TXT, bold=True, align="c")
    ctx.set_source_rgba(*LINE, 1); ctx.rectangle(0, 78, W, 2); ctx.fill()
    g = (sc["start"] + t) / gtot
    ctx.set_source_rgba(*GREEN, 1); ctx.rectangle(0, 0, W * g, 5); ctx.fill()
    # caption
    cur = None
    for i, (st, d) in enumerate(c):
        if t >= st - .1: cur = i
    if cur is not None:
        lines = wrap(ctx, sc["lines"][cur], 1640, 31)
        hh = 26 + len(lines) * 42
        ka = ap(t, c[cur][0] - .1, .2)
        box(ctx, 120, H - 22 - hh, 1680, hh, (0, 0, 0), ka, r=12, fa=.78)
        for j, l in enumerate(lines):
            text(ctx, W / 2, H - 22 - hh + 46 + j * 42, l, 31, (1, 1, 1), ka, align="c")
    # fades
    f = min(1, t / FADE, (sc["dur"] - t) / FADE)
    if f < 1:
        ctx.set_source_rgba(*BG, 1 - max(0, f)); ctx.paint()

def still(sid, t, out):
    scenes, tot = timeline()
    sc = next(s for s in scenes if s["id"] == sid)
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); ctx = cairo.Context(surf)
    frame(ctx, sc, t, tot); surf.write_to_png(out)

def render_scene(sc, gtot, out):
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); ctx = cairo.Context(surf)
    n = int(round(sc["dur"] * FPS))
    tmp = out[:-4] + ".tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                          "-threads", "1", tmp], stdin=subprocess.PIPE)
    for i in range(n):
        frame(ctx, sc, i / FPS, gtot); surf.flush()
        p.stdin.write(bytes(surf.get_data()))
    p.stdin.close()
    if p.wait() == 0: os.rename(tmp, out)
    else: raise SystemExit("ffmpeg failed " + sc["id"])

if __name__ == "__main__":
    if sys.argv[1] == "still":
        still(sys.argv[2], float(sys.argv[3]), sys.argv[4])
    elif sys.argv[1] == "scene":
        scenes, tot = timeline()
        for sid in sys.argv[2:]:
            sc = next(s for s in scenes if s["id"] == sid)
            render_scene(sc, tot, f"scenes/{sid}.mp4"); print("done", sid, flush=True)
