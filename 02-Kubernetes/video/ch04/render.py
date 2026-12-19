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

# ---------- scene drawings · Chapter 04 ----------
HEADER = "02-Kubernetes · Chapter 04 · Nested Clusters with vCluster"
LGRAY = (0.75, 0.78, 0.82)

def chip(ctx, x, y, s, col, a=1.0, size=20, h=40):
    font(ctx, size, bold=True); w = tw(ctx, s) + 28
    box(ctx, x, y, w, h, col, a, fa=.22, stroke=col, r=h / 2)
    text(ctx, x + 14, y + h / 2 + size * .36, s, size, TXT, a, bold=True)
    return w

def chips_wrap(ctx, x, y, maxw, items, col, t, t0, step=.25, size=20, h=40, gap=12):
    cx, cy = x, y
    for i, s in enumerate(items):
        font(ctx, size, bold=True); w = tw(ctx, s) + 28
        if cx + w > x + maxw: cx = x; cy += h + 14
        cx += chip(ctx, cx, cy, s, col, ap(t, t0 + i * step), size, h) + gap
    return cy + h

def sc_title(ctx, t, c):
    a = ap(t, .2, .8)
    text(ctx, 140, 300, "02-KUBERNETES  ·  PART I  ·  CONTROL PLANE & THE NESTED LAB", 24, GREEN, a, bold=True)
    text(ctx, 140, 400, "Chapter 04", 92, TXT, a, bold=True)
    text(ctx, 140, 480, "Nested Clusters with vCluster", 52, TXT, ap(t, .5, .8))
    text(ctx, 140, 545, "a kubeadm root and two vClusters on one DGX Spark", 52, MUT, ap(t, .7, .8))
    chips = [("1 h", BLUE), ("Risk: low (recreate in a minute)", TEAL),
             ("Clusters: spark-root · dev-lab · dev-llms", PURP), ("1 DGX Spark · GB10", GREEN)]
    x = 140
    for i, (s, col) in enumerate(chips):
        b = ap(t, 1.0 + i * .2)
        font(ctx, 24, bold=True); w = tw(ctx, s) + 40
        box(ctx, x, 610, w, 52, col, b, fa=.22, stroke=col, r=26)
        text(ctx, x + 20, 645, s, 24, TXT, b, bold=True); x += w + 18
    t1 = c[1][0]
    hops = [("MacBook", GRAY), ("dev-llms API", GRAY), ("syncer", GRAY), ("root API", BLUE), ("scheduler", BLUE), ("kubelet", TEAL), ("GB10", GREEN)]
    x0, y0, bw = 140, 760, 200
    for i, (s, col) in enumerate(hops):
        b = ap(t, t1 + .3 + i * .45)
        node(ctx, x0 + i * 240, y0, bw, 70, col, s, a=b)
        if i: arrow(ctx, [(x0 + i * 240 - 38, y0 + 35), (x0 + i * 240 - 4, y0 + 35)], MUT, b, t, t1 + .3 + i * .45, flow=False)

