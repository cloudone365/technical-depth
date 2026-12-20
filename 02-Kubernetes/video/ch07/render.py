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

# ---------- scene drawings · Chapter 07 ----------
HEADER = "02-Kubernetes · Chapter 07 · kube-scheduler & AI Batch Scheduling"
LGRAY = (0.75, 0.78, 0.82)
DARK = (0.30, 0.33, 0.37)

def chip(ctx, x, y, s, col, a=1.0, size=20, h=40):
    font(ctx, size, bold=True); w = tw(ctx, s) + 28
    box(ctx, x, y, w, h, col, a, fa=.22, stroke=col, r=h / 2)
    text(ctx, x + 14, y + h / 2 + size * .36, s, size, TXT, a, bold=True)
    return w

def sc_title(ctx, t, c):
    a = ap(t, .2, .8)
    text(ctx, 140, 300, "02-KUBERNETES  ·  PART II  ·  CONTROLLERS & SCHEDULING", 24, GREEN, a, bold=True)
    text(ctx, 140, 400, "Chapter 07", 92, TXT, a, bold=True)
    text(ctx, 140, 480, "kube-scheduler & AI Batch Scheduling", 52, TXT, ap(t, .5, .8))
    text(ctx, 140, 545, "priorities, preemption, taints, Kueue gangs, DRA", 52, MUT, ap(t, .7, .8))
    chips = [("90 min", BLUE), ("Risk: low (preempts lab pods)", TEAL),
             ("Clusters: spark-root · dev-lab · dev-llms", PURP), ("1 DGX Spark · GB10", GREEN)]
    x = 140
    for i, (s, col) in enumerate(chips):
        b = ap(t, 1.0 + i * .2)
        font(ctx, 24, bold=True); w = tw(ctx, s) + 40
        box(ctx, x, 610, w, 52, col, b, fa=.22, stroke=col, r=26)
        text(ctx, x + 20, 645, s, 24, TXT, b, bold=True); x += w + 18
    t1 = c[1][0]
    hops = [("Kueue", "when?", TEAL), ("ResourceQuota", "whether?", RED), ("kube-scheduler", "where?", BLUE), ("dgx-spark-1", "15 slices", GREEN)]
    for i, (n, s, col) in enumerate(hops):
        b = ap(t, t1 + .3 + i * .6); x = 140 + i * 420
        node(ctx, x, 750, 340, 90, col, n, s, a=b)
        if i: arrow(ctx, [(x - 76, 795), (x - 4, 795)], MUT, b, t, t1 + .3 + i * .6, flow=False)

SL = [("platform", 2, PURP), ("llm-serving", 6, GREEN), ("batch", 3, TEAL), ("dev-lab", 2, GRAY), ("dev-llms", 2, DARK)]

