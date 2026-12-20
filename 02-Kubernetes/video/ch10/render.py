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


# ---------- scene drawings · Chapter 10 ----------
HEADER = "02-Kubernetes · Chapter 10 · CoreDNS & Service Discovery"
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
    text(ctx, 140, 400, "Chapter 10", 92, TXT, a, bold=True)
    text(ctx, 140, 480, "CoreDNS & Service Discovery", 52, TXT, ap(t, .5, .8))
    text(ctx, 140, 545, "records, the ndots:5 tax, custom zones, DNS failures", 52, MUT, ap(t, .7, .8))
    chips = [("60 min", BLUE), ("Risk: low (breakfix 07, ~5 min)", TEAL), ("Clusters: spark-root · dev-lab", PURP), ("dgx-spark-1 · GB10", GREEN)]
    x = 140
    for i, (s, col) in enumerate(chips):
        b = ap(t, 1.0 + i * .2)
        font(ctx, 24, bold=True); w = tw(ctx, s) + 40
        box(ctx, x, 610, w, 52, col, b, fa=.22, stroke=col, r=26)
        text(ctx, x + 20, 645, s, 24, TXT, b, bold=True); x += w + 18
    t1 = c[1][0]
    hops = [("dns-default", "ndots:5", GRAY), ("…lab-tools.svc…", "NXDOMAIN", RED), ("…svc.cluster.local", "NXDOMAIN", RED),
            ("…cluster.local", "NXDOMAIN", RED), ("huggingface.co.", "NOERROR", GREEN)]
    for i, (n, s, col) in enumerate(hops):
        b = ap(t, t1 + .3 + i * .5); x = 140 + i * 340
        node(ctx, x, 750, 290, 90, col, n, s, a=b)
        if i: arrow(ctx, [(x - 46, 795), (x - 4, 795)], MUT, b, t, t1 + .3 + i * .5, flow=False)

TRIES = [("huggingface.co.lab-tools.svc.cluster.local", RED), ("huggingface.co.svc.cluster.local", RED),
         ("huggingface.co.cluster.local", RED), ("huggingface.co.", GREEN)]

def sc_idea(ctx, t, c):
    cu = [x[0] for x in c]
    text(ctx, 100, 150, "Model servers resolve names constantly", 32, TXT, ap(t, cu[0] + .2), bold=True)
    x = 100
    for i, (s, col) in enumerate([("huggingface.co · cdn-lfs.hf.co", AMBER), ("nvcr.io", GREEN), ("qdrant.llm-serving", PURP), ("torchrun rendezvous", BLUE)]):
        x += chip(ctx, x, 175, s, col, ap(t, cu[0] + 1 + i * .5), 20, 42) + 12
    k = ap(t, cu[1])
    box(ctx, 100, 250, 900, 390, PANEL, k, stroke=LINE)
    text(ctx, 130, 298, "1 lookup of huggingface.co (1 dot < ndots:5)", 25, TXT, k, bold=True)
    for i, (n, col) in enumerate(TRIES):
        kk = ap(t, cu[1] + 1.5 + i * 1.1); y = 330 + i * 64
        for j, q in enumerate(("A", "AAAA")):
            box(ctx, 130 + j * 82, y, 74, 44, col, kk, fa=.85, r=8)
            text(ctx, 167 + j * 82, y + 30, q, 19, (0, 0, 0) if col == GREEN else (1, 1, 1), kk, bold=True, mono=True, align="c")
        text(ctx, 310, y + 30, n, 20, TXT if col == GREEN else LGRAY, kk, mono=True)
    kk = ap(t, cu[1] + 6)
    text(ctx, 130, 615, "= 8 queries · 6 of them NXDOMAIN", 25, AMBER, kk, bold=True)
    k = ap(t, cu[2])
    box(ctx, 1050, 140, 770, 500, (0.10, 0.09, 0.06), k, stroke=AMBER)
    text(ctx, 1085, 192, "Analogy · \"put me through to Maria\"", 28, TXT, k, bold=True)
    steps = [("your own team", RED), ("your floor", RED), ("the building", RED), ("outside phone book", GREEN)]
    for i, (s, col) in enumerate(steps):
        kk = ap(t, cu[2] + .6 + i * 1.0); y = 225 + i * 100
        box(ctx, 1130, y, 520, 72, col, kk, fa=.25, stroke=col, r=12)
        text(ctx, 1160, y + 46, s, 26, TXT, kk, bold=True)
        text(ctx, 1625, y + 46, "✓" if col == GREEN else "not here", 22, col if col == GREEN else (1, .55, .5), kk, bold=True, align="r")
        if i: arrow(ctx, [(1100, y - 64), (1100, y + 36), (1126, y + 36)], LGRAY, 1, t, cu[2] + .5 + i * 1.0, flow=False, lw=2)
    k = ap(t, cu[3])
    box(ctx, 100, 675, 1720, 205, (0.06, 0.12, 0.2), k, stroke=BLUE, lw=3)
    text(ctx, 130, 717, "\"cluster DNS\" is three servers here", 28, TXT, k, bold=True)
    for i, (n, s, col) in enumerate([("root CoreDNS", "10.43.0.10 · reads the root API", BLUE), ("dev-lab CoreDNS", "reads only dev-lab's API", GRAY),
                                     ("dev-llms CoreDNS", "reads only dev-llms' API", DARK)]):
        node(ctx, 130 + i * 570, 745, 530, 100, col, n, s, a=ap(t, cu[3] + .8 + i * .5))

