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


# ---------- scene drawings · Chapter 09 ----------
HEADER = "02-Kubernetes · Chapter 09 · kube-proxy & ClusterIP Mechanics"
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
    text(ctx, 140, 400, "Chapter 09", 92, TXT, a, bold=True)
    text(ctx, 140, 480, "kube-proxy & ClusterIP Mechanics", 52, TXT, ap(t, .5, .8))
    text(ctx, 140, 545, "iptables, EndpointSlices, conntrack, headless Services", 52, MUT, ap(t, .7, .8))
    chips = [("75 min", BLUE), ("Risk: none", TEAL), ("Clusters: spark-root · dev-lab", PURP), ("dgx-spark-1 · GB10", GREEN)]
    x = 140
    for i, (s, col) in enumerate(chips):
        b = ap(t, 1.0 + i * .2)
        font(ctx, 24, bold=True); w = tw(ctx, s) + 40
        box(ctx, x, 610, w, 52, col, b, fa=.22, stroke=col, r=26)
        text(ctx, x + 20, 645, s, 24, TXT, b, bold=True); x += w + 18
    t1 = c[1][0]
    hops = [("netshoot", "curl echo:80", GRAY), ("KUBE-SERVICES", "10.43.87.12:80", PURP), ("KUBE-SVC-…", "1/3 · 1/2 · rest", PURP),
            ("KUBE-SEP-…", "DNAT", PURP), ("echo pod", "10.42.0.22:8080", GREEN)]
    for i, (n, s, col) in enumerate(hops):
        b = ap(t, t1 + .3 + i * .5); x = 140 + i * 340
        node(ctx, x, 750, 290, 90, col, n, s, a=b)
        if i: arrow(ctx, [(x - 46, 795), (x - 4, 795)], MUT, b, t, t1 + .3 + i * .5, flow=False)

CONS = [("keep-alive sticks to one pod", "8 keep-alive connections to 2 vLLM replicas may all hit one", BLUE),
        ("readiness decides membership", "a model that reports ready too early returns 503s", AMBER),
        ("terminating pods keep their entries", "without a preStop delay, in-flight streams are cut", RED)]

