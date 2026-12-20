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

# ---------- scene drawings · Chapter 06 ----------
HEADER = "02-Kubernetes · Chapter 06 · kube-controller-manager & Controllers"
LGRAY = (0.75, 0.78, 0.82)
DARK = (0.30, 0.33, 0.37)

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
    text(ctx, 140, 300, "02-KUBERNETES  ·  PART II  ·  CONTROLLERS & SCHEDULING", 24, GREEN, a, bold=True)
    text(ctx, 140, 400, "Chapter 06", 92, TXT, a, bold=True)
    text(ctx, 140, 480, "kube-controller-manager & Controllers", 52, TXT, ap(t, .5, .8))
    text(ctx, 140, 545, "reconciliation loops, informers, leader election, your own", 52, MUT, ap(t, .7, .8))
    chips = [("90 min", BLUE), ("Risk: low (1-min controller-manager stop)", TEAL),
             ("Clusters: dev-lab · spark-root", PURP), ("1 DGX Spark · GB10", GREEN)]
    x = 140
    for i, (s, col) in enumerate(chips):
        b = ap(t, 1.0 + i * .2)
        font(ctx, 24, bold=True); w = tw(ctx, s) + 40
        box(ctx, x, 610, w, 52, col, b, fa=.22, stroke=col, r=26)
        text(ctx, x + 20, 645, s, 24, TXT, b, bold=True); x += w + 18
    t1 = c[1][0]
    steps = [("watch", "LIST, then WATCH", BLUE), ("compare", "desired vs actual", PURP), ("write", "only the difference", TEAL)]
    for i, (n, s, col) in enumerate(steps):
        b = ap(t, t1 + .3 + i * .6); x = 140 + i * 560
        node(ctx, x, 730, 420, 90, col, n, s, a=b)
        if i: arrow(ctx, [(x - 136, 775), (x - 4, 775)], MUT, b, t, t1 + .3 + i * .6, flow=False)
    arrow(ctx, [(1470, 820), (1470, 880), (350, 880), (350, 824)], GREEN, 1, t, t1 + 2.3, "again, forever", (910, 880))

def sc_idea(ctx, t, c):
    cu = [x[0] for x in c]
    b = ap(t, cu[0] + .2)
    text(ctx, 100, 160, "Everything automatic is a controller", 38, TXT, b, bold=True)
    chips_wrap(ctx, 100, 190, 1740, ["ReplicaSet: replace a crashed pod", "ResourceQuota: hold a budget", "Job: clean up a run",
                                     "Kueue: admit a gang", "GPU Operator", "vCluster syncer"], BLUE, t, cu[0] + .6, .45)
    # thermostat
    b = ap(t, cu[1])
    box(ctx, 80, 270, 760, 600, (0.10, 0.09, 0.06), b, stroke=AMBER)
    text(ctx, 120, 322, "Analogy · a thermostat", 30, TXT, b, bold=True)
    pts = [(460, 420), (690, 700), (230, 700)]
    labs = [("read", "actual 18°", BLUE), ("compare", "setting 21°", PURP), ("switch", "heat on / off", TEAL)]
    for i, ((x, y), (n, s, col)) in enumerate(zip(pts, labs)):
        k = ap(t, cu[1] + .5 + i * .7)
        node(ctx, x - 130, y - 50, 260, 100, col, n, s, a=k)
    for i in range(3):
        p, q = pts[i], pts[(i + 1) % 3]
        dx, dy = q[0] - p[0], q[1] - p[1]; L = math.hypot(dx, dy)
        s0 = (p[0] + dx / L * 95, p[1] + dy / L * 75); s1 = (q[0] - dx / L * 95, q[1] - dy / L * 75)
        arrow(ctx, [s0, s1], AMBER, 1, t, cu[1] + 1.0 + i * .7, flow=(i == 2))
    text(ctx, 460, 830, "it never asks how the room got cold", 24, AMBER, ap(t, cu[1] + 3), align="c")
    # debug questions
    b = ap(t, cu[2])
    box(ctx, 880, 270, 960, 600, PANEL, b, stroke=LINE)
    text(ctx, 910, 322, "3 controller-managers on dgx-spark-1 · debug any of them:", 26, TXT, b, bold=True)
    qs = ["which cluster's controller owns this object?", "what does it watch?", "what does it compare, and write?", "is it running, and leader?"]
    for i, q in enumerate(qs):
        k = ap(t, cu[2] + 1.2 + i * .9); y = 360 + i * 120
        box(ctx, 905, y, 910, 100, (0.03, 0.04, 0.055), k, stroke=LINE, r=10)
        ctx.new_path(); ctx.arc(955, y + 50, 22, 0, 2 * math.pi); ctx.set_source_rgba(*BLUE, k); ctx.fill()
        text(ctx, 955, y + 59, str(i + 1), 24, (1, 1, 1), k, bold=True, align="c")
        text(ctx, 1000, y + 60, q, 27, TXT, k, bold=True)