def podbox(ctx, x, y, w, h, title, lines, a, col=LGRAY):
    if a <= 0: return
    box(ctx, x, y, w, h, PANEL, a, stroke=col, lw=2)
    text(ctx, x + 20, y + 38, title, 21, TXT, a, bold=True)
    for i, l in enumerate(lines):
        text(ctx, x + 20, y + 78 + i * 32, l, 18, LGRAY if i else TXT, a, mono=True)

def sc_hld(ctx, t, c):
    cu = [x[0] for x in c]
    k = ap(t, cu[1])
    podbox(ctx, 60, 130, 470, 175, "root pod · platform-tools/netshoot-host",
           ["nameserver 10.43.0.10", "search platform-tools.svc.cluster.local …", "options ndots:5"], k)
    node(ctx, 600, 150, 320, 95, PURP, "root kube-dns", "kube-system · 10.43.0.10", a=ap(t, cu[1] + .5))
    arrow(ctx, [(534, 200), (596, 200)], LGRAY, 1, t, cu[1] + .4, "53", (565, 200))
    node(ctx, 990, 150, 300, 95, BLUE, "root CoreDNS ×2", "kube-system", a=ap(t, cu[1] + .9))
    arrow(ctx, [(924, 197), (986, 197)], PURP, 1, t, cu[1] + .8, flow=False)
    node(ctx, 1380, 150, 280, 95, BLUE, "root API server", a=ap(t, cu[1] + 1.4))
    arrow(ctx, [(1376, 197), (1294, 197)], BLUE, 1, t, cu[1] + 1.4, "watch", (1335, 175), dash=[8, 6])
    k = ap(t, cu[2])
    group(ctx, 960, 270, 680, 270, "root Corefile (kubeadm-owned ConfigMap)", k)
    rows = [("kubernetes cluster.local", "→ root Services, pods", BLUE), ("log", "(lab addition)", AMBER),
            ("lab.local:53", "→ forward 192.168.0.1", TEAL), ("forward . /etc/resolv.conf", "→ node upstream", LGRAY)]
    for i, (a_, b_, col) in enumerate(rows):
        kk = ap(t, cu[2] + .5 + i * .8); y = 320 + i * 52
        square(ctx, 985, y - 4, col, 20, kk)
        text(ctx, 1020, y + 13, a_, 19, TXT, kk, bold=True, mono=True)
        text(ctx, 1620, y + 13, b_, 19, MUT, kk, align="r")
    ctx.set_source_rgba(*LINE, k); ctx.set_line_width(2); ctx.move_to(1140, 245); ctx.line_to(1140, 270); ctx.stroke()
    node(ctx, 1690, 360, 180, 110, DARK, "site DNS", "192.168.0.1", a=ap(t, cu[2] + 3))
    arrow(ctx, [(1640, 415), (1686, 415)], LGRAY, 1, t, cu[2] + 3.2, flow=False)
    k = ap(t, cu[3])
    podbox(ctx, 60, 570, 470, 200, "tenant pod · dev-lab lab-tools/dns-default",
           ["nameserver = dev-lab's kube-dns IP", "search lab-tools.svc.cluster.local …", "options ndots:5 (by the syncer)", "= a root pod in vc-dev-lab"], k, col=GRAY)
    node(ctx, 570, 610, 400, 95, PURP, "dev-lab kube-dns", "kube-dns-x-kube-system-x-dev-lab", a=ap(t, cu[3] + .6))
    arrow(ctx, [(534, 657), (566, 657)], LGRAY, 1, t, cu[3] + .5, flow=False)
    node(ctx, 1010, 610, 300, 95, GRAY, "dev-lab CoreDNS", "root pod in vc-dev-lab", a=ap(t, cu[3] + 1.2))
    arrow(ctx, [(974, 657), (1006, 657)], PURP, 1, t, cu[3] + 1.1, flow=False)
    node(ctx, 1380, 610, 280, 95, GRAY, "dev-lab API server", a=ap(t, cu[3] + 2.4))
    arrow(ctx, [(1376, 657), (1314, 657)], LGRAY, 1, t, cu[3] + 2.4, "watch", (1345, 635), dash=[8, 6])
    arrow(ctx, [(1160, 709), (1160, 760), (1780, 760), (1780, 474)], LGRAY, 1, t, cu[3] + 3.4, "forward . (its own Corefile)", (1470, 760))
    k = ap(t, cu[4])
    box(ctx, 100, 800, 1720, 80, (0.06, 0.12, 0.2), k, stroke=BLUE, lw=3)
    text(ctx, 960, 851, "two resolvers, one network · the difference is the API server each one reads", 27, TXT, k, bold=True, align="c")