def sc_idea(ctx, t, c):
    cu = [x[0] for x in c]
    k = ap(t, cu[0] + .2)
    box(ctx, 100, 140, 900, 160, PANEL, k, stroke=PURP, lw=3)
    text(ctx, 130, 205, "ClusterIP 10.43.87.12", 40, TXT, k, bold=True, mono=True)
    text(ctx, 130, 260, "bound to no interface · only NAT rules in the kernel", 24, MUT, ap(t, cu[0] + 2))
    for i, (h, d, col) in enumerate(CONS):
        kk = ap(t, cu[1] + 1.2 + i * 1.8); y = 325 + i * 118
        box(ctx, 100, y + (1 - kk) * 12, 900, 102, PANEL, kk, stroke=col)
        text(ctx, 130, y + 42, h, 27, TXT, kk, bold=True)
        text(ctx, 130, y + 80, d, 21, MUT, kk)
    k = ap(t, cu[2])
    box(ctx, 1050, 140, 770, 520, (0.10, 0.09, 0.06), k, stroke=AMBER)
    text(ctx, 1085, 192, "Analogy · a company phone number", 28, TXT, k, bold=True)
    node(ctx, 1085, 330, 170, 80, GRAY, "caller", a=ap(t, cu[2] + .4))
    node(ctx, 1330, 330, 200, 80, PURP, "reception", "ClusterIP", a=ap(t, cu[2] + .8))
    arrow(ctx, [(1259, 370), (1326, 370)], LGRAY, 1, t, cu[2] + .6, flow=False)
    for j in range(3):
        kk = ap(t, cu[2] + 1.2 + j * .2); ay = 255 + j * 115
        col = GREEN if j == 1 else DARK
        ctx.new_path(); ctx.arc(1700, ay + 30, 34, 0, 2 * math.pi); ctx.set_source_rgba(*col, kk); ctx.fill()
        text(ctx, 1700, ay + 38, "agent", 17, (0, 0, 0) if j == 1 else TXT, kk, bold=True, align="c")
    arrow(ctx, [(1534, 370), (1610, 370), (1610, 400), (1662, 400)], GREEN, 1, t, cu[2] + 2.2, lw=5)
    text(ctx, 1380, 520, "connected once, at the start", 24, TXT, ap(t, cu[2] + 2.6), bold=True, align="c")
    text(ctx, 1380, 560, "the whole call stays with that agent", 22, MUT, ap(t, cu[2] + 3.2), align="c")
    text(ctx, 1380, 610, "= one DNAT per connection", 22, GREEN, ap(t, cu[2] + 3.8), bold=True, align="c")
    k = ap(t, cu[3])
    box(ctx, 100, 690, 1720, 190, (0.06, 0.12, 0.2), k, stroke=BLUE, lw=3)
    text(ctx, 130, 732, "exactly one kube-proxy: the root's", 28, TXT, k, bold=True)
    node(ctx, 130, 760, 520, 95, GRAY, "vCluster dev-lab", "API · controllers · DNS · NO kube-proxy", a=ap(t, cu[3] + .6))
    arrow(ctx, [(654, 807), (716, 807)], LGRAY, 1, t, cu[3] + 1.0, flow=False)
    text(ctx, 685, 870, "syncer", 17, LGRAY, ap(t, cu[3] + 1.0), mono=True, align="c")
    node(ctx, 720, 760, 520, 95, BLUE, "root kube-proxy", "DaemonSet in kube-system", a=ap(t, cu[3] + 1.4))
    arrow(ctx, [(1244, 807), (1306, 807)], LGRAY, 1, t, cu[3] + 1.8, flow=False)
    node(ctx, 1310, 760, 480, 95, PURP, "root kernel", "iptables nat rules", a=ap(t, cu[3] + 2.0))

