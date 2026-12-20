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


# ---------- extra helpers (database cylinder, sequence diagram, lab intro) ----------
def cyl(ctx, x, y, w, h, col, title, sub=None, a=1.0):
    """A database cylinder (same colours and fonts as node())."""
    if a <= 0: return
    dy = (1 - a) * 14; y += dy; e = 16
    st = tuple(min(1, c * 1.35 + .05) for c in col)
    ctx.save(); ctx.translate(x + w / 2, y + e); ctx.scale(w / 2, e); ctx.arc(0, 0, 1, 0, math.pi); ctx.restore()
    ctx.line_to(x, y + h - e)
    ctx.save(); ctx.translate(x + w / 2, y + h - e); ctx.scale(w / 2, e); ctx.arc(0, 0, 1, math.pi, 2 * math.pi); ctx.restore()
    ctx.close_path()
    # body: draw as rect + two ellipses for a clean fill
    ctx.new_path()
    ctx.rectangle(x, y + e, w, h - 2 * e); ctx.set_source_rgba(*col, a); ctx.fill()
    for yy in (y + h - e,):
        ctx.save(); ctx.translate(x + w / 2, yy); ctx.scale(w / 2, e); ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore()
        ctx.set_source_rgba(*col, a); ctx.fill()
    ctx.save(); ctx.translate(x + w / 2, y + e); ctx.scale(w / 2, e); ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore()
    ctx.set_source_rgba(*st, a); ctx.fill_preserve(); ctx.set_source_rgba(*col, a * .6); ctx.set_line_width(2); ctx.stroke()
    fc = (0, 0, 0) if col == GREEN else (1, 1, 1)
    if sub:
        text(ctx, x + w / 2, y + h / 2 + 6, title, 24, fc, a, bold=True, align="c")
        text(ctx, x + w / 2, y + h / 2 + 34, sub, 17, fc, a * .85, mono=True, align="c")
    else:
        text(ctx, x + w / 2, y + h / 2 + 16, title, 24, fc, a, bold=True, align="c")

def seqdiag(ctx, t, c, lanes, msgs, lx, top=110, bottom=940, y0=215, step=48, lane_w=210):
    """Sequence diagram as in ch01's pod-lifecycle scene. msgs: (cue, from, to, label)."""
    for i, (n, col) in enumerate(lanes):
        b = ap(t, .2 + i * .08)
        box(ctx, lx[i] - lane_w / 2, top, lane_w, 66, col, b, fa=.9, r=10)
        ls = n.split("\n"); fc = (0, 0, 0) if col == GREEN else (1, 1, 1)
        for j, l in enumerate(ls):
            text(ctx, lx[i], top + 40 + (j - (len(ls) - 1) / 2) * 24, l, 21, fc, b, bold=True, align="c")
        ctx.set_source_rgba(*LINE, b); ctx.set_line_width(2); ctx.set_dash([6, 6])
        ctx.move_to(lx[i], top + 66); ctx.line_to(lx[i], bottom); ctx.stroke(); ctx.set_dash([])
    by = {}
    for m in msgs: by.setdefault(m[0], []).append(m)
    n = 0
    for cue, ms in sorted(by.items()):
        t0, d = c[cue]
        for j, (cu, f, to, lab) in enumerate(ms):
            ts = t0 + j * max(.6, d / len(ms) * .85)
            y = y0 + n * step; n += 1
            if t < ts: continue
            col = lanes[f][1] if lanes[f][1] != GRAY else (0.75, 0.78, 0.82)
            num_a = ap(t, ts)
            ctx.arc(lx[0] - lane_w / 2 - 30, y, 16, 0, 2 * math.pi); ctx.set_source_rgba(*col, num_a); ctx.fill()
            text(ctx, lx[0] - lane_w / 2 - 30, y + 7, str(n), 18, (0, 0, 0) if col == GREEN else (1, 1, 1), num_a, bold=True, align="c")
            if f == to:
                x = lx[f]
                arrow(ctx, [(x, y - 8), (x + 40, y - 8), (x + 40, y + 10), (x + 4, y + 10)], col, 1, t, ts, flow=False, lw=2)
                font(ctx, 18, mono=True); w = tw(ctx, lab); k = ap(t, ts + .3)
                box(ctx, x + 46, y - 12, w + 12, 26, BG, k, r=4, fa=.9)
                text(ctx, x + 52, y + 7, lab, 18, TXT, k, mono=True)
            else:
                x1, x2 = lx[f], lx[to]; sgn = 1 if x2 > x1 else -1
                arrow(ctx, [(x1, y), (x2 - sgn * 4, y)], col, 1, t, ts, flow=False, lw=2)
                font(ctx, 18, mono=True); w = tw(ctx, lab)
                mx = (x1 + x2) / 2
                mx = max(70 + w / 2, min(W - 20 - w / 2, mx))
                k = ap(t, ts + .3)
                box(ctx, mx - w / 2 - 6, y - 26, w + 12, 22, BG, k, r=4, fa=.9)
                text(ctx, mx, y - 9, lab, 18, TXT, k, mono=True, align="c")