DLANES = [("dns-default pod\nndots 5", GRAY), ("dev-lab CoreDNS", PURP), ("dev-lab API server", BLUE), ("upstream\n(forward line)", DARK)]
DMSGS = [(0, 2, 1, "watch: dev-lab Services + EndpointSlices only"),
         (1, 0, 1, "huggingface.co.lab-tools.svc.cluster.local"), (1, 1, 0, "NXDOMAIN (from the watch cache)"),
         (1, 0, 1, "huggingface.co.svc.cluster.local"), (1, 1, 0, "NXDOMAIN"), (1, 0, 1, "huggingface.co.cluster.local"), (1, 1, 0, "NXDOMAIN"),
         (2, 0, 1, "huggingface.co."), (2, 1, 3, "forward: not a cluster.local name"), (2, 3, 1, "A and AAAA records"), (2, 1, 0, "NOERROR + addresses")]

def sc_conn(ctx, t, c):
    lx = [260 + i * 460 for i in range(4)]
    seqdiag(ctx, t, c, DLANES, DMSGS, lx, top=110, bottom=880, y0=220, step=48, lane_w=300)
    k = ap(t, c[3][0])
    box(ctx, 360, 770, 1200, 90, PANEL, k, stroke=AMBER, fa=.97)
    text(ctx, 960, 825, "A + AAAA × 4 names = 8 packets  ·  with ndots:1 → 2", 27, TXT, k, bold=True, align="c")

RECS = [("svc.ns.svc.cluster.local", "A → the ClusterIP", PURP), ("headless svc.ns.svc.cluster.local", "A → every ready pod IP", PURP),
        ("_http._tcp.echo.lab-tools.svc.cluster.local", "SRV → port + target", PURP), ("ddp-0.ddp-workers.batch.svc.cluster.local", "A → that one pod", PURP),
        ("kps-prometheus.observability… from a vCluster", "NXDOMAIN: root-only", RED)]
