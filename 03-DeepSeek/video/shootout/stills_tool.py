import sys, render as r, cairocffi as cairo
scenes, tot = r.timeline()
for arg in sys.argv[1:]:
    sid, frac = arg.split(":"); frac = float(frac)
    sc = next(s for s in scenes if s["id"] == sid)
    t = sc["dur"] * frac if frac < 1 else sc["dur"] - 1.2
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, r.W, r.H); ctx = cairo.Context(surf)
    r.frame(ctx, sc, t, tot); surf.write_to_png(f"stills/{sid}_{frac}.png"); print(sid, round(t,1), "/", round(sc["dur"],1))
