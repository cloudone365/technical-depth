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

# ---------- scene drawings · Chapter 03 ----------
HEADER = "02-Kubernetes · Chapter 03 · kube-apiserver Internals"
ORANGE = (0.85, 0.45, 0.05)
LGRAY = (0.75, 0.78, 0.82)

def chip(ctx, x, y, s, col, a=1.0, size=20, h=40):
    font(ctx, size, bold=True); w = tw(ctx, s) + 28
    box(ctx, x, y, w, h, col, a, fa=.22, stroke=col, r=h / 2)
    text(ctx, x + 14, y + h / 2 + size * .36, s, size, TXT, a, bold=True)
    return w

def sc_title(ctx, t, c):
    a = ap(t, .2, .8)
    text(ctx, 140, 300, "02-KUBERNETES  ·  PART I  ·  CONTROL PLANE & THE NESTED LAB", 24, GREEN, a, bold=True)
    text(ctx, 140, 400, "Chapter 03", 92, TXT, a, bold=True)
    text(ctx, 140, 480, "kube-apiserver Internals", 52, TXT, ap(t, .5, .8))
    text(ctx, 140, 545, "AuthN, RBAC, admission (CEL), API Priority & Fairness, audit", 52, MUT, ap(t, .7, .8))
    chips = [("90 min", BLUE), ("Risk: low (nothing restarts)", TEAL),
             ("Clusters: dev-lab · dev-llms · spark-root", PURP), ("dgx-spark-1 · root + 2 vClusters", GREEN)]
    x = 140
    for i, (s, col) in enumerate(chips):
        b = ap(t, 1.0 + i * .2)
        font(ctx, 24, bold=True); w = tw(ctx, s) + 40
        box(ctx, x, 610, w, 52, col, b, fa=.22, stroke=col, r=26)
        text(ctx, x + 20, 645, s, 24, TXT, b, bold=True); x += w + 18
    t1 = c[1][0]
    hops = [("request", GRAY), ("AuthN", RED), ("APF", BLUE), ("AuthZ", RED), ("admission", RED), ("storage", AMBER), ("audit", ORANGE)]
    x0, y0, bw = 140, 760, 200
    for i, (s, col) in enumerate(hops):
        b = ap(t, t1 + .3 + i * .45)
        node(ctx, x0 + i * 240, y0, bw, 70, col, s, a=b)
        if i: arrow(ctx, [(x0 + i * 240 - 38, y0 + 35), (x0 + i * 240 - 4, y0 + 35)], MUT, b, t, t1 + .3 + i * .45, flow=False)

def sc_idea(ctx, t, c):
    cu = [x[0] for x in c]
    b = ap(t, cu[0] + .2)
    text(ctx, 110, 170, "Every guardrail between tenants lives in a request pipeline", 34, TXT, b, bold=True)
    b = ap(t, cu[1])
    box(ctx, 80, 210, 1760, 300, (0.10, 0.09, 0.06), b, stroke=AMBER)
    text(ctx, 120, 262, "Analogy · airport security", 30, TXT, b, bold=True)
    st = [("passport check", "AuthN", RED), ("the queue", "APF", BLUE), ("boarding-pass gate", "AuthZ · RBAC", RED),
          ("baggage screening", "admission", RED), ("the plane", "storage", AMBER)]
    for i, (a_, b_, col) in enumerate(st):
        k = ap(t, cu[1] + .5 + i * .7); x = 120 + i * 340
        box(ctx, x, 300, 300, 170, PANEL, k, stroke=col, lw=2)
        text(ctx, x + 150, 370, a_, 28, TXT, k, bold=True, align="c")
        text(ctx, x + 150, 425, b_, 24, col if col != RED else (1, .45, .42), k, mono=True, bold=True, align="c")
        if i: arrow(ctx, [(x - 36, 385), (x - 4, 385)], MUT, k, t, cu[1] + .5 + i * .7, flow=False)
    # three API servers, a tenant crosses two
    b = ap(t, cu[2])
    box(ctx, 80, 540, 1760, 340, PANEL, b, stroke=LINE)
    text(ctx, 120, 592, "3 API servers · a tenant request crosses 2", 30, TXT, b, bold=True)
    node(ctx, 120, 650, 220, 90, GRAY, "alice", "team-alpha", a=ap(t, cu[2] + .3))
    node(ctx, 460, 650, 380, 90, GRAY, "dev-lab API", "pipeline 1", a=ap(t, cu[2] + .6))
    arrow(ctx, [(340, 695), (460, 695)], LGRAY, 1, t, cu[2] + .8)
    node(ctx, 960, 650, 380, 90, BLUE, "root API", "pipeline 2 · caller = syncer", a=ap(t, cu[2] + 1.4))
    arrow(ctx, [(840, 695), (960, 695)], LGRAY, 1, t, cu[2] + 1.6, "syncer", (900, 670))
    node(ctx, 1440, 650, 360, 90, GRAY, "dev-llms API", "not on this path", a=ap(t, cu[2] + 2.0) * .5)
    k = ap(t, cu[3])
    for i, s in enumerate(["which server rejects it", "with which error", "which log records it"]):
        kk = ap(t, cu[3] + .3 + i * .6)
        check(ctx, 130 + i * 560, 790, GREEN, kk); text(ctx, 175 + i * 560, 812, s, 28, TXT, kk, bold=True)