def sc_loop(ctx, t, c):
    cu = [x[0] for x in c]
    b = ap(t, cu[0] + .2)
    group(ctx, 70, 230, 360, 300, "kube-apiserver (any of the 3)", b, col=LINE)
    cyl(ctx, 110, 290, 280, 170, AMBER, "objects", "spec + status", a=b)
    group(ctx, 490, 150, 1360, 600, "any controller", b, col=TEAL)
    k = ap(t, cu[1])
    node(ctx, 530, 220, 340, 110, BLUE, "Reflector", "LIST, then WATCH", a=k)
    arrow(ctx, [(390, 345), (460, 345), (460, 275), (526, 275)], LGRAY, 1, t, cu[1] + .2, "watch", (460, 310))
    cyl(ctx, 990, 200, 330, 140, AMBER, "Informer cache", "(Indexer)", a=ap(t, cu[1] + .8))
    arrow(ctx, [(870, 270), (986, 270)], LGRAY, 1, t, cu[1] + 1.1)
    k = ap(t, cu[2])
    node(ctx, 530, 420, 340, 110, BLUE, "event handlers", "ADD · UPDATE · DELETE", a=k)
    arrow(ctx, [(700, 330), (700, 416)], LGRAY, 1, t, cu[2] + .2)
    node(ctx, 990, 420, 330, 110, PURP, "work queue", "dedup · rate-limit · retry", a=ap(t, cu[2] + .9))
    arrow(ctx, [(870, 475), (986, 475)], LGRAY, 1, t, cu[2] + 1.1)
    k = ap(t, cu[3])
    node(ctx, 1450, 420, 360, 110, BLUE, "worker", "reconcile(key)", a=k)
    arrow(ctx, [(1320, 475), (1446, 475)], LGRAY, 1, t, cu[3] + .2)
    arrow(ctx, [(1520, 416), (1520, 378), (1160, 378), (1160, 344)], TEAL, 1, t, cu[3] + 1.0, "read: cache, not API", (1340, 378))
    arrow(ctx, [(1630, 530), (1630, 690), (250, 690), (250, 474)], GREEN, 1, t, cu[3] + 2.2, "create / update / patch · resourceVersion", (940, 690))
    k = ap(t, cu[4])
    cyl(ctx, 1450, 190, 360, 130, AMBER, "Lease", "kube-system/…", a=k)
    text(ctx, 1630, 360, "one leader · renew every 2 s", 20, AMBER, k, mono=True, align="c")
    k = ap(t, cu[4] + 1)
    box(ctx, 70, 790, 1780, 80, PANEL, k, stroke=LINE)
    text(ctx, 960, 842, "the same pattern in the controller-manager, the syncer, Kueue, the GPU Operator and slice-ledger", 24, TXT, k, align="c")

def sc_props(ctx, t, c):
    cu = [x[0] for x in c]
    text(ctx, 100, 170, "Three properties · three debugging clues", 38, TXT, ap(t, cu[0] + .2), bold=True)
    cards = [("Level-triggered", "reconcile(key) looks at the current state and makes it right, whatever event arrived",
              "a missed event is harmless: the next resync fixes it", GREEN),
             ("Idempotent writes", "writing the same desired state twice changes nothing",
              "a hot loop shows up as etcd churn and API load, at the root too", AMBER),
             ("One active leader", "a Lease names the one copy that may act; standbys wait",
              "two writers on one object = the classic flapping bug", BLUE)]
    for i, (h, d, clue, col) in enumerate(cards):
        k = ap(t, cu[i + 1]); x = 90 + i * 590
        box(ctx, x, 220 + (1 - k) * 14, 560, 620, PANEL, k, stroke=col, lw=3)
        ctx.new_path(); ctx.arc(x + 60, 290, 30, 0, 2 * math.pi); ctx.set_source_rgba(*col, k); ctx.fill()
        text(ctx, x + 60, 302, str(i + 1), 32, (0, 0, 0) if col == GREEN else (1, 1, 1), k, bold=True, align="c")
        text(ctx, x + 110, 303, h, 32, TXT, k, bold=True)
        para(ctx, x + 35, 400, d, 490, 26, TXT, k)
        kk = ap(t, cu[i + 1] + 2)
        box(ctx, x + 25, 640, 510, 170, (0.03, 0.04, 0.055), kk, stroke=col, r=10)
        text(ctx, x + 45, 680, "debug clue", 20, col, kk, bold=True)
        para(ctx, x + 45, 722, clue, 470, 24, TXT, kk)