def sc_hld(ctx, t, c):
    cu = [x[0] for x in c]
    b0 = ap(t, cu[0] + .2)
    group(ctx, 60, 110, 520, 300, "vCluster dev-lab (its own API server)", b0, dash=[8, 5])
    group(ctx, 920, 110, 940, 300, "root cluster spark-root", b0, col=BLUE)
    k = ap(t, cu[1])
    node(ctx, 80, 155, 480, 95, GRAY, "Service lab-tools/echo", "ClusterIP 10.43.87.12", a=k)
    cyl(ctx, 80, 275, 480, 110, AMBER, "EndpointSlice echo-…", "dev-lab's controller", a=ap(t, cu[1] + .3))
    node(ctx, 650, 155, 210, 95, BLUE, "syncer", "dev-lab", a=ap(t, cu[1] + .8))
    arrow(ctx, [(564, 202), (646, 202)], LGRAY, 1, t, cu[1] + .7)
    node(ctx, 940, 155, 520, 95, PURP, "root Service", "echo-x-lab-tools-x-dev-lab · 10.43.87.12", a=ap(t, cu[1] + 1.4))
    arrow(ctx, [(864, 202), (936, 202)], LGRAY, 1, t, cu[1] + 1.2, flow=False)
    if t > cu[1] + 2.5:
        kk = ap(t, cu[1] + 2.5)
        text(ctx, 600, 290, "same IP", 20, GREEN, kk, bold=True, mono=True)
        text(ctx, 600, 316, "both sides", 20, GREEN, kk, bold=True, mono=True)
    k = ap(t, cu[2])
    cyl(ctx, 940, 275, 520, 110, AMBER, "EndpointSlice (root)", "ready · serving · terminating", a=k)
    arrow(ctx, [(1200, 250), (1200, 271)], PURP, 1, t, cu[2] + .2, flow=False)
    node(ctx, 1530, 155, 310, 95, BLUE, "kube-proxy", "mode: iptables", a=ap(t, cu[2] + .6))
    arrow(ctx, [(1464, 330), (1685, 330), (1685, 254)], AMBER, 1, t, cu[2] + .9, "watch", (1590, 330), dash=[8, 6])
    # datapath
    k = ap(t, cu[3])
    node(ctx, 60, 500, 260, 95, GRAY, "netshoot", "curl echo:80", a=k)
    node(ctx, 380, 500, 260, 95, PURP, "PREROUTING", "OUTPUT · nat", a=ap(t, cu[3] + .3))
    node(ctx, 700, 500, 280, 95, PURP, "KUBE-SERVICES", "10.43.87.12:80", a=ap(t, cu[3] + .6))
    node(ctx, 1040, 500, 280, 95, PURP, "KUBE-SVC-XXXX", "1 per Service port", a=ap(t, cu[3] + 1.2))
    arrow(ctx, [(324, 547), (376, 547)], LGRAY, 1, t, cu[3] + .2, flow=False)
    arrow(ctx, [(644, 547), (696, 547)], LGRAY, 1, t, cu[3] + .5, flow=False)
    arrow(ctx, [(984, 547), (1036, 547)], LGRAY, 1, t, cu[3] + 1.0, flow=False)
    arrow(ctx, [(1840, 202), (1850, 202), (1850, 440), (1180, 440), (1180, 496)], BLUE, 1, t, cu[3] + .8, "rewrites chains", (1500, 440), dash=[8, 6])
    seps = [("KUBE-SEP-A", "DNAT → 10.42.0.21:8080", "1/3"), ("KUBE-SEP-B", "DNAT → 10.42.0.22:8080", "1/2"), ("KUBE-SEP-C", "DNAT → 10.42.0.23:8080", "rest")]
    for i, (n, s, p) in enumerate(seps):
        ts = cu[3] + 2.5 + i * 1.6; y = 470 + i * 120
        node(ctx, 1500, y, 360, 95, PURP, n, s, a=ap(t, ts))
        arrow(ctx, [(1324, 547), (1410, 547), (1410, y + 47), (1496, y + 47)], GREEN, 1, t, ts - .2, p, (1453, y + 47), flow=False)
    kk = ap(t, cu[3] + 7.5)
    text(ctx, 60, 660, "N endpoints: rule i matches with p = 1/(N−i+1)", 23, TXT, kk, bold=True)
    text(ctx, 60, 698, "→ each pod gets exactly 1/N of NEW connections", 23, GREEN, kk, bold=True)
    k = ap(t, cu[4])
    cyl(ctx, 1040, 700, 280, 120, AMBER, "conntrack", "remembers the choice", a=k)
    arrow(ctx, [(1680, 805), (1680, 860), (1400, 860), (1400, 760), (1324, 760)], AMBER, 1, t, cu[4] + .2, flow=False)
    node(ctx, 700, 715, 280, 95, TEAL, "Cilium eBPF", "→ the pod's lxc", a=ap(t, cu[4] + .8))
    arrow(ctx, [(1036, 762), (984, 762)], TEAL, 1, t, cu[4] + 1.0)

KLANES = [("root kube-proxy\nmode iptables", BLUE), ("netshoot pod\ndev-lab", GRAY), ("dev-lab CoreDNS", PURP),
          ("root netfilter nat\nKUBE-*", PURP), ("conntrack\n1 per kernel", AMBER), ("echo pod\n10.42.0.22:8080", GREEN)]
KMSGS = [(1, 0, 3, "one KUBE-SEP per ready pod (root's slice)"), (1, 1, 2, "A? echo.lab-tools.svc.cluster.local"), (1, 2, 1, "10.43.87.12"),
         (2, 1, 3, "SYN → 10.43.87.12:80"), (2, 3, 3, "KUBE-SERVICES → KUBE-SVC picks a SEP"), (2, 3, 4, "new entry · orig dst 10.43.87.12:80"),
         (3, 3, 5, "DNAT → 10.42.0.22:8080 · Cilium delivers"), (3, 5, 1, "SYN-ACK · src back to 10.43.87.12:80"), (3, 1, 5, "later packets: conntrack, no rule walk")]