def sc_idea(ctx, t, c):
    cu = [x[0] for x in c]
    b = ap(t, cu[0] + .2)
    text(ctx, 100, 160, "1 GB10 = 15 time-slices, shared by everyone", 36, TXT, b, bold=True)
    x = 100; n = 0
    for name, k_, col in SL:
        kk = ap(t, cu[0] + 1 + n * .25)
        for j in range(k_):
            box(ctx, x + 3, 190, 108, 64, col, kk, r=6)
            x += 114
        text(ctx, x - k_ * 114 / 2, 290, name + " " + str(k_), 21, TXT, kk, bold=True, align="c")
        n += 1
    k = ap(t, cu[1])
    probs = [("serving vs experiments", "a notebook must not block the endpoint", "priority + preemption", BLUE),
             ("a 2-rank job gets 1 slice", "it holds it forever, waiting for its peer", "gang admission · Kueue", TEAL)]
    for i, (h, d, fix, col) in enumerate(probs):
        kk = ap(t, cu[1] + .5 + i * 1.5); y = 330 + i * 215
        box(ctx, 100, y + (1 - kk) * 14, 840, 195, PANEL, kk, stroke=col)
        text(ctx, 130, y + 52, h, 28, TXT, kk, bold=True)
        text(ctx, 130, y + 95, d, 23, MUT, kk)
        chip(ctx, 130, y + 125, "→ " + fix, col, kk, 21, 44)
    k = ap(t, cu[2])
    box(ctx, 980, 330, 840, 410, (0.10, 0.09, 0.06), k, stroke=AMBER)
    text(ctx, 1010, 380, "Analogy · a restaurant", 28, TXT, k, bold=True)
    for r in range(2):
        tx, ty = 1110 + r * 360, 520
        kk = ap(t, cu[2] + .5 + r * 1.2)
        box(ctx, tx, ty, 200, 110, LINE, kk, r=10)
        for j, (cx, cy) in enumerate([(tx + 50, ty - 30), (tx + 150, ty - 30), (tx + 50, ty + 140), (tx + 150, ty + 140)]):
            col = (GREEN if r == 0 else (AMBER if j < 2 else LINE))
            ctx.new_path(); ctx.arc(cx, cy, 22, 0, 2 * math.pi); ctx.set_source_rgba(*col, kk); ctx.fill()
        text(ctx, tx + 100, ty + 205, "party of 4 seated whole" if r == 0 else "2 chairs held, nobody eats", 21,
             GREEN if r == 0 else AMBER, kk, bold=True, align="c")
    k = ap(t, cu[3])
    box(ctx, 100, 780, 1720, 90, (0.06, 0.12, 0.2), k, stroke=BLUE, lw=3)
    text(ctx, 960, 836, "only the root runs a scheduler · the vClusters have none", 30, TXT, k, bold=True, align="c")

def sc_hld(ctx, t, c):
    cu = [x[0] for x in c]
    b = ap(t, cu[0] + .2)
    node(ctx, 50, 200, 310, 100, GRAY, "Job in batch", "queue train · suspended", a=b)
    node(ctx, 50, 360, 310, 90, GREEN, "vLLM", "llm-serving", a=ap(t, cu[0] + .4))
    node(ctx, 50, 520, 310, 90, DARK, "synced pods", "dev-lab · dev-llms", a=ap(t, cu[0] + .6))
    k = ap(t, cu[1])
    group(ctx, 420, 140, 380, 250, "Kueue · WHEN?", k, col=TEAL)
    node(ctx, 440, 185, 340, 70, BLUE, "LocalQueue batch/train", a=k)
    node(ctx, 440, 275, 340, 95, BLUE, "ClusterQueue spark-cq", "2 CPU · 12Gi · 3 slices", a=ap(t, cu[1] + .4))
    arrow(ctx, [(360, 225), (436, 225)], LGRAY, 1, t, cu[1] + .2, flow=False)
    arrow(ctx, [(780, 322), (815, 322), (815, 370), (846, 370)], TEAL, 1, t, cu[1] + 1.2, "whole gang", (872, 300))
    k = ap(t, cu[2])
    node(ctx, 850, 330, 310, 210, RED, "ResourceQuota", "WHETHER?", a=k)
    text(ctx, 1005, 580, "batch · serving · vcluster-budget", 18, LGRAY, k, mono=True, align="c")
    arrow(ctx, [(360, 405), (846, 405)], LGRAY, 1, t, cu[2] + .3, flow=False)
    arrow(ctx, [(360, 565), (800, 565), (800, 500), (846, 500)], LGRAY, 1, t, cu[2] + .6, flow=False)
    kk = ap(t, cu[2] + 1.8)
    box(ctx, 50, 650, 1110, 110, (0.20, 0.07, 0.07), kk, stroke=RED)
    text(ctx, 80, 695, "refused: FailedCreate on the Job · or, for a synced pod,", 22, TXT, kk, bold=True)
    text(ctx, 80, 732, "Pending in the vCluster with NO scheduler events", 22, AMBER, kk, bold=True)
    k = ap(t, cu[3])
    group(ctx, 1220, 140, 390, 640, "kube-scheduler · WHERE?", k, col=BLUE)
    sch = [("activeQ", "sorted by priority", 185, 80), ("Filter", "resources · taints · affinity", 295, 80), ("Score", None, 405, 66), ("Bind", None, 500, 66)]
    for i, (n, s, y, h) in enumerate(sch):
        node(ctx, 1240, y, 340, h, BLUE, n, s, a=ap(t, cu[3] + .2 + i * .4))
        if i: arrow(ctx, [(1410, sch[i - 1][2] + sch[i - 1][3]), (1410, y - 4)], LGRAY, 1, t, cu[3] + .2 + i * .4, flow=False, lw=2)
    node(ctx, 1240, 640, 340, 100, (0.55, 0.15, 0.14), "PostFilter", "preempt lower priority", a=ap(t, cu[3] + 2))
    arrow(ctx, [(1580, 335), (1598, 335), (1598, 690), (1584, 690)], AMBER, 1, t, cu[3] + 2.2, flow=False, lw=2)
    arrow(ctx, [(1160, 435), (1190, 435), (1190, 225), (1236, 225)], LGRAY, 1, t, cu[3] + .1, "admitted", (1190, 330))
    node(ctx, 1650, 470, 230, 140, GREEN, "dgx-spark-1", "15 slices", a=ap(t, cu[3] + 1.6))
    arrow(ctx, [(1580, 533), (1646, 533)], GREEN, 1, t, cu[3] + 1.8, flow=False)
    kk = ap(t, cu[3] + 3)
    box(ctx, 50, 800, 1830, 80, PANEL, kk, stroke=LINE)
    text(ctx, 965, 852, "Kueue never binds pods  ·  quota never preempts anyone", 28, TXT, kk, bold=True, align="c")