def sc_who(ctx, t, c):
    cu = [x[0] for x in c]
    b = ap(t, cu[0] + .2)
    group(ctx, 70, 120, 820, 340, "dev-lab control plane · pod vc-dev-lab/dev-lab-0", b, col=GRAY, dash=[8, 5], bottom=True)
    group(ctx, 990, 120, 860, 520, "root control plane · static pods on dgx-spark-1", b, col=TEAL, bottom=True)
    k = ap(t, cu[1])
    node(ctx, 100, 150, 360, 100, GRAY, "dev-lab API server", "(SQLite)", a=k)
    node(ctx, 100, 275, 760, 110, GRAY, "dev-lab controller-manager", "Deployment · ReplicaSet · Job · quota · GC · namespace", a=ap(t, cu[1] + .6))
    k = ap(t, cu[2])
    node(ctx, 1020, 150, 380, 100, BLUE, "root API server", "(etcd)", a=k)
    node(ctx, 1430, 150, 390, 100, BLUE, "root scheduler", a=ap(t, cu[2] + .3))
    node(ctx, 1020, 270, 800, 140, BLUE, "root controller-manager", "node lifecycle · node IPAM · PV binding · root quotas · GC", a=ap(t, cu[2] + .6))
    text(ctx, 1420, 396, "+ Deployments of the platform and the LLM stack", 18, (1, 1, 1), ap(t, cu[2] + 1.4), mono=True, align="c")
    k = ap(t, cu[2] + 2)
    text(ctx, 1040, 445, "other controllers on the root", 20, MUT, k, mono=True)
    chips_wrap(ctx, 1040, 465, 780, ["GPU Operator", "Cilium", "MetalLB", "kps", "slice-ledger", "Kueue", "KEDA", "KServe"], GREEN, t, cu[2] + 2.2, .15, 19, 38)
    k = ap(t, cu[3])
    node(ctx, 500, 150, 360, 100, DARK, "syncer", "virtual ⇄ host", a=k)
    arrow(ctx, [(860, 185), (1016, 185)], LGRAY, 1, t, cu[3] + .4, "pods ↓", (938, 160))
    arrow(ctx, [(1016, 225), (864, 225)], LGRAY, 1, t, cu[3] + .8, "status ↑", (938, 262))
    k = ap(t, cu[3] + 1.6)
    box(ctx, 70, 680, 1780, 190, (0.03, 0.04, 0.055), k, stroke=LINE)
    text(ctx, 110, 728, "A tenant's Deployment never reaches the root", 28, TXT, k, bold=True)
    text(ctx, 110, 778, "inside dev-lab:", 24, MUT, k, mono=True)
    text(ctx, 400, 778, "Deployment echo → ReplicaSet echo-… → Pod echo-…", 24, TXT, k, mono=True)
    text(ctx, 110, 828, "at the root:", 24, MUT, k, mono=True)
    text(ctx, 400, 828, "bare pod echo-…-x-lab-tools-x-dev-lab · no ReplicaSet owner", 24, AMBER, k, mono=True)

FLANES = [("kubectl\n(dev-lab)", (0.24, 0.26, 0.29)), ("dev-lab API\n(SQLite)", GRAY), ("dev-lab RS\ncontroller", GRAY), ("dev-lab\nsyncer", GRAY),
          ("root API", BLUE), ("root\nscheduler", BLUE), ("kubelet", TEAL)]