def sc_conn(ctx, t, c):
    lx = [210 + i * 300 for i in range(6)]
    seqdiag(ctx, t, c, KLANES, KMSGS, lx, top=110, bottom=880, y0=225, step=56, lane_w=250)
    k = ap(t, c[3][0] + 3)
    box(ctx, 360, 760, 1200, 90, PANEL, k, stroke=AMBER, fa=.97)
    text(ctx, 960, 815, "30 requests on one keep-alive connection = 30 × the same pod", 25, TXT, k, bold=True, align="c")

TYPES = [("ClusterIP", "lab-tools/echo", "KUBE-SVC DNAT chain · the same IP on both sides", PURP),
         ("Headless · None", "lab-tools/echo-headless", "no rules at all · dev-lab's DNS returns pod IPs", DARK),
         ("LoadBalancer", "ingress/traefik-lab", "MetalLB 192.168.0.115 · KUBE-EXT → KUBE-SVC", TEAL)]
MODES = [("iptables", "O(n) rule walk per new connection", "← this lab", PURP),
         ("IPVS", "O(1) hash · rr, lc, sh", "deprecated upstream", DARK),
         ("nftables", "O(1) verdict maps", "GA in Kubernetes 1.33", DARK),
         ("Cilium kube-proxy replacement", "O(1) eBPF lookup, at the socket", "usual production choice", DARK)]

def sc_types(ctx, t, c):
    cu = [x[0] for x in c]
    text(ctx, 100, 150, "Service types in the lab", 34, TXT, ap(t, cu[0] + .2), bold=True)
    for i, (n, svc, d, col) in enumerate(TYPES):
        k = ap(t, cu[1] + i * 2.2) if i else ap(t, cu[0] + .8)
        x = 100 + i * 580
        box(ctx, x, 175 + (1 - k) * 12, 560, 200, PANEL, k, stroke=col, lw=3)
        box(ctx, x, 175 + (1 - k) * 12, 560, 60, col, k, fa=.85, r=14)
        text(ctx, x + 24, 215, n, 28, (1, 1, 1), k, bold=True)
        text(ctx, x + 24, 275, svc, 21, LGRAY, k, mono=True)
        para(ctx, x + 24, 315, d, 510, 22, TXT, k)
    k = ap(t, cu[2])
    text(ctx, 100, 425, "kube-proxy modes", 30, TXT, k, bold=True)
    for i, (m, cost, note, col) in enumerate(MODES):
        kk = ap(t, cu[2] + .4 + i * .9); y = 445 + i * 56
        box(ctx, 100, y, 1720, 48, PANEL, kk, stroke=col if i == 0 else LINE, lw=3 if i == 0 else 2, r=10)
        text(ctx, 125, y + 33, m, 23, TXT, kk, bold=True, mono=True)
        text(ctx, 700, y + 33, cost, 23, TXT if i == 0 else MUT, kk)
        text(ctx, 1795, y + 33, note, 22, GREEN if i == 0 else MUT, kk, bold=i == 0, align="r")
    k = ap(t, cu[3])
    box(ctx, 100, 690, 1720, 190, (0.10, 0.09, 0.06), k, stroke=AMBER)
    text(ctx, 130, 740, "one conntrack table per kernel", 28, TXT, k, bold=True)
    text(ctx, 130, 800, "65536 × 20 cores = 1,310,720", 38, AMBER, ap(t, cu[3] + 1.5), bold=True, mono=True)
    text(ctx, 130, 850, "conntrack.maxPerCore in the kubeadm KubeProxyConfiguration", 21, MUT, ap(t, cu[3] + 1.5), mono=True)
    text(ctx, 1790, 740, "shared by the root, every vCluster, Docker", 23, TXT, ap(t, cu[3] + .8), align="r")
    text(ctx, 1790, 800, "alert: ConntrackTableFilling > 75 %", 23, MUT, ap(t, cu[3] + 2.5), align="r")