LADDER = [("spark-platform", "100000", "PreemptLowerPriority", "monitoring · node-probe · vCluster control planes", PURP),
          ("spark-serving", "50000", "PreemptLowerPriority", "vLLM · Triton · SGLang (llm-serving)", GREEN),
          ("spark-interactive", "20000", "PreemptLowerPriority", "notebooks · dev pods (vCluster default)", BLUE),
          ("spark-batch", "10000", "Never", "Kueue-admitted training (batch)", TEAL),
          ("spark-preemptible", "1000", "Never", "best-effort experiments · filler", GRAY)]

def sc_ladder(ctx, t, c):
    cu = [x[0] for x in c]
    text(ctx, 100, 165, "The priority ladder · one ladder for all three clusters", 36, TXT, ap(t, cu[0] + .2), bold=True)
    for i, (n, v, pol, used, col) in enumerate(LADDER):
        k = ap(t, cu[0] + 1 + i * .5) if i < 3 else ap(t, cu[1] + 4 + (i - 3) * .7)
        y = 200 + i * 112; w = 1720 - i * 90
        box(ctx, 100, y + (1 - k) * 10, w, 96, PANEL, k, stroke=col, lw=3)
        box(ctx, 100, y + (1 - k) * 10, 18, 96, col, k, r=4)
        text(ctx, 145, y + 60, n, 27, TXT, k, bold=True, mono=True)
        text(ctx, 650, y + 60, v, 30, col if col != GRAY else LGRAY, k, bold=True, align="r")
        chip(ctx, 690, y + 26, "preemptionPolicy: " + pol, RED if pol == "Never" else BLUE, k, 18, 42)
        text(ctx, 1110, y + 56, used, 21, MUT, k)
    k = ap(t, cu[2])
    box(ctx, 100, 780, 1720, 100, (0.20, 0.07, 0.07), k, stroke=RED)
    text(ctx, 140, 826, "dev-llms pod at 50000 → evicts a root filler at 1000", 27, TXT, k, bold=True)
    text(ctx, 140, 862, "synced pods keep their value: tenants must never create PriorityClasses", 22, AMBER, k)