PIPE = [("request", ":6443 root · :443 vCluster", GRAY, None, None),
        ("AuthN", "x509 · SA token · OIDC", RED, "Who are you?", "401 Unauthorized"),
        ("APF", "FlowSchema by user / group / SA", BLUE, "Capacity for this caller?", "429 Too Many Requests"),
        ("AuthZ", "Node · RBAC", RED, "May who do verb on resource?", "403 forbidden"),
        ("Mutating", "LimitRanger · SA · webhooks", RED, "Fill in fields", None),
        ("Validating", "PodSecurity · CEL · ResourceQuota", RED, "Is the object acceptable?", "422 / 403 denied"),
        ("storage", "root: etcd · vCluster: SQLite", AMBER, "Store it", None)]

def sc_pipe(ctx, t, c):
    cue = [0, 1, 2, 3, 4, 4, 5]
    for i, (n, sub, col, q, fail) in enumerate(PIPE):
        t0 = c[cue[i]][0] + (0.8 if i == 5 else 0) + .2
        b = ap(t, t0); x = 60 + i * 262
        if q: para(ctx, x + 115, 215, q, 220, 22, MUT, b, align="c")
        node(ctx, x, 290, 230, 100, col, n, a=b)
        para(ctx, x + 115, 430, sub, 225, 19, TXT, b * .9, mono=True, align="c")
        if i: arrow(ctx, [(x - 32, 340), (x - 2, 340)], MUT, b, t, t0, flow=False)
        if fail:
            arrow(ctx, [(x + 115, 500), (x + 115, 590)], RED, b, t, t0 + .5, flow=False)
            k = ap(t, t0 + .8)
            box(ctx, x + 5, 600, 220, 70, (0.25, 0.07, 0.07), k, stroke=RED, r=12)
            para(ctx, x + 115, 628, fail, 200, 21, TXT, k, bold=True, align="c")
    # audit
    b = ap(t, c[5][0] + 1.2)
    box(ctx, 60, 740, 1800, 120, (0.20, 0.11, 0.02), b, stroke=ORANGE)
    text(ctx, 100, 790, "audit log", 28, ORANGE, b, bold=True)
    text(ctx, 100, 832, "RequestReceived (omitted by the lab policy) · ResponseComplete after storage", 24, TXT, b)
    arrow(ctx, [(1747, 472), (1747, 740)], ORANGE, b, t, c[5][0] + 1.4, flow=False, dash=[8, 6])

def stagebox(ctx, x, y, w, h, title, chips_, col, a, t, t0):
    group(ctx, x, y, w, h, title, a, col=col)
    cx, cy = x + 20, y + 52
    for i, s in enumerate(chips_):
        k = ap(t, t0 + .3 + i * .35)
        font(ctx, 20, bold=True); cw_ = tw(ctx, s) + 28
        if cx + cw_ > x + w - 16: cx = x + 20; cy += 56
        cx += chip(ctx, cx, cy, s, col, k) + 12