def sc_labintro(ctx, t, c):
    text(ctx, 120, 190, LAB_TITLE, 44, TXT, ap(t, .2), bold=True)
    text(ctx, 120, 240, LAB_SUB, 26, MUT, ap(t, .4))
    per = 4
    for i, (n, name, wh) in enumerate(TASKS):
        b = ap(t, .6 + i * .25); x = 120 + (i % per) * 430; y = 300 + (i // per) * 280
        box(ctx, x, y + (1 - b) * 14, 400, 240, PANEL, b, stroke=LINE)
        text(ctx, x + 28, y + 80, "Task " + n, 26, MUT, b, bold=True)
        text(ctx, x + 28, y + 130, name, 34, TXT, b, bold=True)
        k = ap(t, c[1][0] + .3 + i * .2)
        bx = x + 28
        for wh1 in wh.split("+"):
            bx += where_badge(ctx, bx, y + 165, wh1, max(b * .35, k)) + 10
    b = ap(t, c[1][0] + 2)
    if len(TASKS) <= 7:
        square(ctx, 1430, 615, BLUE, 26, b); text(ctx, 1470, 637, "Run  = a command block", 24, TXT, b)
        square(ctx, 1430, 665, GREEN, 26, b); text(ctx, 1470, 687, "Expected = what you should see", 24, TXT, b)
    else:
        square(ctx, 1240, 150, BLUE, 26, b); text(ctx, 1280, 172, "Run  = a command block", 24, TXT, b)
        square(ctx, 1240, 200, GREEN, 26, b); text(ctx, 1280, 222, "Expected = what you should see", 24, TXT, b)


# ---------- scene drawings · Chapter 08 ----------
HEADER = "02-Kubernetes · Chapter 08 · Kubernetes Networking Deep Dive"
LGRAY = (0.75, 0.78, 0.82)
DARK = (0.30, 0.33, 0.37)
ORANGE = (0.85, 0.45, 0.0)

def chip(ctx, x, y, s, col, a=1.0, size=20, h=40):
    font(ctx, size, bold=True); w = tw(ctx, s) + 28
    box(ctx, x, y, w, h, col, a, fa=.22, stroke=col, r=h / 2)
    text(ctx, x + 14, y + h / 2 + size * .36, s, size, TXT, a, bold=True)
    return w

def sc_title(ctx, t, c):
    a = ap(t, .2, .8)
    text(ctx, 140, 300, "02-KUBERNETES  ·  PART III  ·  NETWORKING", 24, GREEN, a, bold=True)
    text(ctx, 140, 400, "Chapter 08", 92, TXT, a, bold=True)
    text(ctx, 140, 480, "Kubernetes Networking Deep Dive", 52, TXT, ap(t, .5, .8))
    text(ctx, 140, 545, "CNI, Cilium VXLAN & eBPF, NetworkPolicy, RDMA", 52, MUT, ap(t, .7, .8))
    chips = [("90 min", BLUE), ("Risk: low (breakfix 06, reversible)", TEAL),
             ("Clusters: spark-root · dev-lab · dev-llms", PURP), ("dgx-spark-1 (+ dgx-spark-2 for §5.6)", GREEN)]
    x = 140
    for i, (s, col) in enumerate(chips):
        b = ap(t, 1.0 + i * .2)
        font(ctx, 24, bold=True); w = tw(ctx, s) + 40
        box(ctx, x, 610, w, 52, col, b, fa=.22, stroke=col, r=26)
        text(ctx, x + 20, 645, s, 24, TXT, b, bold=True); x += w + 18
    t1 = c[1][0]
    hops = [("pod eth0", "/32", GRAY), ("lxc veth", "host side", PURP), ("eBPF", "identity · policy", PURP),
            ("cilium_vxlan", "UDP 8472", PURP), ("enP7s7", "mgmt 10 GbE", TEAL), ("dgx-spark-2", "10.42.1.0/24", GREEN)]
    for i, (n, s, col) in enumerate(hops):
        b = ap(t, t1 + .3 + i * .45); x = 140 + i * 280
        node(ctx, x, 750, 230, 90, col, n, s, a=b)
        if i: arrow(ctx, [(x - 46, 795), (x - 4, 795)], MUT, b, t, t1 + .3 + i * .45, flow=False)

NETS = [("Management", "10 GbE enP7s7 · 192.168.0.0/24", "SSH · API :6443 · MetalLB IPs · VXLAN between Sparks", "node IP", TEAL),
        ("Pod overlay", "Cilium eBPF · VXLAN on top of mgmt", "pod ↔ pod · Services · DNS (root AND vCluster pods)", "10.42.0.0/16", PURP),
        ("CX-7 fabric", "2× QSFP 200 GbE · RoCE", "NCCL · NFS-RDMA · KV-cache transfer", "invisible · Multus net1", GREEN)]

def sc_idea(ctx, t, c):
    cu = [x[0] for x in c]
    text(ctx, 100, 145, "3 networks · Kubernetes sees one", 34, TXT, ap(t, cu[0] + .2), bold=True)
    for i, (n, hw, carries, view, col) in enumerate(NETS):
        k = ap(t, cu[0] + 1 + i * .3) if i == 1 else ap(t, cu[1] + .3 + i * 1.6)
        y = 175 + i * 160
        box(ctx, 100, y + (1 - k) * 12, 900, 140, PANEL, k, stroke=col, lw=3)
        box(ctx, 100, y + (1 - k) * 12, 16, 140, col, k, r=4)
        text(ctx, 140, y + 45, n, 28, TXT, k, bold=True)
        font(ctx, 19, bold=True); w = tw(ctx, view) + 28
        chip(ctx, 975 - w, y + 18, view, col, k, 19, 38)
        text(ctx, 140, y + 85, hw, 20, LGRAY, k, mono=True)
        text(ctx, 140, y + 122, carries, 22, MUT, k)
    k = ap(t, cu[2])
    box(ctx, 1050, 175, 770, 460, (0.10, 0.09, 0.06), k, stroke=AMBER)
    text(ctx, 1085, 228, "Analogy · an office campus", 28, TXT, k, bold=True)
    rows = [("internal mail", "every desk has an address", "pod overlay", PURP),
            ("envelope on the road", "between buildings", "VXLAN over mgmt", TEAL),
            ("private freight line", "the mail room never touches it", "RDMA on the CX-7", GREEN)]
    for i, (h, d, m, col) in enumerate(rows):
        kk = ap(t, cu[2] + .6 + i * 1.6); y = 270 + i * 120
        square(ctx, 1085, y + 8, col, 28, kk)
        text(ctx, 1130, y + 32, h, 27, TXT, kk, bold=True)
        text(ctx, 1130, y + 68, d, 22, MUT, kk)
        text(ctx, 1790, y + 32, "= " + m, 22, col if col != PURP else (0.70, 0.55, 1.0), kk, bold=True, align="r")
    k = ap(t, cu[3])
    box(ctx, 100, 680, 1720, 200, (0.06, 0.12, 0.2), k, stroke=BLUE, lw=3)
    text(ctx, 130, 725, "a vCluster has no network of its own", 28, TXT, k, bold=True)
    node(ctx, 130, 755, 440, 100, GRAY, "dev-lab · lab-tools/echo", "what the tenant sees", a=ap(t, cu[3] + .5))
    arrow(ctx, [(574, 805), (636, 805)], LGRAY, 1, t, cu[3] + .8, flow=False)
    text(ctx, 605, 850, "syncer", 17, LGRAY, ap(t, cu[3] + .9), mono=True, align="c")
    node(ctx, 640, 755, 640, 100, PURP, "root pod · 10.42.0.23", "vc-dev-lab/echo-…-x-lab-tools-x-dev-lab", a=ap(t, cu[3] + 1.1))
    arrow(ctx, [(1284, 805), (1346, 805)], LGRAY, 1, t, cu[3] + 1.4, flow=False)
    node(ctx, 1350, 755, 440, 100, TEAL, "root Cilium datapath", "one for everyone", a=ap(t, cu[3] + 1.6))

def sc_hld(ctx, t, c):
    cu = [x[0] for x in c]
    b0 = ap(t, cu[0] + .2)
    group(ctx, 60, 110, 1800, 640, "dgx-spark-1 · node IP 192.168.0.100 · podCIDR 10.42.0.0/24", b0, col=TEAL, bottom=True)
    group(ctx, 90, 140, 470, 300, "root ns vc-dev-lab (dev-lab's pods)", b0, dash=[8, 5])
    node(ctx, 110, 190, 430, 100, GRAY, "netshoot pod", "eth0 10.42.0.15/32", a=ap(t, cu[0] + .5))
    node(ctx, 110, 320, 430, 100, GRAY, "echo pod", "eth0 10.42.0.23/32", a=ap(t, cu[0] + .7))
    group(ctx, 90, 470, 470, 140, "root ns ingress (LLM stack, no syncer)", ap(t, cu[0] + .9), dash=[8, 5])
    node(ctx, 110, 515, 430, 75, GRAY, "traefik-lab-… · 10.42.0.40", a=ap(t, cu[0] + .9))
    # veths + cilium_host
    k = ap(t, cu[1])
    node(ctx, 620, 200, 240, 80, PURP, "lxc…a", "from-container", a=k)
    node(ctx, 620, 330, 240, 80, PURP, "lxc…b", "to-container", a=ap(t, cu[1] + .3))
    arrow(ctx, [(544, 240), (616, 240)], LGRAY, 1, t, cu[1] + .2, both=True, flow=False)
    arrow(ctx, [(544, 370), (616, 370)], LGRAY, 1, t, cu[1] + .4, both=True, flow=False)
    if t > cu[1] + .5: text(ctx, 580, 300, "veth pair", 16, LGRAY, ap(t, cu[1] + .5), mono=True, align="c")
    node(ctx, 920, 190, 320, 95, PURP, "cilium_host", "router IP in 10.42.0.0/24", a=ap(t, cu[1] + .8))
    arrow(ctx, [(864, 240), (916, 240)], PURP, 1, t, cu[1] + 1.0)
    # eBPF decision + local redirect
    k = ap(t, cu[2])
    node(ctx, 900, 330, 360, 100, RED, "eBPF lookup", "local? · identity · policy", a=k)
    arrow(ctx, [(1080, 285), (1080, 326)], PURP, 1, t, cu[2] + .2, flow=False)
    arrow(ctx, [(896, 380), (864, 380)], GREEN, 1, t, cu[2] + .6, flow=False, lw=4)
    if t > cu[2] + .8: text(ctx, 880, 460, "local → redirect to lxc…b", 18, GREEN, ap(t, cu[2] + .8), bold=True, mono=True, align="c")
    if t > cu[2] + 1.5: text(ctx, 880, 490, "no bridge · no per-pod route", 18, LGRAY, ap(t, cu[2] + 1.5), mono=True, align="c")
    # vxlan + NIC + spark-2
    k = ap(t, cu[3])
    node(ctx, 920, 520, 320, 90, PURP, "cilium_vxlan", "VXLAN · UDP 8472", a=k)
    arrow(ctx, [(1180, 430), (1180, 516)], PURP, 1, t, cu[3] + .2, "remote podCIDR", (1180, 475))
    node(ctx, 900, 645, 360, 90, TEAL, "mgmt enP7s7", "192.168.0.100 · MTU 1500", a=ap(t, cu[3] + .5))
    arrow(ctx, [(1080, 610), (1080, 641)], TEAL, 1, t, cu[3] + .6, flow=False)
    k2 = ap(t, cu[3] + 1.0)
    group(ctx, 1160, 790, 700, 100, "", k2, dash=[8, 5])
    text(ctx, 1185, 832, "dgx-spark-2", 22, TXT, k2, bold=True)
    text(ctx, 1185, 864, "192.168.0.101 · 10.42.1.0/24", 17, MUT, k2, mono=True)
    node(ctx, 1480, 800, 190, 80, PURP, "cilium_vxlan", a=k2)
    node(ctx, 1690, 800, 150, 80, GRAY, "pod C", "10.42.1.7", a=k2)
    arrow(ctx, [(1264, 690), (1310, 690), (1310, 772), (1575, 772), (1575, 796)], TEAL, 1, t, cu[3] + 1.2, "outer .100 → .101 · UDP 8472", (1440, 772), lw=4)
    # agent, Hubble, kube-proxy, CX-7
    k = ap(t, cu[4])
    node(ctx, 1340, 145, 490, 95, RED, "cilium-agent (DaemonSet)", "NetworkPolicy + CNP → eBPF maps", a=k)
    arrow(ctx, [(1340, 215), (1290, 215), (1290, 380), (1264, 380)], RED, 1, t, cu[4] + .3, dash=[8, 6])
    node(ctx, 1340, 270, 490, 85, ORANGE, "Hubble relay + UI", ":31235", a=ap(t, cu[4] + .5))
    arrow(ctx, [(1585, 240), (1585, 266)], ORANGE, 1, t, cu[4] + .6, flow=False)
    node(ctx, 1340, 385, 490, 85, DARK, "kube-proxy (iptables)", "Services · Chapter 09", a=ap(t, cu[4] + 1.2))
    node(ctx, 1340, 520, 490, 95, GREEN, "CX-7 enp1s0f1np1", "Multus net1 · RDMA · not the overlay", a=ap(t, cu[4] + 1.8))

CLANES = [("netshoot pod\n10.42.0.15", GRAY), ("lxc of\nnetshoot", PURP), ("Cilium eBPF maps\nipcache · policy", PURP),
          ("lxc of\necho", PURP), ("echo pod\n10.42.0.23:8080", GRAY), ("Hubble\n(cilium-agent)", ORANGE)]
CMSGS = [(1, 0, 1, "SYN → 10.42.0.23:8080 · mtu 1450"), (1, 1, 2, "ipcache lookup 10.42.0.23"), (1, 2, 1, "local endpoint · identity 40213"),
         (2, 1, 3, "redirect (no bridge)"), (2, 3, 2, "ingress policy of 40213 for 40877?"),
         (3, 2, 3, "allowed"), (3, 3, 4, "deliver on eth0"), (3, 3, 5, "flow event · FORWARDED"), (3, 4, 0, "SYN-ACK · same path back (conntrack)")]

def sc_conn(ctx, t, c):
    lx = [210 + i * 300 for i in range(6)]
    seqdiag(ctx, t, c, CLANES, CMSGS, lx, top=110, bottom=880, y0=225, step=52, lane_w=250)
    k = ap(t, c[1][0] + 4.5)
    box(ctx, 360, 730, 1200, 110, PANEL, k, stroke=TEAL, fa=.97)
    text(ctx, 960, 775, "a 10.42.1.x destination → cilium_vxlan · UDP 8472 to 192.168.0.101", 23, TXT, k, bold=True, align="c")
    text(ctx, 960, 812, "the only point where a second Spark changes the path", 21, MUT, k, align="c")

ADDR = [("192.168.0.0/24", "management · node IPs .100 / .101", TEAL),
        ("192.168.0.110–119", "MetalLB: .111 dev-lab · .112 dev-llms · .115 Traefik", TEAL),
        ("10.42.0.0/16", "pods · one /24 per node · root + synced pods", PURP),
        ("10.43.0.0/16", "Service ClusterIPs · root DNS 10.43.0.10", BLUE),
        ("192.168.100/101.0/24", "CX-7 point-to-point · Multus cx7-a / cx7-b", GREEN)]

def sc_addr(ctx, t, c):
    cu = [x[0] for x in c]
    text(ctx, 100, 150, "Address plan", 34, TXT, ap(t, cu[0] + .2), bold=True)
    for i, (r, d, col) in enumerate(ADDR):
        k = ap(t, cu[0] + 1 + i * .3) if i < 2 or i == 4 else ap(t, cu[1] + .3 + (i - 2) * 1.5)
        y = 175 + i * 62
        hi = (i in (2, 3)) and t > cu[1]
        box(ctx, 100, y, 1720, 52, PANEL, k, stroke=col if hi else LINE, lw=3 if hi else 2, r=10)
        square(ctx, 120, y + 15, col, 22, k)
        text(ctx, 160, y + 35, r, 23, TXT, k, bold=True, mono=True)
        text(ctx, 560, y + 35, d, 23, MUT if not hi else TXT, k)
    k = ap(t, cu[2])
    text(ctx, 100, 550, "MTU budget · 1500 − 50 = 1450", 34, TXT, k, bold=True)
    X, Y, Wd, Hh = 100, 575, 1500, 90
    sc = Wd / 1500
    box(ctx, X, Y, Wd, Hh, TEAL, k, r=10)
    text(ctx, X + 24, Y + 58, "management LAN · MTU 1500", 30, (1, 1, 1), k, bold=True)
    kk = ap(t, cu[2] + 2.0, .7)
    if kk > 0:
        box(ctx, X, Y, 1450 * sc, Hh, PURP, kk, r=10)
        text(ctx, X + 24, Y + 58, "pod route MTU 1450", 30, (1, 1, 1), kk, bold=True)
        box(ctx, X + 1450 * sc, Y, 50 * sc, Hh, AMBER, kk, r=4)
        text(ctx, X + Wd + 20, Y + 40, "+50 B", 26, AMBER, kk, bold=True)
        text(ctx, X + Wd + 20, Y + 72, "VXLAN", 22, AMBER, kk, bold=True)
        text(ctx, X + Wd, Y - 12, "mgmt MTU 1500 ↓", 20, TEAL, kk, bold=True, align="r")
    kk = ap(t, cu[2] + 4.0)
    text(ctx, 100, 715, "same node: no VXLAN at all, but the route MTU is 1450 anyway", 23, TXT, kk)
    text(ctx, 100, 752, "Multus net1 on the CX-7: MTU 9000 (the NAD sets it)", 23, GREEN, kk)
    k = ap(t, cu[3])
    box(ctx, 100, 785, 1720, 95, (0.20, 0.07, 0.07), k, stroke=RED)
    text(ctx, 960, 845, "MTU mismatch between nodes → small requests work, large responses hang", 28, TXT, k, bold=True, align="c")

LABELS = [("k8s:io.kubernetes.pod.namespace=vc-dev-lab", "the root namespace · the root admin writes policy on it", BLUE),
          ("k8s:app=echo", "the tenant's own labels, copied by the syncer", LGRAY),
          ("k8s:vcluster.loft.sh/namespace=lab-tools", "added by the syncer · tells inner namespaces apart", PURP)]

def sc_policy(ctx, t, c):
    cu = [x[0] for x in c]
    k = ap(t, cu[0] + .2)
    text(ctx, 100, 150, "Security identity = labels → a number", 34, TXT, k, bold=True)
    box(ctx, 100, 175, 880, 420, PANEL, ap(t, cu[1]), stroke=LINE)
    text(ctx, 130, 220, "root pod echo-…-x-lab-tools-x-dev-lab", 22, MUT, ap(t, cu[1]), mono=True)
    for i, (lab, src, col) in enumerate(LABELS):
        kk = ap(t, cu[1] + .5 + i * 1.6); y = 270 + i * 100
        square(ctx, 130, y - 18, col, 20, kk)
        text(ctx, 165, y, lab, 21, TXT, kk, bold=True, mono=True)
        text(ctx, 165, y + 34, src, 21, MUT, kk)
    kk = ap(t, cu[0] + 2.5)
    box(ctx, 100, 620, 880, 90, PURP, kk, fa=.9)
    text(ctx, 540, 676, "identity 40213 → policy compiled into eBPF maps", 26, (1, 1, 1), kk, bold=True, align="c")
    k = ap(t, cu[2])
    box(ctx, 1040, 175, 780, 200, PANEL, k, stroke=LGRAY, lw=3)
    text(ctx, 1070, 220, "Tenant · written in the vCluster", 26, TXT, k, bold=True)
    text(ctx, 1070, 262, "default-deny-ingress · allow-same-namespace", 20, LGRAY, k, mono=True)
    text(ctx, 1070, 300, "→ translated to vc-dev-lab as", 21, MUT, k)
    text(ctx, 1070, 336, "…-x-tenant-alpha-x-dev-lab", 20, LGRAY, k, mono=True)
    kk = ap(t, cu[2] + 3.0)
    box(ctx, 1040, 400, 780, 200, PANEL, kk, stroke=RED, lw=3)
    text(ctx, 1070, 445, "Platform · written on the root", 26, TXT, kk, bold=True)
    text(ctx, 1070, 487, "CiliumNetworkPolicy vcluster-boundary", 20, (1, .55, .5), kk, mono=True)
    text(ctx, 1070, 525, "allow observability (Prometheus)", 21, MUT, kk)
    text(ctx, 1070, 561, "DENY the other vCluster's namespace", 21, TXT, kk, bold=True)
    kk = ap(t, cu[2] + 4.5)
    box(ctx, 1040, 625, 780, 85, TEAL, kk, fa=.85)
    text(ctx, 1430, 678, "one Cilium datapath enforces both", 26, (1, 1, 1), kk, bold=True, align="c")
    k = ap(t, cu[3])
    box(ctx, 100, 740, 1720, 140, (0.06, 0.12, 0.2), k, stroke=BLUE, lw=3)
    text(ctx, 130, 792, "deny beats allow: no tenant policy can reopen the boundary", 28, TXT, k, bold=True)
    text(ctx, 130, 840, "llm-serving (no vCluster): one plain root NetworkPolicy · allow-ingress-and-same-namespace", 22, MUT, ap(t, cu[3] + 2.5))

TASKS = [("1", "Deploy tools", "mac"), ("2", "Pod's path", "mac+spark"), ("3", "Hubble · tcpdump", "mac"), ("4", "Prove the MTU", "mac"),
         ("5", "Policies", "mac"), ("6", "Enforce · drill", "spark+mac"), ("7", "VXLAN (2 Sparks)", "mac+spark")]
LAB_TITLE = "Lab · follow a packet, then lock it down"
LAB_SUB = "low risk: breakfix 06 is scripted and reversible"

TERMS = {
 "t1": dict(title="Task 1 · Deploy the tools", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "export KUBECONFIG=\"$PWD/../../01-Ansible/lab/.cache/kubeconfig-spark-lab.yaml\""),
   (0, "cmd", "kubectl --context spark-root apply -k manifests/root/00-platform && kubectl --context spark-root apply -k manifests/root/30-networking"),
   (0, "out", ["namespace/platform-tools created", "…", "deployment.apps/netshoot-host created"]),
   (0, "cmd", "kubectl --context dev-lab apply -k manifests/dev-lab/00-platform && kubectl --context dev-lab apply -k manifests/dev-lab/30-networking"),
   (0, "out", ["namespace/lab-tools created", "namespace/tenant-alpha created", "namespace/tenant-beta created", "service/echo created", "service/echo-headless created", "deployment.apps/echo created", "deployment.apps/netshoot created", "…"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools get pods -o wide"),
   (1, "out", ["NAME            READY   STATUS    IP            NODE", "echo-…          1/1     Running   10.42.0.23    dgx-spark-1",
               "echo-…          1/1     Running   10.42.0.…     dgx-spark-1", "netshoot-…      1/1     Running   10.42.0.15    dgx-spark-1", "dns-default …   dns-ndots1 …   Running"]),
   (1, "cmd", "kubectl --context spark-root -n vc-dev-lab get pods -o wide | grep -E 'echo|netshoot'"),
   (1, "out", ["echo-…-x-lab-tools-x-dev-lab       1/1   Running   …   10.42.0.23", "netshoot-…-x-lab-tools-x-dev-lab   1/1   Running   …   10.42.0.15", "…"]),
   (1, "cmd", "kubectl --context spark-root -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg status --brief"),
   (1, "out", ["OK"])],
   side=[("export KUBECONFIG=…", "the lab kubeconfig: spark-root, dev-lab, dev-llms", 0), ("apply -k root/00-platform, 30-networking", "netshoot-host: hostNetwork, hostPID, NET_ADMIN", 1),
         ("apply -k dev-lab/00-platform, 30-networking", "tenants, lab-tools: netshoot, echo ×3 on :8080, dns-lab", 2), ("get pods -o wide (twice)", "same IPs: tenant names, then root names", 3),
         ("cilium-dbg status --brief", "OK: the Cilium agent is healthy", 5)]),
 "t2": dict(title="Task 2 · Walk a pod's path", where="mac", path="any folder", items=[
   (0, "cmd", "ECHO=$(kubectl --context dev-lab -n lab-tools get pod -l app=echo -o jsonpath='{.items[0].metadata.name}')"),
   (0, "where", ("spark", "~/technical-depth/02-Kubernetes/lab")),
   (0, "cmd", "cd ~/technical-depth/02-Kubernetes/lab"),
   (0, "cmd", "ECHO=echo-5d8f7c9b4-k2x7q        # the name from the MacBook"),
   (0, "cmd", "scripts/pod-netns.sh lab-tools \"$ECHO\" dev-lab"),
   (1, "out", ["[....] dev-lab lab-tools/echo-5d8f7c9b4-k2x7q runs on the root as vc-dev-lab/echo-5d8f7c9b4-k2x7q-x-lab-tools-x-dev-lab",
               "pod vc-dev-lab/echo-…-x-lab-tools-x-dev-lab  ip=10.42.0.23  container-pid=412233",
               "── inside the pod netns", "eth0@if27        UP             10.42.0.23/32 fe80::…/64",
               "default via 10.42.0.147 dev eth0 mtu 1450", "── host side",
               "eth0 (in pod) ⇄ lxc8c1e2f0a9b3d (on host, a Cilium lxc* veth), ifindex 27", "cilium_host@cilium_net  UP  10.42.0.147/32 …",
               "vxlan external … dstport 8472 …", "── route the host uses to reach the pod", "10.42.0.23 via 10.42.0.147 dev cilium_host src 10.42.0.147",
               "── Cilium's view of this endpoint (identity, policy)", "ENDPOINT  POLICY (ingress)  POLICY (egress)  IDENTITY  IPv4         STATUS",
               "1834      Enabled           Disabled         40213     10.42.0.23   ready", "          k8s:app=echo  k8s:io.kubernetes.pod.namespace=vc-dev-lab …"])],
   side=[("ECHO=$(… -l app=echo …)", "the tenant's pod name, read on the MacBook", 0), ("cd ~/technical-depth/…/lab", "the repo copy on the Spark", 1),
         ("pod-netns.sh lab-tools $ECHO dev-lab", "finds the root copy, enters its netns (crictl PID + nsenter)", 3),
         ("/32 · via cilium_host mtu 1450", "no subnet on the link: every packet goes to the host side", 3),
         ("POLICY (ingress) Enabled", "vcluster-boundary selects every pod in vc-dev-lab", 3)]),
 "t3": dict(title="Task 3 · Watch packets: Hubble and tcpdump", where="mac", path="any folder", items=[
   (0, "cmd", "ECHO_IP=$(kubectl --context dev-lab -n lab-tools get pod -l app=echo -o jsonpath='{.items[0].status.podIP}')"),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- curl -s \"$ECHO_IP:8080\"; echo"),
   (0, "out", ["echo-5d8f7c9b4-k2x7q"]),
   (0, "cmd", "kubectl --context spark-root -n kube-system exec ds/cilium -c cilium-agent -- hubble observe --ip \"$ECHO_IP\" --port 8080 --last 6"),
   (0, "out", ["… vc-dev-lab/netshoot-…-x-lab-tools-x-dev-lab:51842 (ID:40877) -> vc-dev-lab/echo-…-x-lab-tools-x-dev-lab:8080 (ID:40213) to-endpoint FORWARDED (TCP Flags: SYN)",
               "… vc-dev-lab/echo-…:8080 (ID:40213) <> vc-dev-lab/netshoot-…:51842 (ID:40877) to-endpoint FORWARDED (TCP Flags: SYN, ACK)",
               "… FORWARDED (TCP Flags: ACK, PSH)"]),
   (1, "cmd", "PID=412233        # container-pid printed by pod-netns.sh"),
   (1, "cmd", "kubectl --context spark-root -n platform-tools exec deploy/netshoot-host -- nsenter -t \"$PID\" -n tcpdump -ni eth0 tcp port 8080 -c 6 &"),
   (1, "cmd", "sleep 2; kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- curl -s \"$ECHO_IP:8080\"; echo; wait"),
   (1, "out", ["IP 10.42.0.15.51842 > 10.42.0.23.8080: Flags [S], …", "IP 10.42.0.23.8080 > 10.42.0.15.51842: Flags [S.], …",
               "IP 10.42.0.15.51842 > 10.42.0.23.8080: Flags [.], …", "IP 10.42.0.15.51842 > 10.42.0.23.8080: Flags [P.], … HTTP: GET / HTTP/1.1",
               "IP 10.42.0.23.8080 > 10.42.0.15.51842: Flags [P.], … HTTP: HTTP/1.1 200 OK", "…", "6 packets captured"])],
   side=[("exec netshoot -- curl $ECHO_IP:8080", "straight to one pod's IP: no Service", 1), ("hubble observe --ip … --port 8080", "root names, ID:… identities, FORWARDED", 2),
         ("nsenter -t $PID -n tcpdump", "netshoot-host (hostPID) enters the echo pod's netns", 4),
         ("10.42.0.x ⇄ 10.42.0.x", "no NAT, no VXLAN header on one node", 5), ("UI", "http://192.168.0.100:31235 · ns vc-dev-lab", 5)]),
 "t4": dict(title="Task 4 · Prove the MTU", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- ip link show eth0 | grep -o 'mtu [0-9]*'"),
   (0, "out", ["mtu 1500"]),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- ip route | grep -o 'mtu [0-9]*'"),
   (0, "out", ["mtu 1450"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- ping -c2 -M do -s 1422 \"$ECHO_IP\"   # 1422+28 = 1450"),
   (1, "out", ["PING 10.42.0.23 (10.42.0.23) 1422(1450) bytes of data.", "1430 bytes from 10.42.0.23: icmp_seq=1 …", "1430 bytes from 10.42.0.23: icmp_seq=2 …",
               "2 packets transmitted, 2 received, 0% packet loss, …"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- ping -c2 -M do -s 1423 \"$ECHO_IP\""),
   (1, "out", ["PING 10.42.0.23 (10.42.0.23) 1423(1451) bytes of data.", "ping: local error: message too long, mtu=1450",
               "ping: local error: message too long, mtu=1450", "2 packets transmitted, 0 received, +2 errors, 100% packet loss, …"])],
   side=[("ip link show eth0", "the interface may show 1500", 0), ("ip route", "mtu 1450: the value that counts", 1),
         ("ping -M do -s 1422", "1422 + 28 header bytes = 1450 → fits", 2), ("ping -M do -s 1423", "one byte too big: message too long", 3)]),
 "t5": dict(title="Task 5 · NetworkPolicies: prove isolation", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context dev-lab apply -k manifests/dev-lab/10-tenancy"),
   (0, "cmd", "kubectl --context dev-llms apply -k manifests/dev-llms/00-platform && kubectl --context dev-llms apply -k manifests/dev-llms/10-tenancy"),
   (0, "cmd", "kubectl --context spark-root apply -k manifests/root-llms/00-platform && kubectl --context spark-root apply -k manifests/root-llms/10-tenancy"),
   (0, "cmd", "scripts/install-addons.sh traefik && kubectl --context spark-root apply -k manifests/root-llms/40-ingress"),
   (0, "cmd", "kubectl --context spark-root apply -k manifests/root/05-vclusters        # vcluster-boundary"),
   (0, "cmd", "for ns in tenant-alpha tenant-beta; do kubectl --context dev-lab -n $ns run probe --image=nicolaka/netshoot:v0.13 --restart=Never --overrides='{… socat TCP-LISTEN:8080 … SYSTEM:echo ok …}'; done"),
   (0, "cmd", "kubectl --context dev-llms -n llm-sandbox run probe --image=nicolaka/netshoot:v0.13 --restart=Never -- sleep 3600; A=$(kubectl --context dev-lab -n tenant-alpha get pod probe -o jsonpath='{.status.podIP}')   # + MOCK_IP"),
   (1, "where", ("mac", "any folder")),
   (1, "cmd", "kubectl --context dev-lab -n tenant-alpha exec probe -- nc -z -w3 \"$A\" 8080 && echo \"same-namespace allowed ✔\""),
   (1, "out", ["same-namespace allowed ✔"]),
   (1, "cmd", "kubectl --context dev-lab -n tenant-beta exec probe -- nc -z -w3 \"$A\" 8080 && echo \"LEAK\" || echo \"blocked ✔ (beta → alpha, default-deny-ingress)\""),
   (1, "out", ["blocked ✔ (beta → alpha, default-deny-ingress)", "blocked ✔ (lab-tools → alpha)", "DNS allowed ✔ (egress not restricted)", "allowed ✔ (lab-tools → echo, same vCluster)"]),
   (1, "cmd", "kubectl --context dev-llms -n llm-sandbox exec probe -- nc -z -w3 \"$ECHO_IP\" 8080 && echo \"LEAK\" || echo \"blocked ✔ (dev-llms → dev-lab, vcluster-boundary)\""),
   (1, "out", ["blocked ✔ (dev-llms → dev-lab, vcluster-boundary)", "blocked ✔ (dev-lab → llm-serving)", "blocked ✔ (dev-llms → llm-serving)", "200      # mock-llm-canary → mock-llm, same namespace"])],
   side=[("apply -k dev-lab/10-tenancy", "default-deny-ingress + allow-same-namespace", 0), ("root-llms 00/10/40 + traefik", "llm-serving, its policy, mock-llm behind Traefik", 2),
         ("apply -k root/05-vclusters", "the two vcluster-boundary CiliumNetworkPolicies", 4), ("run probe (×3)", "socat answers ok on :8080 · alpha, beta, llm-sandbox", 5),
         ("nc -z … && echo LEAK || echo blocked", "each line names the layer that decides", 7)]),
 "t6": dict(title="Task 6 · Where is it enforced? Then breakfix 06", where="spark", path="~", items=[
   (0, "cmd", "sudo iptables-save | grep -c -i -E 'NWPLCY|POD-FW'"),
   (0, "out", ["0"]),
   (0, "where", ("mac", "any folder")),
   (0, "cmd", "kubectl --context spark-root -n vc-dev-lab get networkpolicy"),
   (0, "out", ["NAME                                            POD-SELECTOR   AGE", "allow-same-namespace-x-tenant-alpha-x-dev-lab   …              …",
               "default-deny-ingress-x-tenant-alpha-x-dev-lab   …              …", "…-x-tenant-beta-x-dev-lab                       …              …"]),
   (0, "cmd", "kubectl --context spark-root get ciliumnetworkpolicy -A"),
   (0, "out", ["NAMESPACE     NAME                AGE", "vc-dev-lab    vcluster-boundary   …", "vc-dev-llms   vcluster-boundary   …"]),
   (0, "cmd", "kubectl --context spark-root -n kube-system exec ds/cilium -c cilium-agent -- hubble observe --verdict DROPPED --last 10"),
   (0, "out", ["… vc-dev-llms/probe-x-llm-sandbox-x-dev-llms (ID:…) -> vc-dev-lab/echo-…:8080 (ID:40213) Policy denied DROPPED (TCP Flags: SYN)"]),
   (1, "where", ("mac", "02-Kubernetes/lab")),
   (1, "cmd", "scripts/breakfix.sh inject 06"),
   (1, "cmd", "curl -s -m5 -H 'Host: llm.lab.local' http://192.168.0.115/v1/models || echo \"times out\""),
   (1, "out", ["times out"]),
   (1, "cmd", "kubectl --context spark-root -n llm-serving get netpol"),
   (1, "out", ["NAME                POD-SELECTOR   AGE", "bf06-default-deny   <none>         …     # allow-ingress-and-same-namespace is gone"]),
   (1, "cmd", "scripts/breakfix.sh answer 06; scripts/breakfix.sh reset 06; scripts/verify.sh ingress"),
   (1, "out", ["…", "[PASS] …"])],
   side=[("iptables-save | grep -c …", "0: no policy chains in iptables", 0), ("get networkpolicy -n vc-dev-lab", "the tenant's policies, translated names", 1),
         ("get ciliumnetworkpolicy -A", "vcluster-boundary in vc-dev-lab and vc-dev-llms", 2), ("hubble observe --verdict DROPPED", "Policy denied, with both identities", 3),
         ("breakfix.sh inject 06", "deletes the serving policy, adds bf06-default-deny", 4), ("reset 06 · verify.sh ingress", "Traefik reaches mock-llm again", 7)]),
 "t7": dict(title="Task 7 · (2 Sparks) VXLAN on the wire vs RDMA", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context dev-lab -n lab-tools scale deploy echo --replicas=4"),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools get pods -l app=echo -o wide"),
   (0, "out", ["NAME     READY   STATUS    IP           NODE", "echo-…   1/1     Running   10.42.0.23   dgx-spark-1", "echo-…   1/1     Running   10.42.1.…    dgx-spark-2", "…"]),
   (0, "where", ("spark", "~")),
   (0, "cmd", "sudo tcpdump -ni enP7s7 udp port 8472 -c 4 -vv"),
   (0, "out", ["… 192.168.0.100.<port> > 192.168.0.101.8472: VXLAN, flags [I] (0x08), vni …", "    IP 10.42.0.… > 10.42.1.…: …      # the inner pod packet", "…"]),
   (1, "where", ("mac", "any folder")),
   (1, "cmd", "kubectl --context spark-root -n kube-system exec ds/cilium -c cilium-agent -- cilium-dbg bpf tunnel list"),
   (1, "out", ["10.42.1.0/24   →   192.168.0.101"]),
   (1, "out", ["# overlay iperf3: under ~9.4 Gb/s · ib_write_bw on the CX-7: ~185–195 Gb/s"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools scale deploy echo --replicas=3"),
   (1, "out", ["deployment.apps/echo scaled"])],
   side=[("scale deploy echo --replicas=4", "the root scheduler spreads pods over both Sparks", 0), ("tcpdump -ni enP7s7 udp port 8472", "outer packets on the management NIC", 2),
         ("VNI field", "carries the source's security identity", 2), ("cilium-dbg bpf tunnel list", "podCIDR → node IP", 3),
         ("one Spark?", "skip it: no packets on 8472, empty tunnel list", 4)]),
}