TASKS = [("1", "iptables trace", "mac+spark"), ("2", "Distribution", "mac"), ("3", "Quarantine", "mac+spark"), ("4", "Headless", "mac+spark"),
         ("5", "Conntrack", "spark+mac"), ("6", "Graceful stop", "mac"), ("7", "Front door", "mac+spark")]
LAB_TITLE = "Lab · read a Service out of the kernel"
LAB_SUB = "read-only apart from one quarantined pod and one cut stream"

TERMS = {
 "t1": dict(title="Task 1 · Read a Service out of iptables", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context dev-lab apply -k manifests/dev-lab/30-networking"),
   (0, "out", ["service/echo unchanged", "deployment.apps/echo unchanged", "…"]),
   (0, "where", ("spark", "~/technical-depth/02-Kubernetes/lab")),
   (0, "cmd", "cd ~/technical-depth/02-Kubernetes/lab"),
   (0, "cmd", "scripts/svc-trace.sh lab-tools echo dev-lab"),
   (0, "out", ["Service dev-lab lab-tools/echo ClusterIP=10.43.87.12", "NAME         ADDRESSTYPE   PORTS   ENDPOINTS                          AGE",
               "echo-7xk2p   IPv4          8080    10.42.0.21,10.42.0.22,10.42.0.23   5m"]),
   (1, "out", ["── root sees it as: vc-dev-lab/echo-x-lab-tools-x-dev-lab:http cluster IP",
               "── KUBE-SVC-QX4… (random-probability load balancing, top to bottom)",
               "  -A KUBE-SVC-QX4… … ! -s 10.42.0.0/16 -d 10.43.87.12/32 -p tcp --dport 80 -j KUBE-MARK-MASQ",
               "  -A KUBE-SVC-QX4… … -> 10.42.0.21:8080\" -m statistic --mode random --probability 0.33333333349 -j KUBE-SEP-AAA…",
               "  -A KUBE-SVC-QX4… … -> 10.42.0.22:8080\" -m statistic --mode random --probability 0.50000000000 -j KUBE-SEP-BBB…",
               "  -A KUBE-SVC-QX4… … -> 10.42.0.23:8080\" -j KUBE-SEP-CCC…",
               "── KUBE-SEP-AAA…", "  -A KUBE-SEP-AAA… -s 10.42.0.21/32 -j KUBE-MARK-MASQ", "  -A KUBE-SEP-AAA… -p tcp -j DNAT --to-destination 10.42.0.21:8080",
               "── conntrack entries to 10.43.87.12"]),
   (1, "where", ("mac", "any folder")),
   (1, "cmd", "kubectl --context spark-root -n vc-dev-lab get svc echo-x-lab-tools-x-dev-lab -o jsonpath='{.spec.clusterIP} {.spec.selector}{\"\\n\"}'"),
   (1, "out", ["10.43.87.12 {…rewritten by the syncer…}      # same IP · not plain app: echo"])],
   side=[("apply -k dev-lab/30-networking", "netshoot, echo ×3, Service echo 80 → 8080", 0), ("svc-trace.sh lab-tools echo dev-lab", "dev-lab's view, then the root's chain by ClusterIP", 2),
         ("--probability 0.333 · 0.5 · none", "the cascade: each pod gets 1/3 of new connections", 2), ("KUBE-SEP … DNAT", "rewrite to one pod on 8080", 2),
         ("root: get svc … selector", "same ClusterIP; selector rewritten by the syncer", 3)]),
 "t2": dict(title="Task 2 · Measure the distribution", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- sh -c 'for i in $(seq 300); do curl -s echo; echo; done' | sort | uniq -c"),
   (0, "out", ["    103 echo-5d8f7c9b4-…", "     96 echo-5d8f7c9b4-…", "    101 echo-5d8f7c9b4-…"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- sh -c 'curl -s -w \"\\n\" $(for i in $(seq 30); do printf \"http://echo/ \"; done)' | sort | uniq -c"),
   (1, "out", ["     30 echo-5d8f7c9b4-…        # ONE pod"])],
   side=[("for … seq 300 … curl -s echo", "a new connection per request → ≈ 100 / 100 / 100", 0), ("one curl, 30 URLs", "one keep-alive connection → all on one pod", 1),
         ("→ in front of vLLM", "an L7 balancer: Traefik or the gateway (Ch 20)", 1)]),
 "t3": dict(title="Task 3 · Readiness controls membership", where="mac", path="any folder", items=[
   (0, "cmd", "POD=$(kubectl --context dev-lab -n lab-tools get pod -l app=echo -o jsonpath='{.items[0].metadata.name}')"),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools get endpointslices -l kubernetes.io/service-name=echo -o jsonpath='{range .items[0].endpoints[*]}{.targetRef.name}{\" ready=\"}{.conditions.ready}{\"\\n\"}{end}'"),
   (0, "out", ["echo-5d8f7c9b4-… ready=true", "echo-5d8f7c9b4-… ready=true", "echo-5d8f7c9b4-… ready=true"]),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools label pod \"$POD\" app=echo-quarantine --overwrite; sleep 5"),
   (0, "out", ["pod/echo-5d8f7c9b4-… labeled"]),
   (1, "where", ("spark", "~/technical-depth/02-Kubernetes/lab")),
   (1, "cmd", "scripts/svc-trace.sh lab-tools echo dev-lab | grep -c 'DNAT'"),
   (1, "out", ["3        # a NEW pod replaced it (RS wants 3)"]),
   (1, "where", ("mac", "any folder")),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools get pod \"$POD\" -o wide"),
   (1, "out", ["NAME               READY   STATUS    …   IP", "echo-5d8f7c9b4-…   1/1     Running   …   10.42.0.21     # out of rotation"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools delete pod \"$POD\""),
   (1, "out", ["pod \"echo-5d8f7c9b4-…\" deleted"])],
   side=[("get endpointslices … ready=", "3 endpoints, each ready=true", 1), ("label pod … app=echo-quarantine", "leaves the Service; the RS starts a replacement", 2),
         ("svc-trace.sh … | grep -c DNAT", "still 3 on the root", 3), ("get pod $POD -o wide", "quarantined, still Running: debug it", 4),
         ("6 hops", "dev-lab API → syncer → root pod → root slice → kube-proxy → iptables", 5)]),
 "t4": dict(title="Task 4 · Headless Service: DNS instead of NAT", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- dig +short echo.lab-tools.svc.cluster.local"),
   (0, "out", ["10.43.87.12"]),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- dig +short echo-headless.lab-tools.svc.cluster.local"),
   (0, "out", ["10.42.0.21", "10.42.0.22", "10.42.0.23"]),
   (1, "cmd", "kubectl --context spark-root -n vc-dev-lab get svc echo-headless-x-lab-tools-x-dev-lab"),
   (1, "out", ["NAME                                  TYPE        CLUSTER-IP   EXTERNAL-IP   PORT(S)    AGE", "echo-headless-x-lab-tools-x-dev-lab   ClusterIP   None         <none>        8080/TCP   …"]),
   (1, "where", ("spark", "~")),
   (1, "cmd", "sudo iptables-save -t nat | grep -c echo-headless"),
   (1, "out", ["0        # kube-proxy ignores it"])],
   side=[("dig +short echo…", "one ClusterIP", 0), ("dig +short echo-headless…", "three pod IPs from dev-lab's CoreDNS", 1),
         ("root get svc echo-headless-…", "CLUSTER-IP None", 2), ("iptables-save | grep -c", "0 rules: DNS does the job", 3)]),
 "t5": dict(title="Task 5 · Conntrack", where="spark", path="~", items=[
   (0, "cmd", "sudo sysctl net.netfilter.nf_conntrack_max net.netfilter.nf_conntrack_count"),
   (0, "out", ["net.netfilter.nf_conntrack_max = 1310720", "net.netfilter.nf_conntrack_count = …"]),
   (0, "cmd", "ECHO_CIP=$(kubectl --context spark-root -n vc-dev-lab get svc echo-x-lab-tools-x-dev-lab -o jsonpath='{.spec.clusterIP}')"),
   (1, "cmd", "sudo conntrack -L -d \"$ECHO_CIP\" 2>/dev/null | head -3"),
   (1, "out", ["tcp  6 117 TIME_WAIT src=10.42.0.15 dst=10.43.87.12 sport=… dport=80 src=10.42.0.22 dst=10.42.0.15 sport=8080 dport=… [ASSURED] …", "…"]),
   (1, "cmd", "sudo conntrack -C"),
   (1, "out", ["…"]),
   (1, "where", ("mac", "any folder")),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- sh -c 'for i in $(seq 2000); do curl -s -o /dev/null echo; done'"),
   (1, "where", ("spark", "~")),
   (1, "cmd", "sudo conntrack -C"),
   (1, "out", ["…        # ≈ +2000, back down after ~120 s (TIME_WAIT) · far below 5 % of the max"])],
   side=[("sysctl nf_conntrack_max", "≥ 1,310,720: written by kube-proxy", 0), ("conntrack -L -d $ECHO_CIP", "orig dst = ClusterIP · reply src = pod IP", 2),
         ("2000 × curl (MacBook)", "short connections from netshoot", 4), ("conntrack -C", "rises, then falls after ~120 s", 5)]),
 "t6": dict(title="Task 6 · Graceful termination (no dropped streams)", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context spark-root apply -k manifests/root-llms/40-ingress"),
   (0, "out", ["deployment.apps/mock-llm unchanged", "deployment.apps/mock-llm-canary unchanged", "…"]),
   (0, "cmd", "kubectl --context spark-root -n llm-serving exec -i deploy/mock-llm-canary -- python3 - <<'PY' &"),
   (0, "out", ["> import json, urllib.request", "> req = urllib.request.Request(\"http://mock-llm:8000/v1/chat/completions\", data=json.dumps({\"stream\": True, \"max_tokens\": 400}).encode())",
               "> …   count the data: lines, print \"stream CUT after\" on an exception", "> PY"]),
   (0, "cmd", "sleep 3; kubectl --context spark-root -n llm-serving delete pod -l app=mock-llm --wait=false; wait"),
   (1, "out", ["pod \"mock-llm-…\" deleted", "pod \"mock-llm-…\" deleted", "stream CUT after <n> events: …        # n well below 400"]),
   (1, "out", ["# the fix (applied to vLLM in Chapter 20):", "#   lifecycle.preStop.exec.command: [\"sleep\", \"15\"]", "#   terminationGracePeriodSeconds: 120"])],
   side=[("apply -k root-llms/40-ingress", "mock-llm ×2 at 20 tokens/s · mock-llm-canary", 0), ("python3 … max_tokens 400 &", "a ~20 s stream through Service mock-llm", 1),
         ("delete pod -l app=mock-llm", "3 s in: SIGTERM and endpoint removal run in parallel", 2), ("preStop sleep 15", "let the EndpointSlice change propagate first", 3)]),
 "t7": dict(title="Task 7 · The front door: a LoadBalancer IP", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context spark-root -n ingress get svc traefik-lab"),
   (0, "out", ["NAME          TYPE           CLUSTER-IP   EXTERNAL-IP     PORT(S)", "traefik-lab   LoadBalancer   10.43.…      192.168.0.115   80:…/TCP,443:…/TCP"]),
   (0, "cmd", "kubectl --context spark-root -n metallb-system logs -l app.kubernetes.io/component=speaker --tail=50 | grep -i 192.168.0.115"),
   (0, "out", ["{…\"ips\":[\"192.168.0.115\"],…\"msg\":\"service has IP, announcing\",\"protocol\":\"layer2\",\"service\":\"ingress/traefik-lab\"…}"]),
   (0, "where", ("spark", "~")),
   (0, "cmd", "sudo iptables-save -t nat | grep -E '192.168.0.115|KUBE-EXT' | head"),
   (0, "out", ["-A KUBE-SERVICES -d 192.168.0.115/32 -p tcp -m comment --comment \"ingress/traefik-lab:web loadbalancer IP\" … -j KUBE-EXT-…",
               "-A KUBE-EXT-… -m comment --comment \"masquerade traffic for ingress/traefik-lab:web external destinations\" -j KUBE-MARK-MASQ",
               "-A KUBE-EXT-… -j KUBE-SVC-…"]),
   (1, "where", ("mac", "any folder")),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- curl -s -m3 -o /dev/null -w '%{http_code}\\n' -H 'Host: llm.lab.local' http://192.168.0.115/v1/models"),
   (1, "out", ["200"]),
   (1, "cmd", "kubectl --context spark-root -n kube-system exec ds/cilium -c cilium-agent -- hubble observe --namespace ingress --port 8000 --last 5"),
   (1, "out", ["… 10.42.0.147:… (host) -> ingress/traefik-lab-…:8000 (ID:…) to-endpoint FORWARDED (TCP Flags: SYN)     # not vc-dev-lab/…"])],
   side=[("get svc traefik-lab", "EXTERNAL-IP 192.168.0.115 from MetalLB", 0), ("speaker logs", "layer2: the Spark answers ARP for .115", 1),
         ("iptables-save … KUBE-EXT", "mark for masquerade, then KUBE-SVC", 2), ("curl from dev-lab", "200 through the front door", 3),
         ("hubble observe --namespace ingress", "source = the node (host), not vc-dev-lab", 4)]),
}