def sc_idea(ctx, t, c):
    cu = [x[0] for x in c]
    b = ap(t, cu[0] + .2)
    text(ctx, 100, 165, "1 Spark = 1 node  ·  a datacenter = many clusters", 36, TXT, b, bold=True)
    # apartment building
    b = ap(t, cu[1])
    box(ctx, 80, 210, 820, 660, (0.10, 0.09, 0.06), b, stroke=AMBER)
    text(ctx, 120, 262, "Analogy · an apartment building", 30, TXT, b, bold=True)
    ctx.set_source_rgba(*LINE, b); ctx.move_to(130, 330); ctx.line_to(490, 290); ctx.line_to(850, 330); ctx.close_path(); ctx.fill()
    box(ctx, 140, 330, 700, 400, PANEL, b, stroke=LINE, r=6)
    flats = [("root flat", "owns the hardware · LLM stack", BLUE, 170, 360, 640, 140, 0),
             ("flat dev-lab", "own door + keys", GRAY, 170, 530, 305, 170, 1), ("flat dev-llms", "own door + keys", GRAY, 505, 530, 305, 170, 2)]
    for n, s, col, x, y, w, h, i in flats:
        k = ap(t, cu[1] + .5 + i * .6)
        box(ctx, x, y, w, h, col, k, fa=.35, stroke=col, r=8)
        text(ctx, x + 22, y + 46, n, 26, TXT, k, bold=True)
        text(ctx, x + 22, y + 82, s, 20, TXT, k * .85)
        if i:
            box(ctx, x + w - 70, y + h - 90, 44, 80, AMBER, k, fa=.5, stroke=AMBER, r=4)
            ctx.arc(x + w - 36, y + h - 50, 4, 0, 2 * math.pi); ctx.set_source_rgba(*TXT, k); ctx.fill()
    k = ap(t, cu[1] + 2.5)
    box(ctx, 140, 745, 700, 46, TEAL, k, fa=.3, stroke=TEAL, r=6)
    text(ctx, 490, 776, "shared plumbing: 1 node · 1 scheduler · 1 GPU", 21, TXT, k, bold=True, align="c")
    text(ctx, 490, 838, "the landlord (root quota) sets each flat's budget", 22, AMBER, ap(t, cu[1] + 3.2), align="c")
    # comparison table
    b = ap(t, cu[2])
    box(ctx, 940, 210, 900, 660, PANEL, b, stroke=LINE)
    text(ctx, 1290, 262, "namespaces", 24, MUT, b, bold=True, align="c")
    text(ctx, 1640, 262, "root + vClusters", 24, GREEN, b, bold=True, align="c")
    rows = [("team is cluster-admin", "no: CRDs global", "yes, inside", False, True),
            ("operator for one team", "clashes", "its vCluster", False, True),
            ("break the control plane", "breaks the lab", "only dev-lab", False, True),
            ("hard per-team budgets", "ns quotas", "root quota + inner", None, True),
            ("real nodes, drains", "yes", "root only", True, None)]
    for i, (q, ns, vc, okn, okv) in enumerate(rows):
        k = ap(t, cu[2] + .4 + i * .7); y = 300 + i * 108
        box(ctx, 960, y, 860, 92, (0.03, 0.04, 0.055), k, stroke=LINE, r=10)
        para(ctx, 985, y + 40, q, 200, 21, TXT, k, bold=True)
        for x, s, ok in ((1290, ns, okn), (1640, vc, okv)):
            col = GREEN if ok else RED if ok is False else AMBER
            text(ctx, x, y + 55, s, 23, col, k, bold=True, align="c")

def sc_layers(ctx, t, c):
    cu = [x[0] for x in c]
    b = ap(t, cu[0] + .2)
    box(ctx, 80, 130, 1760, 600, PANEL, b, stroke=BLUE, lw=3)
    box(ctx, 80, 130, 1760, 80, BLUE, b, fa=.85, r=14)
    text(ctx, 115, 182, "Root · upstream Kubernetes · kubeadm v1.36", 32, (1, 1, 1), b, bold=True)
    for i, s in enumerate(["static-pod control plane", "etcd you snapshot and restore", "kubeadm upgrade · kubelet config", "matches CKA / CKS and NVIDIA's docs"]):
        k = ap(t, cu[0] + .8 + i * .6)
        check(ctx, 120, 262 + i * 62, GREEN, k); text(ctx, 165, 284 + i * 62, s, 26, TXT, k)
    # vCluster pods
    for j, (nm, ns_) in enumerate([("dev-lab-0", "vc-dev-lab"), ("dev-llms-0", "vc-dev-llms")]):
        k = ap(t, cu[1] + j * .6); x = 800 + j * 520
        group(ctx, x, 240, 490, 450, "pod " + nm + " · ns " + ns_, k, dash=[8, 5])
        node(ctx, x + 25, 290, 440, 80, GRAY, "API server", a=ap(t, cu[1] + .4 + j * .6))
        node(ctx, x + 25, 385, 440, 80, GRAY, "controller-manager + syncer", a=ap(t, cu[1] + .7 + j * .6))
        cyl(ctx, x + 25, 485, 440, 120, AMBER, "SQLite", "PVC data-" + nm + " · 5 Gi", a=ap(t, cu[1] + 1.0 + j * .6))
        text(ctx, x + 245, 660, "vCluster v0.37 · standard distro", 19, MUT, k, mono=True, align="c")
    k = ap(t, cu[2])
    box(ctx, 80, 760, 1760, 110, (0.25, 0.18, 0.0), k, stroke=AMBER)
    text(ctx, 120, 808, "K3s inside? removed in vCluster v0.33", 28, TXT, k, bold=True)
    text(ctx, 120, 848, "Kubernetes in Kubernetes: kubeadm outside, vCluster's Kubernetes inside, SQLite keeps it light", 23, MUT, k)