FIXES = [("1 · trailing dot", "huggingface.co.", "zero cost · some HTTP libraries mishandle the dot in Host:", GREEN),
         ("2 · ndots: \"1\"", "pod dnsConfig.options", "the syncer keeps it · qdrant works, qdrant.llm-serving needs .svc", BLUE),
         ("3 · NodeLocal DNSCache", "DaemonSet on every root node", "caches on the node, no conntrack for UDP · DC scale", PURP)]

def sc_fixes(ctx, t, c):
    cu = [x[0] for x in c]
    text(ctx, 100, 150, "Records · inside the cluster that owns the Service", 32, TXT, ap(t, cu[0] + .2), bold=True)
    for i, (q, a_, col) in enumerate(RECS):
        kk = ap(t, cu[0] + 1 + i * 1.3); y = 172 + i * 54
        box(ctx, 100, y, 1720, 46, PANEL, kk, stroke=RED if col == RED else LINE, r=10)
        text(ctx, 125, y + 31, q, 20, TXT, kk, mono=True)
        text(ctx, 1795, y + 31, a_, 22, (1, .55, .5) if col == RED else GREEN, kk, bold=True, align="r")
    for i, (h, w_, d, col) in enumerate(FIXES):
        kk = ap(t, cu[1 + i] + (.8 if i == 0 else .2)); x = 100 + i * 580
        box(ctx, x, 470 + (1 - kk) * 12, 560, 260, PANEL, kk, stroke=col, lw=3)
        box(ctx, x, 470 + (1 - kk) * 12, 560, 60, col, kk, fa=.85, r=14)
        text(ctx, x + 24, 510, h, 27, (0, 0, 0) if col == GREEN else (1, 1, 1), kk, bold=True)
        text(ctx, x + 24, 575, w_, 21, LGRAY, kk, mono=True)
        para(ctx, x + 24, 620, d, 510, 22, TXT, kk)
    k = ap(t, cu[3] + 3)
    box(ctx, 100, 765, 1720, 90, (0.10, 0.09, 0.06), k, stroke=AMBER)
    text(ctx, 960, 820, "NXDOMAIN ratio > 50 % in coredns_dns_responses_total = the ndots tax in a graph", 25, TXT, k, bold=True, align="c")

TASKS = [("1", "Resolvers", "mac"), ("2", "Log + lab.local", "mac"), ("3", "Amplification", "mac"), ("4", "Records", "mac"), ("5", "Outage drill", "mac")]
LAB_TITLE = "Lab · three DNS servers, one tax"
LAB_SUB = "low risk: breakfix 07 breaks root name resolution for ~5 min"