def sc_twice(ctx, t, c):
    cu = [x[0] for x in c]
    b = ap(t, cu[0] + .2)
    node(ctx, 60, 190, 230, 100, GRAY, "alice", "kubectl · cert", a=b)
    stagebox(ctx, 330, 145, 1130, 190, "dev-lab pipeline · 192.168.0.111:443", ["AuthN: dev-lab CA", "APF spark-tenants", "RBAC spark-tenant-developer",
             "PSA restricted", "CEL spark-* policies", "quota tenant-budget"], RED, ap(t, cu[1]), t, cu[1])
    arrow(ctx, [(290, 240), (330, 240)], LGRAY, 1, t, cu[1] + .2, flow=False)
    cyl(ctx, 1520, 160, 320, 150, AMBER, "dev-lab SQLite", "201 Created (Pending)", a=ap(t, cu[2]))
    arrow(ctx, [(1460, 240), (1520, 240)], AMBER, 1, t, cu[2] + .2, flow=False)
    node(ctx, 60, 490, 230, 100, BLUE, "syncer", "SA vc-dev-lab", a=ap(t, cu[2] + 1.2))
    arrow(ctx, [(1680, 310), (1680, 395), (175, 395), (175, 490)], LGRAY, 1, t, cu[2] + 1.4, "watch: new pod → create host copy", (930, 395))
    stagebox(ctx, 330, 445, 1130, 190, "root pipeline · 192.168.0.100:6443", ["AuthN: syncer SA token", "APF spark-vcluster-syncers", "RBAC: the chart's Role",
             "LimitRange vcluster-defaults", "PSA baseline", "quota vcluster-budget"], BLUE, ap(t, cu[3]), t, cu[3])
    arrow(ctx, [(290, 540), (330, 540)], LGRAY, 1, t, cu[3] + .2, flow=False)
    cyl(ctx, 1520, 460, 320, 150, AMBER, "root etcd", "…-x-tenant-alpha-x-dev-lab", a=ap(t, cu[3] + 2.2))
    arrow(ctx, [(1460, 540), (1520, 540)], AMBER, 1, t, cu[3] + 2.3, flow=False)
    k = ap(t, cu[4])
    box(ctx, 60, 690, 1780, 170, (0.20, 0.07, 0.07), k, stroke=RED, lw=3)
    text(ctx, 100, 745, "Root refuses the synced pod?", 30, TXT, k, bold=True)
    text(ctx, 100, 795, "no kubectl error for Alice: her request already succeeded in dev-lab", 25, TXT, k)
    text(ctx, 100, 835, "the pod stays Pending · a sync error event appears on it inside dev-lab", 25, AMBER, k)

IDS = [("kubernetes-admin", "root", "kubeadm CA client cert", "everything on the root", 1),
       ("llm-serving/ci-deployer", "root", "ServiceAccount token", "edit in llm-serving only", 1),
       ("vc-dev-lab · vc-dev-llms syncers", "root", "SA token in the vCluster's pod", "a Role in its own vc-* namespace", 1),
       ("vCluster admin", "dev-lab · dev-llms", "cert from that vCluster's own CA", "everything in that vCluster", 2),
       ("alice", "dev-lab", "cert via dev-lab's CSR API · O=team-alpha", "spark-tenant-developer in tenant-alpha", 2),
       ("bob", "dev-lab", "cert · O=team-beta", "the same in tenant-beta", 2)]

def sc_ids(ctx, t, c):
    hx = [110, 600, 830, 1330]
    b = ap(t, c[0][0] + .3)
    for x, h in zip(hx, ["identity", "cluster", "authenticates with", "can do"]): text(ctx, x, 160, h, 22, MUT, b, mono=True)
    seen = {}
    for i, (idn, cl, au, can, cue) in enumerate(IDS):
        j = seen.get(cue, 0); seen[cue] = j + 1
        k = ap(t, c[cue][0] + .3 + j * .8); y = 185 + i * 98
        col = BLUE if cl == "root" else GRAY
        box(ctx, 90, y, 1760, 84, PANEL, k, stroke=col)
        text(ctx, 110, y + 52, idn, 24, TXT, k, bold=True, mono=(i != 3))
        text(ctx, 600, y + 52, cl, 22, MACC if cl == "root" else TXT, k, bold=True)
        para(ctx, 830, y + 36 if len(au) > 34 else y + 52, au, 470, 21, TXT, k)
        para(ctx, 1330, y + 52, can, 510, 21, GREEN, k)
    k = ap(t, c[3][0])
    box(ctx, 90, 785, 1760, 90, (0.12, 0.2, 0.0), k, stroke=GREEN, r=12)
    text(ctx, 970, 840, "one CA per vCluster → alice means nothing to the root or to dev-llms", 28, TXT, k, bold=True, align="c")