GLANES = [("kubectl\n(spark-root)", (0.24, 0.26, 0.29)), ("root API", BLUE), ("Job\ncontroller", BLUE), ("Kueue", TEAL), ("kube-scheduler", BLUE), ("kubelet", (0.30, 0.55, 0.0))]
GMSGS = [(1, 0, 1, "create Job gang-a (suspended · queue train)"), (1, 1, 2, "watch: suspended → no pods"), (1, 1, 3, "watch: Job with a queue-name"),
         (1, 3, 1, "create Workload (3 × 500m · 2Gi · 1 slice)"), (1, 3, 3, "1500m · 6Gi · 3 fit in 2 · 12Gi · 3?"),
         (2, 3, 1, "Admitted (gb10) · suspend false + nodeSelector"), (2, 1, 2, "watch: Job unsuspended"), (2, 2, 1, "create pods gang-a-0, -1, -2"),
         (2, 1, 1, "admission: PSA · LimitRange · batch-budget"),
         (3, 4, 1, "Filter → Score → bind dgx-spark-1"), (3, 5, 1, "status Running (rank 0..2)"), (3, 2, 1, "Job gang-a Complete"),
         (3, 3, 3, "release 3 slices · admit gang-b whole")]

def sc_gang(ctx, t, c):
    lx = [210 + i * 300 for i in range(6)]
    seqdiag(ctx, t, c, GLANES, GMSGS, lx, top=110, bottom=880, y0=225, step=50, lane_w=240)

TASKS = [("1", "Install Kueue", "mac"), ("2", "How it thinks", "mac"), ("3", "Preemption", "mac"), ("4", "Gang deadlock", "mac"),
         ("5", "Kueue gangs", "mac"), ("6", "Taints · affinity", "mac")]
LAB_TITLE = "Lab · priorities, preemption and gangs"
LAB_SUB = "low risk: preemption kills lab pods on purpose"