FMSGS = [(1, 0, 1, "DELETE lab-tools/echo-…-abcde"), (1, 1, 2, "watch: deletionTimestamp"), (1, 1, 3, "watch: same event"),
         (1, 3, 4, "DELETE …-x-lab-tools-x-dev-lab"), (1, 4, 6, "watch: stop the containers"),
         (2, 2, 2, "reconcile: want 3, have 2"), (2, 2, 1, "POST pod echo-…-fghij"), (2, 1, 3, "watch: new pod"), (2, 3, 4, "POST host copy (APF lane)"),
         (3, 5, 4, "binding → dgx-spark-1"), (3, 6, 4, "PATCH status Running"), (3, 4, 3, "watch: host status"), (3, 3, 1, "copy status + events")]

def sc_flow(ctx, t, c):
    lx = [160 + i * 262 for i in range(7)]
    seqdiag(ctx, t, c, FLANES, FMSGS, lx, top=110, bottom=810, y0=222, step=46, lane_w=220)
    k = ap(t, c[3][0] + 2.5)
    box(ctx, 80, 830, 1760, 80, (0.20, 0.07, 0.07), k, stroke=RED, lw=3)
    text(ctx, 960, 882, "the root's controller-manager is in none of these steps", 28, TXT, k, bold=True, align="c")

TASKS = [("1", "Who is leader?", "mac+spark"), ("2", "Chain reaction", "mac"), ("3", "Quota controller", "mac+spark"),
         ("4", "Garbage collection", "mac"), ("5", "Your own controller", "mac"), ("6", "The syncer", "mac")]
LAB_TITLE = "Lab · watch controllers reconcile, then write one"
LAB_SUB = "low risk: Task 3 stops the root's controller-manager for about a minute"