CEL = [("spark-no-latest-tag", "image needs a tag or digest, and not :latest", "reproducible rollbacks · no re-pull of a 10 GB NGC image", 1),
       ("spark-gpu-slice-limits", "nvidia.com/gpu ≤ 1 per container", "each vCluster has 2 slices in total", 1),
       ("spark-no-nvidia-env-bypass", "no NVIDIA_VISIBLE_DEVICES, NVIDIA_DRIVER_CAPABILITIES or CUDA_VISIBLE_DEVICES in env",
        "that env would grant a GPU outside every quota", 2),
       ("spark-serving-needs-readiness", "Deployments / StatefulSets need a readinessProbe", "a vLLM pod takes minutes to load its weights", 2)]

def sc_cel(ctx, t, c):
    b = ap(t, c[0][0] + .2)
    text(ctx, 110, 165, "ValidatingAdmissionPolicy · CEL inside the API server · no webhook to keep alive", 30, TXT, b, bold=True)
    seen = {}
    for i, (n, rule, why, cue) in enumerate(CEL):
        j = seen.get(cue, 0); seen[cue] = j + 1
        k = ap(t, c[cue][0] + .3 + j * 2.2); x = 90 + (i % 2) * 885; y = 205 + (i // 2) * 290
        box(ctx, x, y + (1 - k) * 14, 855, 265, PANEL, k, stroke=RED)
        text(ctx, x + 30, y + 52, n, 26, (1, .45, .42), k, bold=True, mono=True)
        nl = para(ctx, x + 30, y + 105, rule, 800, 26, TXT, k, bold=True)
        para(ctx, x + 30, y + 120 + nl * 35, why, 800, 23, MUT, k)
    k = ap(t, c[3][0])
    box(ctx, 90, 795, 1740, 80, (0.06, 0.12, 0.2), k, stroke=BLUE, r=12)
    bx = 120
    text(ctx, bx, 845, "the same 4 policies:", 26, TXT, k, bold=True)
    bx += 290
    for i, s in enumerate(["dev-lab", "dev-llms", "root · llm-serving", "root · batch"]):
        kk = ap(t, c[3][0] + .4 + i * .4)
        bx += chip(ctx, bx, 815, s, BLUE if s.startswith("root") else GRAY, kk, 22, 44) + 16

def lane_panel(ctx, t, x, y, w, h, title, sub, nq, flows, a, t0, fair):
    box(ctx, x, y, w, h, PANEL, a, stroke=LINE)
    text(ctx, x + 30, y + 52, title, 30, TXT, a, bold=True)
    para(ctx, x + 30, y + 92, sub, w - 60, 21, MUT, a, mono=True)
    qx0, qy, qw, qh = x + 40, y + 200, (w - 80) / nq, 260
    for q in range(nq):
        box(ctx, qx0 + q * qw + 3, qy, qw - 6, qh, (0.03, 0.04, 0.055), a, stroke=LINE, r=6)
    for (name, col, queues, rate) in flows:
        k = ap(t, t0 + .4)
        for q in queues:
            fill = min(.9 if rate > .2 else .22, max(0, (t - t0 - .4) * rate)) * qh
            if fill > 0:
                box(ctx, qx0 + q * qw + 7, qy + qh - 4 - fill, qw - 14, fill, col, k, r=4)
    lx = x + 40
    for (name, col, queues, rate) in flows:
        k = ap(t, t0 + .4)
        square(ctx, lx, qy + qh + 30, col, 24, k); lx += 34
        lx += text(ctx, lx, qy + qh + 50, name, 22, TXT, k) + 30
    k = ap(t, t0 + 1.5)
    box(ctx, x + 30, y + h - 90, w - 60, 64, (0.12, 0.2, 0.0), k, stroke=GREEN, r=10)
    text(ctx, x + w / 2, y + h - 48, fair, 24, TXT, k, bold=True, align="c")

def sc_apf(ctx, t, c):
    b = ap(t, c[0][0] + .2)
    lane_panel(ctx, t, 80, 130, 860, 760, "dev-lab · spark-tenants", "10 shares · 16 queues · hand size 4 · FlowSchema ByUser, precedence 900", 16,
               [("alice (32 loops)", AMBER, [1, 5, 9, 13], .35), ("bob", GREEN, [3], .05)], b if t < c[1][0] else 1, c[1][0], "fair per user: Alice can't starve Bob")
    lane_panel(ctx, t, 980, 130, 860, 760, "root · spark-vcluster-syncers", "30 shares · 8 queues · lendable 50 % · FlowSchema ByNamespace, precedence 800", 8,
               [("vc-dev-lab", GRAY, [2], .12), ("vc-dev-llms", TEAL, [5], .08)], b if t < c[2][0] else 1, c[2][0], "fair per vCluster · kubelet + GPU Operator untouched")

TASKS = [("1", "Audit + encryption", "spark+mac"), ("2", "Apply guardrails", "mac"), ("3", "Real users", "mac"), ("4", "Probe RBAC", "mac"),
         ("5", "CEL dry runs", "mac"), ("6", "APF under load", "mac"), ("7", "Audit log", "mac+spark")]
LAB_TITLE = "Lab · the request pipeline, hands on"
LAB_SUB = "low risk: audit + encryption were set at kubeadm init, nothing restarts"

SA_ = "system:serviceaccount:vc-dev-lab:vc-dev-lab"
TERMS = {
 "t1": dict(title="Task 1 · Prove audit logging and Secret encryption", where="spark", path="~", items=[
   (0, "cmd", "sudo grep -E 'audit-|encryption-provider' /etc/kubernetes/manifests/kube-apiserver.yaml"),
   (0, "out", ["    - --audit-log-maxbackup=5", "    - --audit-log-maxsize=100", "    - --audit-log-path=/var/log/kubernetes/audit/audit.log",
               "    - --audit-policy-file=…", "    - --encryption-provider-config=/etc/kubernetes/encryption/config.yaml"]),
   (1, "cmd", "kubectl --context spark-root -n default create secret generic enc-test --from-literal=password=hunter2"),
   (1, "out", ["secret/enc-test created"]),
   (1, "cmd", "sudo ETCDCTL_API=3 etcdctl --endpoints=https://127.0.0.1:2379 --cacert=/etc/kubernetes/pki/etcd/ca.crt --cert=/etc/kubernetes/pki/etcd/healthcheck-client.crt --key=/etc/kubernetes/pki/etcd/healthcheck-client.key get /registry/secrets/default/enc-test --print-value-only | head -c 48 | od -c | head -3"),
   (1, "out", ["0000000   k   8   s   :   e   n   c   :   a   e   s   c   b   c   :   v", "0000020   1   :   k   e   y   1   :   …   (ciphertext)",
               "# hunter2 appears nowhere"]),
   (2, "where", ("mac", "any folder")),
   (2, "cmd", "kubectl --context spark-root get secrets -A -o json | kubectl --context spark-root replace -f - >/dev/null && echo re-encrypted"),
   (2, "out", ["re-encrypted"])],
   side=[("grep 'audit-|encryption-provider'", "the flags kubeadm put on the root API server", 0), ("create secret … enc-test", "one root Secret, password hunter2", 1),
         ("etcdctl get … | od -c", "raw value: k8s:enc:aescbc:v1:key1: then ciphertext", 2),
         ("get secrets -A | replace -f -", "rewrite every Secret with the current key", 3)]),
 "t2": dict(title="Task 2 · Apply tenancy, admission and APF", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "for d in 00-platform 10-tenancy 15-admission 16-apf; do kubectl --context dev-lab apply -k manifests/dev-lab/$d; done"),
   (0, "out", ["namespace/tenant-alpha created", "…", "validatingadmissionpolicy.admissionregistration.k8s.io/spark-no-latest-tag created", "…",
               "flowschema.flowcontrol.apiserver.k8s.io/spark-tenants created"]),
   (1, "cmd", "for d in 00-platform 10-tenancy 15-admission; do kubectl --context dev-llms apply -k manifests/dev-llms/$d; done"),
   (1, "out", ["namespace/llm-sandbox created", "…"]),
   (1, "cmd", "for d in 00-platform 10-tenancy 15-admission; do kubectl --context spark-root apply -k manifests/root-llms/$d; done"),
   (1, "out", ["namespace/llm-serving created", "namespace/batch created", "…"]),
   (1, "cmd", "kubectl --context spark-root apply -k manifests/root/16-apf"),
   (1, "out", ["prioritylevelconfiguration.flowcontrol.apiserver.k8s.io/spark-vcluster-syncers created",
               "flowschema.flowcontrol.apiserver.k8s.io/spark-vcluster-syncers created"]),
   (2, "cmd", "kubectl --context dev-lab get validatingadmissionpolicies"),
   (2, "out", ["NAME                            …   AGE", "spark-gpu-slice-limits          …   …", "spark-no-latest-tag             …   …",
               "spark-no-nvidia-env-bypass      …   …", "spark-serving-needs-readiness   …   …"])],
   side=[("dev-lab/{00,10,15,16}", "namespaces, quotas, RBAC, 4 CEL policies, the tenant lane", 0),
         ("dev-llms/{00,10,15}", "llm-sandbox, sandbox-budget, the same 4 policies", 1),
         ("root-llms/{00,10,15}", "llm-serving, batch, ingress, budgets, ci-deployer", 2),
         ("root/16-apf", "the spark-vcluster-syncers lane", 3), ("get validatingadmissionpolicies", "four spark-* policies; re-apply says unchanged", 4)]),
 "t3": dict(title="Task 3 · Create real users (in dev-lab)", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "scripts/make-user.sh alice team-alpha          # signed by dev-lab's CA"),
   (0, "out", ["[PASS] …/.cache/alice.kubeconfig  (CN=alice, O=team-alpha, cluster dev-lab, valid 7 days)"]),
   (0, "cmd", "scripts/make-user.sh bob   team-beta"),
   (0, "out", ["[PASS] …/.cache/bob.kubeconfig  (CN=bob, O=team-beta, cluster dev-lab, valid 7 days)"]),
   (1, "cmd", "export ALICE=$PWD/.cache/alice.kubeconfig"),
   (1, "cmd", "KUBECONFIG=$ALICE kubectl auth whoami"),
   (1, "out", ["ATTRIBUTE   VALUE", "Username    alice", "Groups      [team-alpha system:authenticated]"]),
   (2, "cmd", "KUBECONFIG=$ALICE kubectl --server https://192.168.0.100:6443 --insecure-skip-tls-verify get ns"),
   (2, "out", ["error: You must be logged in to the server (Unauthorized)", "# 401, not 403: the root doesn't trust dev-lab's CA"])],
   side=[("make-user.sh alice team-alpha", "ed25519 key + CSR → dev-lab's CSR API → kubeconfig", 0),
         ("auth whoami", "user and groups, read from the certificate", 3),
         ("--server https://…100:6443", "the root: Unauthorized, Alice isn't a user there", 4)]),
 "t4": dict(title="Task 4 · Probe RBAC before users hit it", where="mac", path="any folder", items=[
   (0, "cmd", "kubectl --context dev-lab auth can-i --list -n tenant-alpha --as=alice --as-group=team-alpha | head -20"),
   (0, "out", ["Resources   Non-Resource URLs   Resource Names   Verbs", "…"]),
   (0, "cmd", "for v in \"create pods -n tenant-alpha\" \"create pods -n tenant-beta\" \"update resourcequota -n tenant-alpha\" \"watch secrets -n tenant-alpha\" \"list nodes\"; do printf '%-40s %s\\n' \"$v\" \"$(kubectl --context dev-lab auth can-i $v --as=alice --as-group=team-alpha)\"; done"),
   (0, "out", ["create pods -n tenant-alpha              yes", "create pods -n tenant-beta               no", "update resourcequota -n tenant-alpha     no",
               "watch secrets -n tenant-alpha            no", "list nodes                               yes"]),
   (1, "where", ("mac", "02-Kubernetes/lab")),
   (1, "cmd", "KUBECONFIG=$ALICE kubectl -n tenant-beta get pods"),
   (1, "out", ["Error from server (Forbidden): pods is forbidden: User \"alice\" cannot list resource \"pods\" in API group \"\" in the namespace \"tenant-beta\""]),
   (2, "where", ("mac", "any folder")),
   (2, "cmd", "kubectl --context spark-root auth can-i --list -n vc-dev-lab --as=" + SA_ + " | head"),
   (2, "out", ["Resources   Non-Resource URLs   Resource Names   Verbs", "…"]),
   (2, "cmd", "kubectl --context spark-root auth can-i create pods -n vc-dev-llms --as=" + SA_),
   (2, "out", ["no"]),
   (2, "cmd", "kubectl --context spark-root auth can-i create pods -n llm-serving --as=" + SA_),
   (2, "out", ["no"])],
   side=[("auth can-i --list", "everything Alice may do in tenant-alpha", 0), ("auth can-i … × 5", "yes · no · no · no · yes", 1),
         ("as Alice -n tenant-beta", "403 Forbidden: RBAC says no", 2), ("--as=…:vc-dev-lab:vc-dev-lab", "the syncer: its own vc-dev-lab only", 3)]),
 "t5": dict(title="Task 5 · Exercise the admission policies", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "scripts/verify.sh admission"),
   (0, "out", ["── admission (server-side dry-run inside each vCluster, nothing is created)",
               "[PASS] allowed allow-digest-image (dev-lab)", "[PASS] allowed allow-gpu-one-slice (dev-lab)",
               "[PASS] allowed allow-serving-with-readiness (spark-root)", "[PASS] denied  deny-gpu-two-slices (dev-lab)",
               "[PASS] denied  deny-latest-tag (dev-lab)", "[PASS] denied  deny-nvidia-env-bypass (dev-lab)",
               "[PASS] denied  deny-over-limitrange (dev-lab)", "[PASS] denied  deny-over-quota-memory (dev-lab)",
               "[PASS] denied  deny-privileged-in-tenant (dev-lab)", "[PASS] denied  deny-sandbox-without-readiness (dev-llms)",
               "[PASS] denied  deny-serving-without-readiness (spark-root)", "[PASS] denied  deny-untagged-image (dev-lab)"]),
   (1, "cmd", "kubectl --context dev-lab create --dry-run=server -f tests/policy/deny-gpu-two-slices.yaml"),
   (1, "out", ["The pods \"pt-deny-gpu-two-slices\" is invalid: : ValidatingAdmissionPolicy 'spark-gpu-slice-limits'",
               "with binding 'spark-gpu-slice-limits' denied request: tenant containers may request at most 1 nvidia.com/gpu time-slice"])],
   side=[("verify.sh admission", "12 fixtures, each names its cluster and expected result", 0),
         ("--dry-run=server", "authn → RBAC → PSA → CEL → quota, then thrown away", 1),
         ("deny-gpu-two-slices", "the denial names the policy, binding and reason", 1)]),
 "t6": dict(title="Task 6 · API Priority & Fairness under load", where="mac", path="02-Kubernetes/lab", items=[
   (0, "out", ["# terminal A — Alice misbehaves"]),
   (0, "cmd", "export ALICE=$PWD/.cache/alice.kubeconfig"),
   (0, "cmd", "touch .cache/flood"),
   (0, "cmd", "for i in $(seq 32); do (while [ -e .cache/flood ]; do KUBECONFIG=$ALICE kubectl -n tenant-alpha get pods -o name >/dev/null 2>&1; done &) ; done"),
   (1, "out", ["# terminal B — dev-lab's API server"]),
   (1, "cmd", "while true; do kubectl --context dev-lab get --raw /metrics | grep -E 'apiserver_flowcontrol_(current_inqueue_requests|rejected_requests_total|current_executing_requests)\\{.*spark-tenants'; sleep 2; done"),
   (1, "out", ["apiserver_flowcontrol_current_executing_requests{…priority_level=\"spark-tenants\"} …",
               "apiserver_flowcontrol_current_inqueue_requests{…priority_level=\"spark-tenants\"} …    # climbs",
               "apiserver_flowcontrol_rejected_requests_total{…priority_level=\"spark-tenants\"…} …   # may count 429s"]),
   (2, "out", ["# terminal C — Bob, and the root"]),
   (2, "cmd", "time KUBECONFIG=.cache/bob.kubeconfig kubectl -n tenant-beta get pods"),
   (2, "out", ["…", "real    0m0.1…s      # about 100 ms"]),
   (2, "cmd", "time kubectl --context spark-root get nodes"),
   (2, "out", ["dgx-spark-1   Ready   control-plane   …", "real    …            # as fast as before"]),
   (3, "cmd", "rm .cache/flood"),
   (3, "cmd", "pgrep -fc \"kubectl -n tenant-alpha get pods\""),
   (3, "out", ["0"])],
   side=[("for i in $(seq 32) …", "32 LIST loops as Alice while .cache/flood exists", 2), ("get --raw /metrics | grep", "dev-lab's spark-tenants lane fills up", 3),
         ("time … bob", "Bob stays fast: his own queues", 4), ("time … spark-root", "the root barely notices", 5),
         ("rm .cache/flood", "each loop ends after its current request", 6)]),
 "t7": dict(title="Task 7 · Query the audit log", where="mac", path="02-Kubernetes/lab", items=[
   (0, "cmd", "KUBECONFIG=$ALICE kubectl -n tenant-alpha run audit-demo --image=registry.k8s.io/pause:3.10 --overrides='{\"spec\":{\"securityContext\":{\"runAsNonRoot\":true,\"runAsUser\":65532,…}}}'"),
   (0, "out", ["pod/audit-demo created"]),
   (0, "where", ("spark", "~")),
   (0, "cmd", "sudo jq -c 'select(.objectRef.namespace==\"vc-dev-lab\" and .objectRef.resource==\"pods\" and .verb==\"create\") | {t:.requestReceivedTimestamp, user:.user.username, name:.objectRef.name, code:.responseStatus.code}' /var/log/kubernetes/audit/audit.log | tail -3"),
   (1, "out", ["{\"t\":\"2026-…\",\"user\":\"system:serviceaccount:vc-dev-lab:vc-dev-lab\",\"name\":\"audit-demo-x-tenant-alpha-x-dev-lab\",\"code\":201}",
               "# the syncer created it at the root, never alice"])],
   side=[("run audit-demo (as Alice)", "a pause pod with restricted-PSA settings", 0), ("sudo jq … audit.log", "the root's last pod creates in vc-dev-lab", 1),
         ("\"user\"", "the syncer's ServiceAccount, code 201", 1)]),
}