TERMS = {
 "t1": dict(title="Task 1 · Install Kueue and the queues (on the root)", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "scripts/install-addons.sh kueue"),
   (0, "out", ["…", "deployment \"kueue-controller-manager\" successfully rolled out"]),
   (0, "cmd", "kubectl --context spark-root apply -k manifests/root-llms/20-scheduling"),
   (0, "out", ["resourceflavor.kueue.x-k8s.io/gb10 created", "clusterqueue.kueue.x-k8s.io/spark-cq created", "localqueue.kueue.x-k8s.io/train created", "…"]),
   (0, "cmd", "kubectl --context spark-root get resourceflavors,clusterqueues"),
   (0, "out", ["NAME                                  AGE", "resourceflavor.kueue.x-k8s.io/gb10   …", "",
               "NAME                                      COHORT   PENDING WORKLOADS", "clusterqueue.kueue.x-k8s.io/spark-cq            0"]),
   (0, "cmd", "kubectl --context spark-root -n batch get localqueues"),
   (0, "out", ["NAME    CLUSTERQUEUE   PENDING WORKLOADS   …", "train   spark-cq       0                   …"]),
   (1, "cmd", "scripts/verify.sh llm-budget"),
   (1, "out", ["[PASS] batch batch-budget: 2 12Gi 3", "[PASS] Kueue spark-cq: 2 12Gi 3"]),
   (1, "cmd", "kubectl --context dev-lab get crd | grep -c kueue"),
   (1, "out", ["0"])],
   side=[("install-addons.sh kueue", "Kueue v0.13.4 in kueue-system, on the root", 0), ("apply -k root-llms/20-scheduling", "flavor gb10 · spark-cq · train · urgent / routine", 1),
         ("get clusterqueues · localqueues", "PENDING WORKLOADS 0 · train → spark-cq", 2), ("verify.sh llm-budget", "2 12Gi 3 twice: the same numbers", 4),
         ("grep -c kueue (dev-lab)", "0: no Kueue in the vClusters", 5)]),
 "t2": dict(title="Task 2 · See how the scheduler thinks", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context spark-root -n kube-system get pods -l component=kube-scheduler"),
   (0, "out", ["NAME                         READY   STATUS    RESTARTS   AGE", "kube-scheduler-dgx-spark-1   1/1     Running   …          …"]),
   (1, "cmd", "kubectl --context spark-root describe node dgx-spark-1 | sed -n '/Allocated resources/,/Events/p'"),
   (1, "out", ["Allocated resources:", "  Resource         Requests   Limits", "  cpu              …          …", "  memory           …          …",
               "  nvidia.com/gpu   …          …        # every slice in use, at most 15"]),
   (1, "cmd", "kubectl --context dev-lab describe node dgx-spark-1 | sed -n '/Allocated resources/,/Events/p'"),
   (1, "out", ["  nvidia.com/gpu   …          …        # much lower: only dev-lab's own pods"]),
   (1, "cmd", "kubectl --context spark-root get pods -A -o custom-columns='NS:.metadata.namespace,POD:.metadata.name,PRIO:.spec.priority,CLASS:.spec.priorityClassName,GPU:.spec.containers[*].resources.limits.nvidia\\.com/gpu' | awk 'NR==1 || $5!=\"<none>\"'"),
   (1, "out", ["NS            POD      PRIO    CLASS           GPU", "llm-serving   vllm-…   50000   spark-serving   1", "…"])],
   side=[("get pods -l component=kube-scheduler", "one: kube-scheduler-dgx-spark-1", 0), ("describe node (root)", "counts every pod on the Spark", 1),
         ("describe node (dev-lab)", "counts only dev-lab's pods", 2), ("custom-columns PRIO, CLASS, GPU", "the value the scheduler sorts on", 3)]),
 "t3": dict(title="Task 3 · Priority and preemption (on the root)", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "yq 'select(.kind==\"Deployment\")' manifests/root/20-scheduling/preemption-demo.yaml | kubectl --context spark-root apply -f -"),
   (0, "cmd", "alloc=$(kubectl --context spark-root get node dgx-spark-1 -o jsonpath='{.status.allocatable.nvidia\\.com/gpu}')"),
   (0, "cmd", "used=$(kubectl --context spark-root get pods -A -o json | jq '[.items[] | select(.status.phase==\"Running\" and (.metadata.labels.app // \"\") != \"filler\") | .spec.containers[].resources.limits[\"nvidia.com/gpu\"] // \"0\" | tonumber] | add // 0')"),
   (0, "cmd", "kubectl --context spark-root -n platform-tools scale deploy filler --replicas=$((alloc - used))"),
   (0, "cmd", "yq 'select(.kind==\"Pod\")' manifests/root/20-scheduling/preemption-demo.yaml | kubectl --context spark-root apply -f -"),
   (0, "cmd", "kubectl --context spark-root -n platform-tools get events --field-selector reason=Preempted"),
   (0, "out", ["Normal  Preempted  pod/filler-7c9…-k2x  Preempted by pod … on node dgx-spark-1"]),
   (1, "cmd", "kubectl --context spark-root -n platform-tools delete pod urgent"),
   (1, "cmd", "kubectl --context dev-llms apply -f -      # Pod llm-sandbox/urgent-from-dev-llms · spark-serving · 1 slice"),
   (1, "cmd", "kubectl --context spark-root -n vc-dev-llms get pods -o custom-columns=NAME:.metadata.name,CLASS:.spec.priorityClassName,PRIO:.spec.priority | grep urgent"),
   (1, "out", ["urgent-from-dev-llms-x-llm-sandbox-x-dev-llms   …   50000"]),
   (1, "cmd", "kubectl --context spark-root delete -f manifests/root/20-scheduling/preemption-demo.yaml --ignore-not-found")],
   side=[("yq … Deployment | apply", "filler: spark-preemptible, 1 slice each", 0), ("scale filler --replicas=…", "fill every free slice: the node is full", 3),
         ("yq … Pod | apply", "urgent at spark-serving (50000)", 4), ("events reason=Preempted", "one filler evicted for urgent", 5),
         ("dev-llms: urgent-from-dev-llms", "evicts another root filler: one ladder", 7), ("delete -f preemption-demo.yaml", "cleanup (and the dev-llms pod)", 9)]),
 "t4": dict(title="Task 4 · Reproduce the partial-gang deadlock (no Kueue)", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context spark-root -n vc-dev-lab describe resourcequota vcluster-budget | grep nvidia"),
   (0, "out", ["requests.nvidia.com/gpu   0     2"]),
   (0, "cmd", "kubectl --context dev-lab apply -f manifests/dev-lab/20-scheduling/no-kueue-deadlock.yaml"),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools get pods -l demo=deadlock -o wide"),
   (0, "out", ["job-x-0-…   1/1 Running   job-y-0-…   1/1 Running", "job-x-1-…   0/1 Pending   job-y-1-…   0/1 Pending"]),
   (0, "cmd", "kubectl --context dev-lab -n lab-tools logs -l demo=deadlock --prefix --tail=2"),
   (0, "out", ["[pod/job-x-0-…/rank] rank 0 waiting for job-x-1.peers", "[pod/job-y-0-…/rank] rank 0 waiting for job-y-1.peers"]),
   (1, "where", ("mac", "any folder")),
   (1, "cmd", "kubectl --context dev-lab -n lab-tools describe pod -l demo=deadlock | grep -E '^Name:|exceeded quota|Scheduled'"),
   (1, "out", ["Name:   job-x-1-…", "  Warning  …  exceeded quota: vcluster-budget, …", "Name:   job-y-1-…", "  Warning  …  exceeded quota: vcluster-budget, …", "…"]),
   (1, "cmd", "kubectl --context spark-root -n vc-dev-lab get pods | grep -- '-x-lab-tools-x-dev-lab' | grep job-"),
   (1, "out", ["job-x-0-…-x-lab-tools-x-dev-lab   1/1   Running   …", "job-y-0-…-x-lab-tools-x-dev-lab   1/1   Running   …     # only the rank-0s"]),
   ],
   side=[("describe … vcluster-budget", "nvidia used 0, hard 2 before you start", 0), ("apply no-kueue-deadlock.yaml", "job-x, job-y: 2 ranks × 1 slice each", 1),
         ("logs … --tail=2", "rank 0 waits for its peer, forever", 3), ("describe pod … | grep", "exceeded quota, no Scheduled: the root quota", 4),
         ("root: grep job-", "only the two rank-0 host copies exist", 5)]),
 "t5": dict(title="Task 5 · Fix it with Kueue gang admission (on the root)", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context spark-root apply -f manifests/root-llms/20-scheduling/gang-demo-jobs.yaml"),
   (0, "cmd", "kubectl --context spark-root -n batch get workloads"),
   (0, "out", ["NAME               QUEUE   RESERVED IN   ADMITTED   AGE", "job-gang-a-8f2c1   train   spark-cq      True       6s", "job-gang-b-1d9e0   train                              6s"]),
   (0, "cmd", "kubectl --context spark-root get clusterqueue spark-cq -o jsonpath='{.status.flavorsUsage}' | jq"),
   (0, "out", ["# gb10: nvidia.com/gpu 3 · cpu 1500m · memory 6Gi"]),
   (0, "cmd", "kubectl --context spark-root -n batch get jobs -o custom-columns=JOB:.metadata.name,SUSPENDED:.spec.suspend,ACTIVE:.status.active"),
   (0, "out", ["JOB      SUSPENDED   ACTIVE", "gang-a   false       3", "gang-b   true        <none>"]),
   (1, "cmd", "yq 'select(.metadata.name==\"gang-b\") | .metadata.name=\"gang-c\" | .metadata.labels[\"kueue.x-k8s.io/priority-class\"]=\"urgent\"' manifests/root-llms/20-scheduling/gang-demo-jobs.yaml | kubectl --context spark-root apply -f -"),
   (1, "cmd", "kubectl --context spark-root -n batch get workloads -o custom-columns=NAME:.metadata.name,PRIORITY:.spec.priority,QUEUE:.spec.queueName"),
   (1, "out", ["NAME               PRIORITY   QUEUE", "job-gang-a-8f2c1   100        train", "job-gang-b-1d9e0   100        train", "job-gang-c-…       1000       train     # admitted before gang-b"]),
   (1, "cmd", "kubectl --context spark-root -n batch delete jobs gang-a gang-b gang-c --ignore-not-found")],
   side=[("apply gang-demo-jobs.yaml", "gang-a, gang-b: 3 × 500m · 2Gi · 1 slice, suspended", 0), ("get workloads", "one ADMITTED True, the other no reservation", 1),
         ("flavorsUsage", "gpu 3 · cpu 1500m · memory 6Gi", 2), ("get jobs … SUSPENDED", "gang-b: suspended, zero pods", 3),
         ("yq … gang-c urgent", "priority 1000 jumps ahead of 100", 4)]),
 "t6": dict(title="Task 6 · Taints and affinity (ready for dgx-spark-2)", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "kubectl --context spark-root taint node dgx-spark-1 spark.lab/dedicated=gpu:PreferNoSchedule"),
   (0, "out", ["node/dgx-spark-1 tainted"]),
   (0, "cmd", "kubectl --context dev-lab get node dgx-spark-1 -o jsonpath='{.spec.taints}{\"\\n\"}'"),
   (0, "out", ["[{\"effect\":\"PreferNoSchedule\",\"key\":\"spark.lab/dedicated\",\"value\":\"gpu\"}]"]),
   (1, "cmd", "kubectl --context dev-lab apply -f manifests/dev-lab/20-scheduling/taints-affinity.yaml"),
   (1, "cmd", "kubectl --context dev-lab -n tenant-beta get pods -l app=affinity-demo -o wide"),
   (1, "out", ["NAME              READY   STATUS    …   NODE", "affinity-demo-…   1/1     Running   …   dgx-spark-1", "affinity-demo-…   1/1     Running   …   dgx-spark-1"]),
   (1, "cmd", "kubectl --context spark-root taint node dgx-spark-1 spark.lab/dedicated-"),
   (1, "out", ["node/dgx-spark-1 untainted"])],
   side=[("taint … PreferNoSchedule (root)", "discourages placement; nothing stops", 0), ("get node … taints (dev-lab)", "synced from the root", 1),
         ("apply taints-affinity.yaml", "tolerate, require gb10, prefer one per node", 2), ("get pods -o wide", "both on dgx-spark-1: one Spark", 3),
         ("taint … dedicated-", "remove it: Taints <none>", 4)]),
}