def sc_end(ctx, t, c):
    t0, t1 = c[0][0], c[1][0]
    text(ctx, 120, 180, "If something's off", 36, AMBER, ap(t, t0), bold=True)
    items = [("Small pages work, big responses hang", "MTU mismatch → same MTU on every node, restart Cilium"),
             ("LEAK inside dev-lab", "no …-x-tenant-alpha-x-dev-lab copy on the root"),
             ("LEAK between vClusters", "vcluster-boundary missing: kubectl get cnp -A")]
    for i, (h, d) in enumerate(items):
        b = ap(t, t0 + .4 + i * 2.6)
        box(ctx, 120, 205 + i * 128, 900, 112, PANEL, b, stroke=AMBER)
        text(ctx, 150, 250 + i * 128, h, 27, TXT, b, bold=True)
        text(ctx, 150, 290 + i * 128, d, 22, MUT, b)
    text(ctx, 1090, 180, "You can now…", 36, GREEN, ap(t, t0 + .2), bold=True)
    checks = ["trace a vCluster pod to its lxc veth", "read Hubble's root names + identities", "explain 1500 − 50 = 1450",
              "prove tenant AND vCluster isolation", "say why NCCL avoids the overlay"]
    for i, s in enumerate(checks):
        b = ap(t, t0 + .4 + i * .3)
        check(ctx, 1095, 210 + i * 62, GREEN, b); text(ctx, 1140, 232 + i * 62, s, 25, TXT, b)
    b = ap(t, t1)
    box(ctx, 120, 610, 1680, 220, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 170, 690, "NEXT", 26, MACC, b, bold=True)
    text(ctx, 170, 755, "Chapter 09 · kube-proxy & ClusterIP mechanics", 52, TXT, b, bold=True)
    text(ctx, 170, 805, "iptables, EndpointSlices, conntrack, headless Services", 26, MUT, b)