TERMS = {
 "t1": dict(title="Task 1 · Inspect the resolvers", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context spark-root apply -k manifests/root/30-networking && kubectl --context dev-lab apply -k manifests/dev-lab/30-networking"),
   (0, "out", ["deployment.apps/netshoot-host unchanged", "pod/dns-default unchanged", "pod/dns-ndots1 unchanged", "…"]),
   (0, "cmd", "kubectl --context spark-root -n platform-tools exec deploy/netshoot-host -- cat /etc/resolv.conf"),
   (0, "out", ["search platform-tools.svc.cluster.local svc.cluster.local cluster.local …", "nameserver 10.43.0.10", "options ndots:5"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools exec dns-default -- cat /etc/resolv.conf"),
   (1, "out", ["search lab-tools.svc.cluster.local svc.cluster.local cluster.local", "nameserver 10.43.…        # dev-lab's kube-dns, not 10.43.0.10", "options ndots:5"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools exec dns-ndots1 -- cat /etc/resolv.conf"),
   (1, "out", ["…", "options ndots:1 single-request-reopen"]),
   (1, "cmd", "kubectl --context spark-root -n vc-dev-lab get pod -l app=dns-lab -o jsonpath='{range .items[*]}{.metadata.name}{\" \"}{.spec.dnsPolicy}{\" \"}{.spec.dnsConfig.nameservers}{\"\\n\"}{end}'"),
   (1, "out", ["dns-default-x-lab-tools-x-dev-lab None [\"10.43.…\"]", "dns-ndots1-x-lab-tools-x-dev-lab None [\"10.43.…\"]"]),
   (1, "cmd", "kubectl --context dev-lab -n kube-system get cm coredns -o jsonpath='{.data.Corefile}'"),
   (1, "out", [".:53 {", "    …", "    forward . …        # note this line: Task 5 needs it", "}"])],
   side=[("apply -k …/30-networking", "netshoot-host, dns-default (ndots:5), dns-ndots1 (ndots:1)", 0), ("netshoot-host resolv.conf", "root pod → 10.43.0.10", 1),
         ("dns-default resolv.conf", "dev-lab's kube-dns · lab-tools search path", 2), ("root copies: dnsPolicy", "None + that nameserver: the syncer wrote it", 4),
         ("dev-lab Corefile", "its forward line decides Task 5", 5)]),
 "t2": dict(title="Task 2 · Query logging and the lab.local zone (root)", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context spark-root -n kube-system get cm coredns -o yaml > /tmp/coredns-before.yaml"),
   (0, "cmd", "kubectl --context spark-root apply -f manifests/root/30-networking/coredns-corefile.yaml"),
   (0, "out", ["Warning: resource configmaps/coredns is missing the kubectl.kubernetes.io/last-applied-configuration annotation …", "configmap/coredns configured",
               "# kubeadm's default + log + lab.local:53 { forward . 192.168.0.1 }"]),
   (1, "cmd", "sleep 35"),
   (1, "cmd", "kubectl --context spark-root -n kube-system logs -l k8s-app=kube-dns --tail=5 | grep -i reload"),
   (1, "out", ["[INFO] Reloading", "[INFO] Reloading complete"]),
   (1, "cmd", "kubectl --context spark-root -n kube-system logs -l k8s-app=kube-dns -f --tail=0 --prefix=false >> /tmp/coredns.log &"),
   (1, "cmd", "jobs"),
   (1, "out", ["[1]+  Running    kubectl --context spark-root -n kube-system logs -l k8s-app=kube-dns -f … &"])],
   side=[("get cm coredns -o yaml > /tmp/…", "keep kubeadm's version", 0), ("apply coredns-corefile.yaml", "the warning is expected: kubeadm created it", 1),
         ("logs … | grep -i reload", "the reload plugin: ~30 s, no restart", 3), ("logs -f … >> /tmp/coredns.log &", "background job, for Task 3", 4),
         ("kubeadm upgrade", "rewrites the Corefile: re-apply afterwards", 5)]),
 "t3": dict(title="Task 3 · Measure the amplification (root pod)", where="mac", path="any folder", items=[
   (0, "cmd", ": > /tmp/coredns.log; sleep 1"),
   (0, "cmd", "kubectl --context spark-root -n platform-tools exec deploy/netshoot-host -- sh -c 'getent ahosts huggingface.co >/dev/null'"),
   (0, "cmd", "sleep 2; echo \"netshoot-host: $(grep -c 'huggingface' /tmp/coredns.log) queries\""),
   (0, "out", ["netshoot-host: 8 queries"]),
   (1, "cmd", "grep huggingface /tmp/coredns.log | awk '{print $5, $6, $7, $12}' | head -12"),
   (1, "out", ["\"AAAA IN huggingface.co.platform-tools.svc.cluster.local. NXDOMAIN", "\"A IN huggingface.co.platform-tools.svc.cluster.local. NXDOMAIN", "…",
               "\"A IN huggingface.co. NOERROR"]),
   (1, "cmd", "kill %1")],
   side=[(": > /tmp/coredns.log", "empty the log (the job appends)", 0), ("getent ahosts huggingface.co", "one lookup from a root pod", 1),
         ("grep -c huggingface", "8: A + AAAA × 3 domains + the real name", 2), ("kill %1", "stop the background log job", 4)]),
 "t3b": dict(title="Task 3 · Measure the amplification (dev-lab pods)", where="mac", path="any folder", items=[
   (0, "cmd", "for p in dns-default dns-ndots1; do echo \"── $p\"; kubectl --context dev-lab -n lab-tools exec $p -- sh -c 'tcpdump -nli eth0 udp dst port 53 2>/dev/null & sleep 1; getent ahosts huggingface.co >/dev/null; sleep 2; kill $!' | awk '{print $(NF-2), $(NF-1)}' | sort | uniq -c; done"),
   (0, "out", ["── dns-default", "      1 A? huggingface.co.", "      1 A? huggingface.co.cluster.local.", "      1 A? huggingface.co.lab-tools.svc.cluster.local.",
               "      1 A? huggingface.co.svc.cluster.local.", "      1 AAAA? huggingface.co.", "      1 AAAA? huggingface.co.cluster.local.",
               "      1 AAAA? huggingface.co.lab-tools.svc.cluster.local.", "      1 AAAA? huggingface.co.svc.cluster.local."]),
   (1, "out", ["── dns-ndots1", "      1 A? huggingface.co.", "      1 AAAA? huggingface.co."]),
   (1, "cmd", "for p in dns-default dns-ndots1; do kubectl --context dev-lab -n lab-tools exec $p -- sh -c 'time (for i in $(seq 50); do getent ahosts huggingface.co >/dev/null; done)' 2>&1 | grep real | sed \"s/^/$p /\"; done"),
   (1, "out", ["dns-default real   0m…s", "dns-ndots1 real    0m…s      # lower: the gap depends on the upstream"])],
   side=[("tcpdump … udp dst port 53", "count packets on the pod's eth0", 0), ("dns-default", "8 queries: the search list first", 0),
         ("dns-ndots1", "2 queries: the real name only", 0), ("time … seq 50", "50 lookups each: ndots:1 is faster", 1)]),
 "t4": dict(title="Task 4 · Records, and where they stop", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- dig +short echo.lab-tools.svc.cluster.local"),
   (0, "out", ["10.43.87.12"]),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- dig +short echo-headless.lab-tools.svc.cluster.local"),
   (0, "out", ["10.42.0.21", "10.42.0.22", "10.42.0.23"]),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- dig +short SRV _http._tcp.echo.lab-tools.svc.cluster.local"),
   (0, "out", ["0 100 80 echo.lab-tools.svc.cluster.local."]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- dig +short kps-prometheus.observability.svc.cluster.local"),
   (1, "out", ["# (empty: root-only)"]),
   (1, "cmd", "kubectl --context spark-root -n platform-tools exec deploy/netshoot-host -- dig +short echo.lab-tools.svc.cluster.local"),
   (1, "out", ["# (empty: dev-lab-only)"]),
   (1, "cmd", "kubectl --context spark-root -n platform-tools exec deploy/netshoot-host -- dig +short echo-x-lab-tools-x-dev-lab.vc-dev-lab.svc.cluster.local"),
   (1, "out", ["10.43.87.12        # the same ClusterIP: one Service, two names"]),
   (1, "cmd", "kubectl --context spark-root -n platform-tools exec deploy/netshoot-host -- dig +short dgx-spark-2.lab.local"),
   (1, "out", ["…        # what your site DNS has (empty is fine with one Spark)"])],
   side=[("dig echo.lab-tools…", "one ClusterIP", 0), ("dig echo-headless.lab-tools…", "three pod IPs", 1), ("dig SRV _http._tcp.echo…", "port 80 + target", 2),
         ("root name from dev-lab", "empty · and dev-lab's name from the root too", 3), ("echo-x-lab-tools-x-dev-lab.vc-dev-lab…", "the root's name: same ClusterIP", 5),
         ("dgx-spark-2.lab.local", "via the root's lab.local zone", 6)]),
 "t5": dict(title="Task 5 · Outage drill (breakfix 07)", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "scripts/breakfix.sh inject 07"),
   (0, "cmd", "kubectl --context spark-root -n platform-tools exec deploy/netshoot-host -- curl -s -m3 http://kps-grafana.observability || echo \"name lookup failed\""),
   (0, "out", ["name lookup failed"]),
   (0, "cmd", "kubectl --context spark-root -n platform-tools exec deploy/netshoot-host -- curl -s -m3 -o /dev/null -w '%{http_code}\\n' \"http://$(kubectl --context spark-root -n observability get svc kps-grafana -o jsonpath='{.spec.clusterIP}')\""),
   (0, "out", ["302        # by IP → works: it's DNS, not the network"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- curl -s -m3 http://echo.lab-tools && echo \" ← cluster names still work\""),
   (1, "out", ["echo-5d8f7c9b4-… ← cluster names still work"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools exec deploy/netshoot -- dig +short +time=2 huggingface.co || echo \"external names fail\""),
   (1, "out", ["…        # depends on dev-lab's forward line (Task 1)"]),
   (1, "cmd", "scripts/breakfix.sh answer 07; scripts/breakfix.sh reset 07; kubectl --context spark-root -n kube-system get deploy coredns"),
   (1, "out", ["NAME      READY   UP-TO-DATE   AVAILABLE   AGE", "coredns   2/2     2            2           …"]),
   (1, "cmd", "sed '/^        log$/d' manifests/root/30-networking/coredns-corefile.yaml | kubectl --context spark-root apply -f -"),
   (1, "out", ["configmap/coredns configured        # query log off"])],
   side=[("breakfix.sh inject 07", "root CoreDNS scaled to 0", 0), ("curl by name (root)", "name lookup failed", 1), ("curl by ClusterIP (root)", "200 or 302: the network is fine", 2),
         ("curl echo.lab-tools (dev-lab)", "still works: its own CoreDNS is up", 3), ("reset 07 · get deploy coredns", "2/2 again", 5), ("sed '/log/d' … | apply", "turn the chatty query log off", 6)]),
}

def sc_end(ctx, t, c):
    t0, t1 = c[0][0], c[1][0]
    text(ctx, 120, 180, "If something's off", 36, AMBER, ap(t, t0), bold=True)
    items = [("Names fail in every root pod", "root CoreDNS down? try by IP: IP works → it's DNS"),
             ("A tenant can't resolve a root Service", "by design: its CoreDNS knows only its own API"),
             ("Slow first request to HF / NGC", "the ndots tax → trailing dot or ndots:1")]
    for i, (h, d) in enumerate(items):
        b = ap(t, t0 + .4 + i * 2.6)
        box(ctx, 120, 205 + i * 128, 900, 112, PANEL, b, stroke=AMBER)
        text(ctx, 150, 250 + i * 128, h, 27, TXT, b, bold=True)
        text(ctx, 150, 290 + i * 128, d, 22, MUT, b)
    text(ctx, 1090, 180, "You can now…", 36, GREEN, ap(t, t0 + .2), bold=True)
    checks = ["name each pod's DNS server", "count queries: ndots:5 vs ndots:1", "edit the kubeadm Corefile safely",
              "resolve A, headless and SRV records", "tell a DNS outage from a network one"]
    for i, s in enumerate(checks):
        b = ap(t, t0 + .4 + i * .3)
        check(ctx, 1095, 210 + i * 62, GREEN, b); text(ctx, 1140, 232 + i * 62, s, 25, TXT, b)
    b = ap(t, t1)
    box(ctx, 120, 610, 1680, 220, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 170, 690, "NEXT", 26, MACC, b, bold=True)
    text(ctx, 170, 755, "Chapter 11 · Ingress controllers & Gateway API", 52, TXT, b, bold=True)
    text(ctx, 170, 805, "Traefik on 192.168.0.115: the LLM front door", 26, MUT, b)

DRAW = dict(title=sc_title, idea=sc_idea, hld=sc_hld, conn=sc_conn, fixes=sc_fixes, labintro=sc_labintro, end=sc_end)
SECTION = dict(title="Intro", idea="The big idea", hld="Architecture", conn="One lookup", fixes="Records & fixes",
               labintro="Lab", t1="Lab · Task 1", t2="Lab · Task 2", t3="Lab · Task 3", t3b="Lab · Task 3", t4="Lab · Task 4",
               t5="Lab · Task 5", end="Wrap-up")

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