def sc_end(ctx, t, c):
    t0, t1 = c[0][0], c[1][0]
    text(ctx, 120, 180, "If something's off", 36, AMBER, ap(t, t0), bold=True)
    items = [("Job suspend: true, no pods", "Kueue hasn't admitted it → describe workload"),
             ("Insufficient memory in batch", "the models hold the shared pool: training waits"),
             ("No preemption victims found", "nothing of lower priority holds a slice")]
    for i, (h, d) in enumerate(items):
        b = ap(t, t0 + .4 + i * 3.0)
        box(ctx, 120, 205 + i * 128, 900, 112, PANEL, b, stroke=AMBER)
        text(ctx, 150, 250 + i * 128, h, 27, TXT, b, bold=True)
        text(ctx, 150, 290 + i * 128, d, 22, MUT, b)
    text(ctx, 1090, 180, "You can now…", 36, GREEN, ap(t, t0 + .2), bold=True)
    checks = ["say who decides whether, when, where", "explain preemptionPolicy: Never", "show a partial-gang deadlock",
              "explain spark-cq = batch-budget", "say why tenants can't make classes"]
    for i, s in enumerate(checks):
        b = ap(t, t0 + .4 + i * .3)
        check(ctx, 1095, 210 + i * 62, GREEN, b); text(ctx, 1140, 232 + i * 62, s, 25, TXT, b)
    b = ap(t, t1)
    box(ctx, 120, 610, 1680, 220, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 170, 690, "NEXT", 26, MACC, b, bold=True)
    text(ctx, 170, 755, "Chapter 08 · Kubernetes networking deep dive", 52, TXT, b, bold=True)
    text(ctx, 170, 805, "CNI, Cilium VXLAN & eBPF, NetworkPolicy, secondary RDMA networks", 26, MUT, b)

DRAW = dict(title=sc_title, idea=sc_idea, hld=sc_hld, ladder=sc_ladder, gang=sc_gang, labintro=sc_labintro, end=sc_end)
SECTION = dict(title="Intro", idea="The big idea", hld="Three gates", ladder="Priority ladder", gang="One gang job", labintro="Lab",
               t1="Lab · Task 1", t2="Lab · Task 2", t3="Lab · Task 3", t4="Lab · Task 4", t5="Lab · Task 5", t6="Lab · Task 6", end="Wrap-up")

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