def sc_whole(ctx, t, c):
    cu = [x[0] for x in c]
    b = ap(t, cu[0] + .2)
    group(ctx, 360, 110, 1500, 810, "DGX Spark · DGX OS 7 · GB10 (15 time-slices) · ~121.7 GiB unified memory", b, col=TEAL, bottom=True)
    group(ctx, 385, 130, 1450, 640, "root cluster · kubeadm v1.36 · dgx-spark-1 = master + worker", b, col=BLUE, bottom=True)
    node(ctx, 385, 790, 1450, 70, GREEN, "CPU 20 cores · 128 GB LPDDR5x · GB10 · NVMe 4 TB · CX-7", a=b)
    # MacBook
    k = ap(t, cu[1])
    node(ctx, 30, 330, 300, 110, GRAY, "MacBook", "1 kubeconfig · 3 contexts", a=k)
    for i, (s, col) in enumerate([("spark-root → .100:6443", BLUE), ("dev-lab → .111", GRAY), ("dev-llms → .112", GRAY)]):
        chip(ctx, 40, 465 + i * 54, s, col if col != GRAY else LGRAY, ap(t, cu[1] + .5 + i * .5), 18, 40)
    arrow(ctx, [(330, 385), (397, 385), (397, 227), (410, 227)], BLUE, 1, t, cu[1] + .8, flow=False)
    # control plane + platform
    k = ap(t, cu[2])
    node(ctx, 410, 180, 330, 95, BLUE, "kube-apiserver", "RBAC · APF · audit", a=k)
    cyl(ctx, 770, 172, 220, 110, AMBER, "etcd", "snapshots / 6 h", a=ap(t, cu[2] + .3))
    node(ctx, 1020, 180, 330, 95, BLUE, "scheduler + controllers", a=ap(t, cu[2] + .5))
    group(ctx, 410, 300, 940, 175, "platform · 3 CPU · ~11.7 GiB · 2 slices", ap(t, cu[2] + .7), col=PURP)
    chips_wrap(ctx, 430, 345, 900, ["Cilium · kube-proxy", "MetalLB .110–.119", "GPU Operator · 15 slices", "Prometheus · Grafana",
                                     "Traefik .115 · Kueue · KEDA · KServe", "platform-tools"], PURP, t, cu[2] + .9)
    # LLM
    k = ap(t, cu[3])
    group(ctx, 410, 495, 940, 225, "LLM stack · root namespaces · shared pool ~90 GiB", k, col=GREEN)
    node(ctx, 435, 545, 430, 100, GREEN, "llm-serving", "8 CPU · ≤90 Gi · 6 slices", a=ap(t, cu[3] + .4))
    node(ctx, 895, 545, 430, 100, GREEN, "batch", "2 CPU · ≤12 Gi · 3 slices", a=ap(t, cu[3] + .7))
    text(ctx, 880, 690, "vLLM · SGLang · KServe · Kueue jobs — no renaming", 20, TXT, ap(t, cu[3] + 1), mono=True, align="c")
    # vClusters
    for j, (nm, ip, pods) in enumerate([("dev-lab", ".111", "alpha · beta · lab-tools"), ("dev-llms", ".112", "llm-sandbox · mock LLM")]):
        k = ap(t, cu[4] + j * .6); y = 180 + j * 290
        group(ctx, 1368, y, 457, 265, "vc-" + nm + " · 2 CPU · 4Gi · 2 slices", k, dash=[8, 5], bottom=True)
        node(ctx, 1390, y + 20, 412, 90, GRAY, "vCluster " + nm, "API + SQLite + syncer · " + ip, a=k)
        node(ctx, 1390, y + 125, 412, 80, (0.30, 0.33, 0.37), "tenant pods", pods, a=ap(t, cu[4] + .4 + j * .6))
    arrow(ctx, [(1390, 245), (1358, 245), (1358, 150), (575, 150), (575, 180)], LGRAY, 1, t, cu[4] + 1.3, "syncers create pods via the root API", (960, 150))