def sc_end(ctx, t, c):
    t0, t1 = c[0][0], c[1][0]
    text(ctx, 120, 180, "If something's off", 36, AMBER, ap(t, t0), bold=True)
    items = [("401 Unauthorized", "wrong CA, or the 7-day cert expired → make-user.sh again"),
             ("403 … cannot list resource", "RBAC: right namespace, right cluster, right group in the cert"),
             ("Pending, no scheduler events", "root admission refused the synced pod → events in the vCluster")]
    for i, (h, d) in enumerate(items):
        b = ap(t, t0 + .4 + i * 3.3)
        box(ctx, 120, 205 + i * 128, 900, 112, PANEL, b, stroke=AMBER)
        text(ctx, 150, 250 + i * 128, h, 27, TXT, b, bold=True)
        text(ctx, 150, 290 + i * 128, d, 22, MUT, b)
    text(ctx, 1090, 180, "You can now…", 36, GREEN, ap(t, t0 + .2), bold=True)
    checks = ["predict the stage and server from an error", "make a user whose group is in its cert", "prove a CEL policy with a dry run",
              "watch APF protect one user from another", "find a tenant pod in the root audit log"]
    for i, s in enumerate(checks):
        b = ap(t, t0 + .4 + i * .3)
        check(ctx, 1095, 210 + i * 62, GREEN, b); text(ctx, 1140, 232 + i * 62, s, 25, TXT, b)
    b = ap(t, t1)
    box(ctx, 120, 610, 1680, 220, (0.06, 0.12, 0.2), b, stroke=BLUE, lw=3)
    text(ctx, 170, 690, "NEXT", 26, MACC, b, bold=True)
    text(ctx, 170, 755, "Chapter 04 · Nested clusters with vCluster", 52, TXT, b, bold=True)
    text(ctx, 170, 805, "how dev-lab and dev-llms run as pods inside the root", 26, MUT, b)

DRAW = dict(title=sc_title, idea=sc_idea, pipe=sc_pipe, twice=sc_twice, ids=sc_ids, cel=sc_cel, apf=sc_apf, labintro=sc_labintro, end=sc_end)
SECTION = dict(title="Intro", idea="The big idea", pipe="Request pipeline", twice="Two pipelines", ids="Identities", cel="Admission (CEL)",
               apf="Priority & Fairness", labintro="Lab", t1="Lab · Task 1", t2="Lab · Task 2", t3="Lab · Task 3", t4="Lab · Task 4",
               t5="Lab · Task 5", t6="Lab · Task 6", t7="Lab · Task 7", end="Wrap-up")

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