TERMS = {
 "t1": dict(title="Task 1 · Who is leader? Three controller-managers on one node", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context spark-root -n kube-system get lease kube-controller-manager kube-scheduler -o custom-columns=NAME:.metadata.name,HOLDER:.spec.holderIdentity,RENEWED:.spec.renewTime,DURATION:.spec.leaseDurationSeconds"),
   (0, "out", ["NAME                      HOLDER               RENEWED   DURATION", "kube-controller-manager   dgx-spark-1_<uuid>   …         15",
               "kube-scheduler            dgx-spark-1_<uuid>   …         15"]),
   (0, "cmd", "while true; do kubectl --context spark-root -n kube-system get lease kube-controller-manager -o jsonpath='{.spec.renewTime}{\"\\n\"}'; sleep 1; done"),
   (0, "out", ["…:41.…Z", "…:43.…Z", "…:45.…Z          # every ~2 s · Ctrl-C to stop"]),
   (1, "where", ("spark", "any folder")),
   (1, "cmd", "pgrep -a kube-controller | cut -c1-160"),
   (1, "out", ["… kube-controller-manager … --allocate-node-cidrs=true …     # the root", "… kube-controller-manager … --kubeconfig=…                  # in dev-lab-0",
               "… kube-controller-manager … --kubeconfig=…                  # in dev-llms-0"]),
   (1, "cmd", "for p in $(pgrep kube-controller); do echo \"== $p\"; tr '\\0' '\\n' < /proc/$p/cmdline | grep -E -- '--(controllers|leader-elect|kubeconfig|cluster-cidr|allocate-node-cidrs)' ; done"),
   (1, "out", ["== …", "--allocate-node-cidrs=true", "--cluster-cidr=10.42.0.0/16", "…", "== …", "--controllers=…   # node-facing ones switched off", "--kubeconfig=…    # its own API server", "…"])],
   side=[("get lease … custom-columns", "HOLDER dgx-spark-1_<uuid> for both", 0), ("while … renewTime …", "advances every ~2 s; stuck > 15 s = down", 1),
         ("pgrep -a kube-controller", "three processes: the root + one per vCluster", 2), ("/proc/$p/cmdline", "root: node IPAM on · vClusters: node controllers off", 3)]),
 "t2": dict(title="Task 2 · Watch the Deployment → ReplicaSet → Pod chain react", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context dev-lab apply -k manifests/dev-lab/30-networking"),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools get events -w &"),
   (0, "cmd", "POD=$(kubectl --context dev-lab -n lab-tools get pod -l app=echo -o name | head -1)"),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools delete \"$POD\" --wait=false"),
   (0, "out", ["…   Normal   SuccessfulCreate   replicaset/echo-…   Created pod: echo-…", "…   Normal   Scheduled          pod/echo-…          Successfully assigned …",
               "…   Normal   Pulled · Created · Started   pod/echo-…     # copied up from the root"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools set image deploy/echo echo=registry.k8s.io/e2e-test-images/agnhost:2.52"),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools rollout status deploy/echo"),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools get rs -l app=echo"),
   (1, "out", ["NAME     DESIRED   CURRENT   READY   AGE", "echo-…   3         3         3       …", "echo-…   0         0         0       …     # kept for rollback"]),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools rollout undo deploy/echo"),
   (1, "out", ["deployment.apps/echo rolled back"]),
   (1, "where", ("mac", "any folder")),
   (1, "cmd", "kubectl --context spark-root -n vc-dev-lab get deploy,rs"),
   (1, "out", ["# nothing for echo: those objects exist only in dev-lab"])],
   side=[("delete \"$POD\" --wait=false", "SuccessfulCreate from replicaset-controller ~1 s later", 3),
         ("set image … agnhost:2.52", "ScalingReplicaSet pairs from deployment-controller", 4), ("get rs -l app=echo", "the old RS at 0, kept for rollback", 6),
         ("rollout undo deploy/echo", "back to the original image", 7), ("get deploy,rs (root)", "no Deployment, no RS: bare host pods", 8)]),
 "t3": dict(title="Task 3 · Quota controller: status.used is written by a controller", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context dev-lab apply -f manifests/dev-lab/50-workloads/tokenizer-indexed-job.yaml"),
   (0, "cmd", "kubectl --context dev-lab -n tenant-alpha describe resourcequota tenant-budget | grep -E 'cpu|pods'"),
   (0, "out", ["limits.cpu     400m   500m", "pods           2      10", "requests.cpu   400m   500m"]),
   (0, "cmd", "kubectl --context spark-root -n vc-dev-lab describe resourcequota vcluster-budget | grep -E 'cpu|memory'"),
   (0, "out", ["requests.cpu      …   2      # the same pods again + the control plane", "requests.memory   …   4Gi"]),
   (1, "where", ("spark", "any folder")),
   (1, "cmd", "sudo mv /etc/kubernetes/manifests/kube-controller-manager.yaml /etc/kubernetes/"),
   (1, "where", ("mac", "any folder")),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools scale deploy echo --replicas=1"),
   (1, "cmd", "kubectl --context spark-root -n vc-dev-lab get resourcequota vcluster-budget -o jsonpath='{.status.used.requests\\.cpu}{\"\\n\"}'"),
   (1, "out", ["…          # unchanged: nobody releases the usage"]),
   (1, "cmd", "kubectl --context spark-root -n platform-tools delete pod -l app=slice-ledger --wait=false"),
   (1, "cmd", "kubectl --context spark-root -n platform-tools get pods -l app=slice-ledger"),
   (1, "out", ["No resources found in platform-tools namespace.      # NOT replaced"]),
   (2, "where", ("spark", "any folder")),
   (2, "cmd", "sudo mv /etc/kubernetes/kube-controller-manager.yaml /etc/kubernetes/manifests/"),
   (2, "where", ("mac", "any folder")),
   (2, "cmd", "sleep 30; kubectl --context spark-root -n vc-dev-lab get resourcequota vcluster-budget -o jsonpath='{.status.used.requests\\.cpu}{\"\\n\"}'"),
   (2, "out", ["…          # drops"]),
   (2, "cmd", "kubectl --context dev-lab -n lab-tools scale deploy echo --replicas=3")],
   side=[("describe resourcequota (both)", "dev-lab 400m / 500m · the root counts the same pods again", 1),
         ("sudo mv … (Spark)", "the kubelet stops the root's controller-manager", 3), ("scale echo · read used", "dev-lab still works; root used unchanged", 4),
         ("delete slice-ledger pod", "not replaced: the root's RS controller is down", 6), ("mv back · sleep 30", "used drops, slice-ledger is back", 8)]),
 "t4": dict(title="Task 4 · Garbage collection: cascade vs orphan", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context dev-lab -n lab-tools get rs -l app=echo -o jsonpath='{.items[0].metadata.ownerReferences}' | jq"),
   (0, "out", ["[", "  {", "    \"apiVersion\": \"apps/v1\",", "    \"controller\": true,", "    \"kind\": \"Deployment\",", "    \"name\": \"echo\",", "    …", "  }", "]"]),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools delete deploy echo --cascade=orphan"),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools get rs,pod -l app=echo"),
   (0, "out", ["NAME                     DESIRED   CURRENT   READY", "replicaset.apps/echo-…   3         3         3",
               "pod/echo-…   1/1   Running   …", "pod/echo-…   1/1   Running   …", "pod/echo-…   1/1   Running   …"]),
   (1, "cmd", "kubectl --context dev-lab apply -k manifests/dev-lab/30-networking"),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools get rs -l app=echo -o jsonpath='{.items[0].metadata.ownerReferences[0].name}{\"\\n\"}'"),
   (1, "out", ["echo          # the new Deployment adopted the old RS · no new pods"])],
   side=[("get rs … ownerReferences", "kind Deployment · name echo · controller: true", 0), ("delete deploy echo --cascade=orphan", "the RS and its 3 pods keep running", 1),
         ("apply -k 30-networking", "the new Deployment adopts the RS by selector + hash", 3), ("…ownerReferences[0].name", "echo: adopted, no new pods", 4)]),
 "t5": dict(title="Task 5 · Run your own controller (on the root)", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context spark-root apply -k manifests/root/45-controller"),
   (0, "cmd", "kubectl --context spark-root -n platform-tools logs deploy/slice-ledger -f &"),
   (0, "cmd", "kubectl --context spark-root apply -k manifests/root/70-gpu"),
   (0, "cmd", "kubectl --context spark-root -n platform-tools scale deploy gemm-contention --replicas=2"),
   (0, "cmd", "scripts/breakfix.sh inject 02"),
   (0, "out", ["relist: 0 GPU pods, resourceVersion=81234", "reconciled: dgx-spark-1=2/15", "reconciled: dgx-spark-1=4/15"]),
   (1, "cmd", "kubectl --context spark-root -n platform-tools get cm gpu-slice-ledger -o jsonpath='{.data.dgx-spark-1}' | jq"),
   (1, "out", ["{ \"used\": 4, \"capacity\": 15,", "  \"holders\": [", "    \"platform-tools/gemm-contention-…-a [1, Running]\",",
               "    \"platform-tools/gemm-contention-…-b [1, Running]\",", "    \"vc-dev-lab/bf02-gpu-…-x-lab-tools-x-dev-lab (dev-lab: lab-tools/bf02-gpu-…) [1, Running]\",",
               "    \"vc-dev-lab/bf02-gpu-…-x-lab-tools-x-dev-lab (dev-lab: lab-tools/bf02-gpu-…) [1, Running]\" ] }"]),
   (1, "cmd", "sleep 130; kubectl --context spark-root -n platform-tools logs deploy/slice-ledger --since=2m | grep -c reconciled"),
   (1, "out", ["0"]),
   (1, "cmd", "kubectl --context spark-root auth can-i update configmaps/other -n platform-tools --as=system:serviceaccount:platform-tools:slice-ledger"),
   (1, "out", ["no"]),
   (2, "cmd", "kubectl --context spark-root -n platform-tools patch cm gpu-slice-ledger --type merge -p '{\"data\":{\"dgx-spark-1\":\"tampered\"}}'"),
   (2, "cmd", "kubectl --context spark-root -n platform-tools scale deploy gemm-contention --replicas=1"),
   (2, "cmd", "kubectl --context spark-root -n platform-tools get cm gpu-slice-ledger -o jsonpath='{.data.dgx-spark-1}' | jq .used"),
   (2, "out", ["3          # rewritten only because something changed"]),
   (2, "cmd", "kubectl --context spark-root -n platform-tools scale deploy gemm-contention --replicas=0"),
   (2, "cmd", "scripts/breakfix.sh reset 02; kill %1")],
   side=[("apply -k 45-controller", "slice-ledger + least-privilege RBAC", 0), ("scale … · inject 02", "2 + 2 slice holders; 4 bf02 pods stay Pending", 3),
         ("get cm gpu-slice-ledger", "used 4 / 15 · holders with their dev-lab names", 5), ("grep -c reconciled", "0 after 130 s: idempotent", 6),
         ("auth can-i … configmaps/other", "no: least privilege", 7), ("patch … tampered", "survives until the next change: the bug", 8)]),
 "t6": dict(title="Task 6 · The syncer is a controller too", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context dev-lab -n lab-tools get pods -l app=echo -w &"),
   (0, "cmd", "HPOD=$(kubectl --context spark-root -n vc-dev-lab get pods -o name | grep -- '-x-lab-tools-x-dev-lab' | grep echo | head -1)"),
   (0, "cmd", "kubectl --context spark-root -n vc-dev-lab delete \"$HPOD\" --wait=false"),
   (0, "out", ["echo-…-abcde   1/1   Terminating   …", "echo-…-fghij   0/1   Pending       …", "echo-…-fghij   1/1   Running       …"]),
   (1, "cmd", "kill %1"),
   (1, "cmd", "kubectl --context spark-root -n vc-dev-lab get pods -o json | jq -r '.items[] | select(.metadata.name|test(\"echo\")) | .metadata.managedFields[].manager' | sort | uniq -c"),
   (1, "out", ["      3 kubelet", "      3 …            # the vCluster syncer"]),
   (1, "cmd", "kubectl --context spark-root get --raw /metrics | grep -E 'apiserver_flowcontrol_dispatched_requests_total\\{.*spark-vcluster-syncers' | head -3"),
   (1, "out", ["apiserver_flowcontrol_dispatched_requests_total{…,priority_level=\"spark-vcluster-syncers\"} …"])],
   side=[("get pods -l app=echo -w &", "watch dev-lab while the root changes", 0), ("delete \"$HPOD\" (root)", "the virtual pod goes too; RS + syncer rebuild it", 2),
         ("… managedFields[].manager", "two writers: the syncer and the kubelet", 4), ("get --raw /metrics | grep …", "the syncer's requests in APF lane spark-vcluster-syncers", 5)]),
}