DRAW = dict(title=sc_title, idea=sc_idea, hld=sc_hld, conn=sc_conn, addr=sc_addr, policy=sc_policy, labintro=sc_labintro, end=sc_end)
SECTION = dict(title="Intro", idea="The big idea", hld="Architecture", conn="One connection", addr="Addresses & MTU", policy="Identity & policy",
               labintro="Lab", t1="Lab · Task 1", t2="Lab · Task 2", t3="Lab · Task 3", t4="Lab · Task 4", t5="Lab · Task 5",
               t6="Lab · Task 6", t7="Lab · Task 7", end="Wrap-up")

def where_badge(ctx, x, y, where, a=1.0, size=22):
    col = SPARKC if where == "spark" else MACC
    s = "▶ dgx-spark-1" if where == "spark" else "▶ MacBook"
    font(ctx, size, bold=True, mono=True); w = tw(ctx, s) + 24
    box(ctx, x, y, w, size + 18, col, a, fa=.18, stroke=col, r=8)
    text(ctx, x + 12, y + size + 3, s, size, col, a, bold=True, mono=True)
    return w

# ---------- terminal scenes (ch01 engine; adds: ("where", (host, path)) items for a host switch mid-scene,
# side entries (cmd, what, cmd_index) to pin a side card to a command, red "Error" lines) ----------
def term_style(line):
    if line.startswith("[PASS]"): return GREEN
    if line.startswith("[WARN]"): return AMBER
    if line.startswith("[FAIL]") or line.startswith(("Error", "error")): return RED
    if line.startswith("[....]") or line.startswith("#") or line.startswith("…"): return MUT
    return (0.80, 0.83, 0.87)