def sc_end(ctx, t, c):
    t0, t1 = c[0][0], c[1][0]
    text(ctx, 120, 180, "If something's off", 36, AMBER, ap(t, t0), bold=True)
    items = [("No KUBE-SVC chain", "not synced to vc-dev-lab, or kube-proxy not in iptables mode"),
             ("One replica hot, others idle", "keep-alive pinning → L7 balancing (Traefik, gateway)"),
             ("Random drops under load", "conntrack full: dmesg | grep 'nf_conntrack: table full'")]
    for i, (h, d) in enumerate(items):
        b = ap(t, t0 + .4 + i * 2.6)
        box(ctx, 120, 205 + i * 128, 900, 112, PANEL, b, stroke=AMBER)
        text(ctx, 150, 250 + i * 128, h, 27, TXT, b, bold=True)
        text(ctx, 150, 290 + i * 128, d, 22, MUT, b)
    text(ctx, 1090, 180, "You can now…", 36, GREEN, ap(t, t0 + .2), bold=True)
    checks = ["find the DNAT rules of any Service", "explain 1/3 · 1/2 · the rest", "show keep-alive beats a ClusterIP",
              "quarantine a pod by relabeling it", "stop rollouts cutting LLM streams"]
    for i, s in enumerate(checks):
        b = ap(t, t0 + .4 + i * .3)
        check(ctx, 1095, 210 + i * 62, GREEN, b); text(ctx, 1140, 232 + i * 62, s, 25, TXT, b)
    b = ap(t, t1)
    box(ctx, 120, 610, 1680, 220, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 170, 690, "NEXT", 26, MACC, b, bold=True)
    text(ctx, 170, 755, "Chapter 10 · CoreDNS & service discovery", 52, TXT, b, bold=True)
    text(ctx, 170, 805, "records, the ndots:5 tax, custom zones, DNS failures", 26, MUT, b)

DRAW = dict(title=sc_title, idea=sc_idea, hld=sc_hld, conn=sc_conn, types=sc_types, labintro=sc_labintro, end=sc_end)
SECTION = dict(title="Intro", idea="The big idea", hld="Architecture", conn="One connection", types="Types & modes",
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