def sc_llmroot(ctx, t, c):
    cu = [x[0] for x in c]
    text(ctx, 100, 170, "Why the LLM stack runs on the root", 38, TXT, ap(t, cu[0] + .2), bold=True)
    cards = [("all the memory headroom", "one ~90 GiB pool, no vCluster control plane or second quota on top"),
             ("no syncer translation", "vllm-… in llm-serving: the same name in kubectl, Prometheus and Traefik"),
             ("no nested quota", "serving-budget, batch-budget and node allocatable are the only limits"),
             ("the Spark's main job", "the models get the cluster that owns the hardware")]
    for i, (h, d) in enumerate(cards):
        k = ap(t, cu[1] + i * 1.8); x = 90 + (i % 2) * 885; y = 210 + (i // 2) * 210
        box(ctx, x, y + (1 - k) * 14, 855, 185, PANEL, k, stroke=GREEN)
        text(ctx, x + 30, y + 58, h, 30, GREEN, k, bold=True)
        para(ctx, x + 30, y + 108, d, 790, 24, TXT, k)
    k = ap(t, cu[2])
    box(ctx, 90, 660, 1740, 190, (0.20, 0.07, 0.07), k, stroke=RED, lw=3)
    text(ctx, 130, 718, "The trade-off", 30, (1, .45, .42), k, bold=True)
    text(ctx, 130, 768, "isolated by namespaces: quotas, LimitRanges, NetworkPolicy, CEL, PSA, PriorityClasses", 25, TXT, k)
    text(ctx, 130, 812, "a mistake with cluster-wide rights on the root can reach the models; in a vCluster it couldn't", 25, AMBER, k)

BUD = [("CPU", 17, "17 allocatable", [(2, "2", 1), (2, "2", 1), (3, "3", 1)], [(8, "8", 2), (2, "2", 2)]),
       ("memory GiB", 109.7, "~109.7 GiB allocatable", [(4, "4", 1), (4, "4", 1), (11.7, "11.7", 1)], [(90, "~90 shared pool", 2)]),
       ("GPU slices", 15, "15 time-slices", [(2, "2", 1), (2, "2", 1), (2, "2", 1)], [(6, "6", 2), (3, "3", 2)])]
SEGC = [GRAY, (0.30, 0.33, 0.37), PURP, GREEN, TEAL]

def sc_budgets(ctx, t, c):
    cu = [x[0] for x in c]
    X, Wd = 360, 1460
    b = ap(t, cu[0] + .3)
    lg = [("vc-dev-lab", SEGC[0]), ("vc-dev-llms", SEGC[1]), ("platform", SEGC[2]), ("llm-serving", SEGC[3]), ("batch", SEGC[4])]
    lx = 360
    for i, (n, col) in enumerate(lg):
        k = ap(t, cu[1] if i < 3 else cu[2])
        square(ctx, lx, 140, col, 26, max(k, b * .3)); lx += 38
        lx += text(ctx, lx, 162, n, 24, TXT, max(k, b * .3), bold=True) + 40
    for r, (lab, tot, tl, first, llm) in enumerate(BUD):
        y = 230 + r * 175
        text(ctx, 110, y + 55, lab, 28, TXT, b, bold=True)
        box(ctx, X, y, Wd, 90, (0.03, 0.04, 0.055), b, stroke=LINE, r=8)
        text(ctx, X + Wd, y - 14, tl, 22, MUT, b, align="r")
        x = X; sc_ = Wd / tot
        segs = [(v, s, cue, SEGC[i]) for i, (v, s, cue) in enumerate(first)] + [(v, s, cue, SEGC[3 + i]) for i, (v, s, cue) in enumerate(llm)]
        for v, s, cue, col in segs:
            k = ap(t, cu[cue] + .3, .6); w = v * sc_
            if k > 0:
                box(ctx, x + 2, y + 4, w - 4, 82, col, k, r=6)
                fc = (0, 0, 0) if col == GREEN else (1, 1, 1)
                text(ctx, x + w / 2, y + 56, str(s), 26, fc, k, bold=True, align="c")
            x += w
        if r == 1:
            k = ap(t, cu[2] + 1.2)
            bx = X + 19.7 * sc_; bw = 12 * sc_
            box(ctx, bx + 6, y + 8, bw, 74, TEAL, k, fa=.85, stroke=(1, 1, 1), r=6, dash=[6, 4])
            text(ctx, bx + 6 + bw / 2, y + 56, "batch ≤12", 20, (1, 1, 1), k, bold=True, align="c")
    k = ap(t, cu[3])
    box(ctx, 110, 760, 1710, 100, (0.20, 0.07, 0.07), k, stroke=RED)
    text(ctx, 150, 806, "memory: request = limit, never overcommitted", 28, TXT, k, bold=True)
    text(ctx, 150, 842, "on unified memory a promise the box can't keep ends with the OOM killer", 22, AMBER, k)

def sc_sync(ctx, t, c):
    cu = [x[0] for x in c]
    cols = [("vCluster → root", ["Pods", "Services", "Endpoints", "PVCs", "ConfigMaps", "Secrets", "NetworkPolicies", "PriorityClasses", "PodDisruptionBudgets"], BLUE, 1),
            ("root → vCluster", ["Nodes (real, all)", "StorageClasses", "metrics-server proxy"], TEAL, 2),
            ("stays inside", ["Deployments", "Jobs", "CRDs", "Ingresses", "RBAC"], GRAY, 2)]
    for i, (h, items, col, cue) in enumerate(cols):
        t0 = cu[cue] + (1.5 if i == 2 else 0)
        k = ap(t, t0); x = 80 + i * 595
        box(ctx, x, 130, 570, 400, PANEL, k, stroke=col, lw=3)
        text(ctx, x + 30, 185, h, 30, TXT, k, bold=True)
        chips_wrap(ctx, x + 30, 220, 510, items, col if col != GRAY else LGRAY, t, t0 + .3, .2, 22, 44)
    k = ap(t, cu[3])
    box(ctx, 80, 565, 1760, 280, (0.03, 0.04, 0.055), k, stroke=LINE)
    rows = [("inside dev-lab:", "lab-tools  / echo-5d8f7c9b6-q4m2z", TXT),
            ("on the root:", "vc-dev-lab / echo-5d8f7c9b6-q4m2z-x-lab-tools-x-dev-lab", AMBER),
            ("annotations:", "vcluster.loft.sh/object-name=echo-5d8f7c9b6-q4m2z", MUT),
            ("", "vcluster.loft.sh/object-namespace=lab-tools", MUT)]
    for i, (a_, b_, col) in enumerate(rows):
        kk = ap(t, cu[3] + .3 + i * .6)
        text(ctx, 120, 625 + i * 58, a_, 24, MUT, kk, mono=True)
        text(ctx, 420, 625 + i * 58, b_, 24, col, kk, mono=True, bold=(i == 1))

FLANES = [("you\n(dev-llms)", (0.24, 0.26, 0.29)), ("dev-llms API\n(SQLite)", GRAY), ("dev-llms\ncontrollers", GRAY), ("dev-llms\nsyncer", GRAY),
          ("root API\n(etcd)", BLUE), ("root\nscheduler", BLUE), ("kubelet +\ncontainerd", TEAL)]
FMSGS = [(0, 0, 1, "create Deployment vllm"),
         (1, 1, 1, "admission: PSA baseline · CEL · sandbox-budget"), (1, 2, 1, "ReplicaSet → Pod (Pending)"),
         (2, 3, 1, "watch new Pod"), (2, 3, 4, "create vllm-…-x-llm-sandbox-x-dev-llms"), (2, 4, 4, "admission: vcluster-budget (2 CPU · 4 Gi · 2 slices)"),
         (3, 5, 4, "bind → dgx-spark-1"), (3, 6, 4, "start · 1 slice · Running"), (3, 3, 1, "copy status back")]

def sc_flow(ctx, t, c):
    lx = [160 + i * 262 for i in range(7)]
    seqdiag(ctx, t, c, FLANES, FMSGS, lx, top=110, bottom=740, y0=230, step=58, lane_w=220)
    k = ap(t, c[4][0])
    box(ctx, 80, 765, 1760, 105, (0.20, 0.07, 0.07), k, stroke=RED, lw=3)
    text(ctx, 120, 810, "budget spent → the root refuses at step 6", 28, TXT, k, bold=True)
    text(ctx, 120, 850, "Pending inside the vCluster · a sync error · NO scheduler events (break/fix 02)", 24, AMBER, k)

TASKS = [("1", "Build it", "mac"), ("2", "Look around", "mac"), ("3", "Follow one pod", "mac"), ("4", "Spend a budget", "mac"),
         ("5", "Resize", "mac"), ("6", "Third vCluster", "mac"), ("7", "Back up", "mac+spark")]
LAB_TITLE = "Lab · build the nested lab and poke it"
LAB_SUB = "low risk: a vCluster is deleted and recreated in a minute"

TERMS = {
 "t1": dict(title="Task 1 · Build it", where="mac", path="technical-depth (repo root)", items=[
   (0, "cmd", "cd \"01-Ansible/lab\""),
   (0, "cmd", "tools/fetch-kubeconfig.sh sema01"),
   (0, "out", ["# copies kubeconfig-spark-lab.yaml from sema01 to .cache/"]),
   (0, "cmd", "export KUBECONFIG=$PWD/.cache/kubeconfig-spark-lab.yaml"),
   (0, "cmd", "cd \"../../02-Kubernetes/lab\""),
   (0, "where", ("mac", "02-Kubernetes/lab")),
   (1, "cmd", "scripts/install-addons.sh storage"),
   (1, "cmd", "scripts/install-addons.sh metrics-server"),
   (1, "cmd", "scripts/install-addons.sh kps"),
   (1, "cmd", "scripts/install-addons.sh vclusters"),
   (1, "out", ["# loft/vcluster 0.37.1 × 2 · dev-lab 192.168.0.111 · dev-llms 192.168.0.112"]),
   (2, "cmd", "kubectl config get-contexts -o name"),
   (2, "out", ["dev-lab", "dev-llms", "spark-root"]),
   (2, "cmd", "kubectl --context spark-root -n vc-dev-lab get pods,pvc,svc"),
   (2, "out", ["pod/dev-lab-0                            1/1   Running   …", "persistentvolumeclaim/data-dev-lab-0   Bound   …   5Gi   …   local-nvme",
               "service/dev-lab   LoadBalancer   …   192.168.0.111   443:…/TCP"]),
   (2, "cmd", "scripts/verify.sh vclusters"),
   (2, "out", ["[PASS] dev-lab control plane Running in vc-dev-lab", "[FAIL] dev-lab RuntimeClass nvidia missing", "…",
               "9 passed, 0 warnings, 2 failed      # expected until apply-lab.sh (Chapter 05)"])],
   side=[("fetch-kubeconfig.sh sema01", "one file with all three contexts", 1), ("install-addons.sh storage", "local-path on /data/k8s + local-nvme, first", 4),
         ("install-addons.sh vclusters", "two Helm releases, MetalLB IPs .111 / .112", 7), ("get pods,pvc,svc", "dev-lab-0 Running · 5Gi PVC · LB .111", 9),
         ("verify.sh vclusters", "only the 2 RuntimeClass lines fail for now", 10)]),
 "t2": dict(title="Task 2 · Look around", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context spark-root get nodes"),
   (0, "out", ["NAME          STATUS   ROLES           AGE   VERSION", "dgx-spark-1   Ready    control-plane   …     …"]),
   (0, "cmd", "kubectl --context dev-lab get nodes -L spark.lab/gpu,nvidia.com/gpu.product"),
   (0, "out", ["NAME          STATUS   …   GPU    GPU.PRODUCT", "dgx-spark-1   Ready    …   gb10   …"]),
   (1, "cmd", "kubectl --context dev-lab get node dgx-spark-1 -o jsonpath='{.status.allocatable.nvidia\\.com/gpu}{\"\\n\"}'"),
   (1, "out", ["15      # although dev-lab's budget is 2"]),
   (2, "cmd", "kubectl --context spark-root -n vc-dev-lab get pods"),
   (2, "out", ["NAME        READY   STATUS    RESTARTS   AGE", "dev-lab-0   1/1     Running   0          …", "…-x-lab-tools-x-dev-lab   …"]),
   (2, "cmd", "kubectl --context dev-lab get ns"),
   (2, "out", ["NAME           STATUS   AGE", "default        Active   …", "lab-tools      Active   …", "tenant-alpha   Active   …", "tenant-beta    Active   …", "…"]),
   (2, "cmd", "kubectl --context spark-root get ns | grep -c tenant"),
   (2, "out", ["0"])],
   side=[("get nodes (root)", "1 node: control plane + worker", 0), ("get nodes -L … (dev-lab)", "the same node, synced as it is", 1),
         ("allocatable nvidia.com/gpu", "15: budgets are enforced by quota", 2), ("-n vc-dev-lab get pods", "dev-lab-0 = the whole control plane", 3),
         ("grep -c tenant", "0: tenants don't exist at the root", 5)]),
 "t3": dict(title="Task 3 · Follow one pod through both clusters", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context dev-lab apply -k manifests/dev-lab/00-platform"),
   (0, "out", ["namespace/lab-tools created", "…", "runtimeclass.node.k8s.io/nvidia created"]),
   (0, "cmd", "kubectl --context dev-lab apply -k manifests/dev-lab/30-networking"),
   (0, "out", ["service/echo created", "service/echo-headless created", "deployment.apps/echo created", "…"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools get pods -o wide"),
   (1, "out", ["NAME                   READY   STATUS    …   IP         NODE", "echo-5d8f7c9b6-q4m2z   1/1     Running   …   10.42.…    dgx-spark-1", "…"]),
   (1, "cmd", "kubectl --context spark-root -n vc-dev-lab get pods -o custom-columns=ROOT-NAME:.metadata.name,VIRTUAL:.metadata.annotations.vcluster\\\\.loft\\\\.sh/object-name,IP:.status.podIP"),
   (1, "out", ["ROOT-NAME                                    VIRTUAL                IP", "echo-5d8f7c9b6-q4m2z-x-lab-tools-x-dev-lab   echo-5d8f7c9b6-q4m2z   10.42.…   # same IP", "…"]),
   (2, "cmd", "kubectl --context dev-lab -n lab-tools get svc echo -o jsonpath='{.spec.clusterIP}{\"\\n\"}'"),
   (2, "out", ["10.43.…"]),
   (2, "cmd", "kubectl --context spark-root -n vc-dev-lab get svc -o wide | grep echo"),
   (2, "out", ["echo-x-lab-tools-x-dev-lab   ClusterIP   10.43.…   …     # same ClusterIP"])],
   side=[("apply -k 00-platform", "lab-tools, tenants, PriorityClasses, RuntimeClass nvidia", 0), ("apply -k 30-networking", "netshoot, echo ×3, Services, dns-lab pods", 1),
         ("custom-columns … object-name", "root name ↔ dev-lab name, same pod IP", 3), ("get svc echo (both sides)", "one ClusterIP: the network is the root's", 4)]),
 "t4": dict(title="Task 4 · Spend a budget", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "scripts/breakfix.sh inject 02              # 6 pods × 1 slice in dev-lab (budget: 2)"),
   (0, "out", ["# Deployment bf02-gpu in lab-tools: 6 replicas, 1 GPU slice · 10m CPU · 64Mi each"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools get pods -l app=bf02"),
   (1, "out", ["NAME           READY   STATUS    …", "bf02-gpu-…     1/1     Running   …", "bf02-gpu-…     1/1     Running   …",
               "bf02-gpu-…     0/1     Pending   …", "bf02-gpu-…     0/1     Pending   …", "bf02-gpu-…     0/1     Pending   …", "bf02-gpu-…     0/1     Pending   …"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools describe pod <a-pending-one> | tail -5"),
   (1, "out", ["  Warning  … exceeded quota: vcluster-budget, requested: requests.nvidia.com/gpu=1,",
               "           used: requests.nvidia.com/gpu=2, limited: requests.nvidia.com/gpu=2", "# no FailedScheduling: the root scheduler never saw it"]),
   (2, "cmd", "kubectl --context spark-root -n vc-dev-lab describe resourcequota vcluster-budget"),
   (2, "out", ["Resource                  Used   Hard", "requests.nvidia.com/gpu   2      2", "…"]),
   (2, "cmd", "scripts/breakfix.sh reset 02")],
   side=[("breakfix.sh inject 02", "6 GPU pods; dev-lab itself accepts all 6", 0), ("get pods -l app=bf02", "2 Running, 4 Pending", 1),
         ("describe pod … | tail", "exceeded quota at the root, no scheduler events", 2), ("describe resourcequota", "requests.nvidia.com/gpu 2 of 2", 3),
         ("breakfix.sh reset 02", "deletes the Deployment", 4)]),
 "t5": dict(title="Task 5 · Resize a vCluster", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context spark-root -n llm-serving patch resourcequota serving-budget --type merge -p '{\"spec\":{\"hard\":{\"requests.nvidia.com/gpu\":\"5\"}}}'"),
   (0, "out", ["resourcequota/serving-budget patched"]),
   (0, "cmd", "kubectl --context spark-root -n vc-dev-llms patch resourcequota vcluster-budget --type merge -p '{\"spec\":{\"hard\":{\"requests.nvidia.com/gpu\":\"3\"}}}'"),
   (0, "out", ["resourcequota/vcluster-budget patched"]),
   (0, "cmd", "kubectl --context spark-root -n vc-dev-llms describe resourcequota vcluster-budget"),
   (0, "out", ["Resource                  Used   Hard", "requests.nvidia.com/gpu   …      3"]),
   (1, "where", ("mac", "02-Kubernetes/lab")),
   (1, "cmd", "python3 tests/budget_check.py            # on the unchanged files"),
   (1, "out", ["                  CPU  mem GiB  slices", "vc-dev-lab        2.0      4.0       2", "vc-dev-llms       2.0      4.0       2",
               "root keeps       13.0    101.7      11", "budget check OK"]),
   (1, "cmd", "kubectl --context spark-root apply -k manifests/root/05-vclusters"),
   (1, "cmd", "kubectl --context spark-root apply -k manifests/root-llms/10-tenancy"),
   (1, "out", ["# undo: the file values are back (serving 6, dev-llms 2)"])],
   side=[("patch serving-budget", "llm-serving: 6 → 5 slices", 0), ("patch vcluster-budget", "dev-llms: 2 → 3 slices, nothing restarts", 1),
         ("tests/budget_check.py", "permanent changes must pass it (no cluster needed)", 3), ("apply -k … (both)", "undo: back to the file values", 4)]),
 "t6": dict(title="Task 6 · Add a third vCluster (exercise)", where="mac", path="02-Kubernetes/lab", items=[
   (0, "out", ["# 1. cp vclusters/dev-lab.yaml vclusters/train.yaml → IP 192.168.0.113, context train",
               "# 2. vc-train + vcluster-budget + vcluster-defaults in manifests/root/05-vclusters",
               "#    (lower serving-budget in manifests/root-llms/10-tenancy/quotas.yaml first)"]),
   (0, "cmd", "kubectl --context spark-root apply -k manifests/root/05-vclusters"),
   (0, "out", ["namespace/vc-train created", "…"]),
   (1, "cmd", "source versions.env && helm --kube-context spark-root upgrade --install train loft/vcluster --version $VCLUSTER_VERSION -n vc-train -f vclusters/train.yaml --wait"),
   (1, "out", ["…", "STATUS: deployed"]),
   (1, "cmd", "scripts/merge-vcluster-kubeconfig.sh train vc-train"),
   (1, "out", ["[PASS] context train → https://192.168.0.113:443"]),
   (1, "cmd", "python3 tests/budget_check.py            # with train in VCLUSTERS"),
   (1, "out", ["…", "vc-train          …", "budget check OK"])],
   side=[("apply -k root/05-vclusters", "namespace vc-train with its budget", 0), ("helm upgrade --install train", "pod train-0, a 5 Gi PVC, a LoadBalancer", 1),
         ("merge-vcluster-kubeconfig.sh", "adds context train, waits for /readyz", 2), ("budget_check.py", "fails until the budgets add up again", 3)]),
 "t7": dict(title="Task 7 · Back up and restore a vCluster", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context spark-root -n vc-dev-lab get pvc"),
   (0, "out", ["NAME             STATUS   …   CAPACITY   …   STORAGECLASS", "data-dev-lab-0   Bound    …   5Gi        …   local-nvme"]),
   (0, "cmd", "kubectl --context spark-root -n vc-dev-lab scale statefulset dev-lab --replicas=0"),
   (0, "out", ["statefulset.apps/dev-lab scaled      # wait until dev-lab-0 is gone"]),
   (0, "where", ("spark", "~")),
   (0, "cmd", "sudo tar czf ~/dev-lab-$(date +%F).tgz -C /data/k8s/vc-dev-lab data-dev-lab-0"),
   (0, "where", ("mac", "any folder")),
   (0, "cmd", "kubectl --context spark-root -n vc-dev-lab scale statefulset dev-lab --replicas=1"),
   (0, "out", ["statefulset.apps/dev-lab scaled"]),
   (1, "out", ["# restore = scale to 0, replace the directory, scale to 1", "# an etcd snapshot does NOT contain dev-lab's objects"])],
   side=[("get pvc", "data-dev-lab-0 · 5Gi · local-nvme", 0), ("scale … --replicas=0", "stop the writer; tenant pods keep running", 1),
         ("sudo tar czf … (Spark)", "copy /data/k8s/vc-dev-lab/data-dev-lab-0", 2), ("scale … --replicas=1", "the dev-lab API is back within a minute", 3)]),
}

def sc_end(ctx, t, c):
    t0, t1 = c[0][0], c[1][0]
    text(ctx, 120, 180, "If something's off", 36, AMBER, ap(t, t0), bold=True)
    items = [("Pending, no scheduler events", "vcluster-budget spent → describe resourcequota, resize"),
             ("context dev-lab times out", "dev-lab-0 not Running, or MetalLB didn't give .111"),
             ("x509 error on 192.168.0.11x", "IP missing from proxy.extraSANs → helm upgrade")]
    for i, (h, d) in enumerate(items):
        b = ap(t, t0 + .4 + i * 3.3)
        box(ctx, 120, 205 + i * 128, 900, 112, PANEL, b, stroke=AMBER)
        text(ctx, 150, 250 + i * 128, h, 27, TXT, b, bold=True)
        text(ctx, 150, 290 + i * 128, d, 22, MUT, b)
    text(ctx, 1090, 180, "You can now…", 36, GREEN, ap(t, t0 + .2), bold=True)
    checks = ["draw the three API servers", "say why the models run on the root", "find the root quota behind a Pending pod",
              "resize a vCluster with one patch", "back up a vCluster's PVC"]
    for i, s in enumerate(checks):
        b = ap(t, t0 + .4 + i * .3)
        check(ctx, 1095, 210 + i * 62, GREEN, b); text(ctx, 1140, 232 + i * 62, s, 25, TXT, b)
    b = ap(t, t1)
    box(ctx, 120, 610, 1680, 220, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 170, 690, "NEXT", 26, MACC, b, bold=True)
    text(ctx, 170, 755, "Chapter 05 · DGX Spark datacenter simulation lab", 52, TXT, b, bold=True)
    text(ctx, 170, 805, "the whole build, layer by layer, with a gate after each one", 26, MUT, b)

DRAW = dict(title=sc_title, idea=sc_idea, layers=sc_layers, whole=sc_whole, llmroot=sc_llmroot, budgets=sc_budgets, sync=sc_sync, flow=sc_flow,
            labintro=sc_labintro, end=sc_end)
SECTION = dict(title="Intro", idea="The big idea", layers="Root & inner", whole="The whole picture", llmroot="LLMs on the root", budgets="Budgets",
               sync="What syncs", flow="One pod, 3 API servers", labintro="Lab", t1="Lab · Task 1", t2="Lab · Task 2", t3="Lab · Task 3",
               t4="Lab · Task 4", t5="Lab · Task 5", t6="Lab · Task 6", t7="Lab · Task 7", end="Wrap-up")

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