def host_label(where, path):
    return ("▶ dgx-spark-1 (ssh dgx-spark-1) · " if where == "spark" else "▶ MacBook · ") + path

def build_term(spec, c):
    """Returns list of (start_time, kind, text, type_dur) with times from cue starts."""
    ev, cur, last_cue = [], 0, -1
    for cue, kind, val in spec["items"]:
        if cue != last_cue:
            cur = max(cur, c[cue][0] + (.4 if cue == 0 else 0)); last_cue = cue
        if kind == "cmd":
            d = min(1.6, .25 + len(val) * .018)
            ev.append((cur, "cmd", val, d)); cur += d + .35
        elif kind == "where":
            ev.append((cur, "where", val, 0))
            ev.append((cur, "out", "# " + host_label(*val), 0)); cur += .45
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
    ev = build_term(spec, c)
    where, path = spec["where"], spec["path"]
    for e in ev:
        if e[1] == "where" and t >= e[0]: where, path = e[2]
    wc = SPARKC if where == "spark" else MACC
    text(ctx, X + 110, Y + 31, host_label(where, path), 19, wc, a, bold=True, mono=True)
    # Run badge
    square(ctx, X + Wt - 210, Y + 13, BLUE, 22, a); text(ctx, X + Wt - 178, Y + 31, "Run", 19, TXT, a, bold=True)
    shown_out = any(e[1] == "out" and t >= e[0] and not e[2].startswith("#") for e in ev)
    if shown_out:
        k = ap(t, min(e[0] for e in ev if e[1] == "out" and not e[2].startswith("#")))
        square(ctx, X + Wt - 130, Y + 13, GREEN, 22, k); text(ctx, X + Wt - 98, Y + 31, "Expected", 19, TXT, k, bold=True)
    FS, LH = 20, 29
    font(ctx, FS, mono=True); cw = tw(ctx, "M"); maxc = int((Wt - 50) / cw)
    rows = []
    for st, kind, val, d in ev:
        if t < st: break
        if kind == "where": continue
        if kind == "cmd":
            n = int(len(val) * min(1, (t - st) / d)); s = "$ " + val[:n]
            parts = [s[i:i + maxc] for i in range(0, max(len(s), 1), maxc)]
            for p in parts: rows.append((p, (0.95, 0.96, 0.97), True))
            if (t - st) < d + .3 and int(t * 2.5) % 2 == 0: rows.append(("CURSOR", None, None))
        else:
            parts = [val[i:i + maxc] for i in range(0, len(val), maxc)] or [""]
            col = SPARKC if val.startswith("# ▶ dgx") else MACC if val.startswith("# ▶ Mac") else term_style(val)
            for p in parts: rows.append((p, col, False))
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
    for i, ent in enumerate(spec["side"]):
        cmd, what = ent[0], ent[1]
        idx = ent[2] if len(ent) > 2 else i
        tt = cmd_times[min(idx, len(cmd_times) - 1)] if cmd_times else 0
        if idx >= len(cmd_times): tt = ev[-1][0] if ev else 0
        k = ap(t, tt)
        lines = wrap(ctx, what, 500, 22)
        hgt = 60 + len(lines) * 30
        box(ctx, PX, y, 560, hgt, PANEL, max(.25, k) * a, stroke=LINE)
        text(ctx, PX + 20, y + 36, cmd, 19, BLUE if cmd[0] != "[" else term_style(cmd), max(.35, k), bold=True, mono=True)
        for j, l in enumerate(lines): text(ctx, PX + 20, y + 70 + j * 30, l, 22, TXT, max(.25, k))
        y += hgt + 16

def frame(ctx, sc, t, gtot):
    ctx.set_source_rgb(*BG); ctx.paint()
    c = sc["cues"]
    if sc["id"] in TERMS: sc_term(ctx, t, c, sc["id"])
    else: DRAW[sc["id"]](ctx, t, c)
    # header
    ctx.set_source_rgba(*BG, 1); ctx.rectangle(0, 0, W, 78); ctx.fill()
    text(ctx, 60, 50, HEADER, 22, MUT)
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