def sc_end(ctx, t, c):
    t0, t1 = c[0][0], c[1][0]
    text(ctx, 120, 180, "If something's off", 36, AMBER, ap(t, t0), bold=True)
    items = [("root objects don't reconcile", "Lease renewTime stale → crictl ps -a, fix the static-pod manifest"),
             ("only a vCluster stalls", "its control-plane pod: get pods -n vc-dev-lab · logs dev-lab-0"),
             ("an object flips every few seconds", "two managers on one field: --show-managed-fields")]
    for i, (h, d) in enumerate(items):
        b = ap(t, t0 + .4 + i * 3.0)
        box(ctx, 120, 205 + i * 128, 900, 112, PANEL, b, stroke=AMBER)
        text(ctx, 150, 250 + i * 128, h, 27, TXT, b, bold=True)
        text(ctx, 150, 290 + i * 128, d, 22, MUT, b)
    text(ctx, 1090, 180, "You can now…", 36, GREEN, ap(t, t0 + .2), bold=True)
    checks = ["find the leader of a root controller", "say which controller made an object", "explain the controller-manager outage",
              "orphan a ReplicaSet, then adopt it", "run a least-privilege controller"]
    for i, s in enumerate(checks):
        b = ap(t, t0 + .4 + i * .3)
        check(ctx, 1095, 210 + i * 62, GREEN, b); text(ctx, 1140, 232 + i * 62, s, 25, TXT, b)
    b = ap(t, t1)
    box(ctx, 120, 610, 1680, 220, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 170, 690, "NEXT", 26, MACC, b, bold=True)
    text(ctx, 170, 755, "Chapter 07 · kube-scheduler & AI batch scheduling", 52, TXT, b, bold=True)
    text(ctx, 170, 805, "priorities, preemption, taints, Kueue gangs, DRA", 26, MUT, b)

DRAW = dict(title=sc_title, idea=sc_idea, loop=sc_loop, props=sc_props, who=sc_who, flow=sc_flow, labintro=sc_labintro, end=sc_end)
SECTION = dict(title="Intro", idea="The big idea", loop="The reconcile loop", props="Three properties", who="Who reconciles what",
               flow="One deleted pod", labintro="Lab", t1="Lab · Task 1", t2="Lab · Task 2", t3="Lab · Task 3", t4="Lab · Task 4",
               t5="Lab · Task 5", t6="Lab · Task 6", end="Wrap-up")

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
