"""«Pasión de Brownies»: el sketch Los brownies como frutinovela. Mismas voces y guion que sketch_render.py.
Guata es una sandía, Fideo un plátano y Zanca una piña de la que solo se ven las canillas.
La escena se dibuja una vez a 2x y la cámara recorta: hasta zoom 2 no pierde nitidez.
Uso: python3 frutinovela_render.py [salida.mp4] | --still SEGUNDO salida.png
"""
import sys, os, math, subprocess, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import sketch_render as sk
from sketch_render import Pen, ellipse, rect, mix, smooth, ramp, talk, line_at, W, H, S, HERE, SFX, FD

FPS = 24                                                                # cámara a 24; los dibujos siguen a 12
INK, GOLD, CREAM = "#2a1420", "#f4c65a", "#fff3d6"
font = lambda name, size: ImageFont.truetype(os.path.join(FD, name), size)
FSUB, FTAG, FTAG2 = font("Chewy-Regular.ttf", 62), font("Chewy-Regular.ttf", 74), font("PatrickHand-Regular.ttf", 48)

# ---------- tiempos: mismas voces, pausas de telenovela ----------
GAPS = [3.4, .5, 1.9, .5, 1.3, .6, 1.2, 2.3, .5, 1.3, 3.4]
DUR = [b - a for a, b in zip(sk.T0, sk.T1)]
T0, T1, t = [], [], 0.0
for g, d in zip(GAPS, DUR): t += g; T0.append(t); t += d; T1.append(t)
sk.T0, sk.T1 = T0, T1                                                   # talk(), line_at() y fideo_pos() leen estos
CARD0, CARD = T1[9] + .5, 2.5
END0 = T1[10] + .7; TOTAL = END0 + 3.2
CRASH = [T1[6] + .25 + .65 * k for k in range(3)]                       # tres zooms bruscos tras «La bandeja»
assert CARD0 + CARD < T0[10] and CRASH[2] + .65 < T0[7]

SUBS = [(T0[i], T1[i] + .3, i, l[2]) for i, l in enumerate(sk.LINES) if i not in (0, 8)]
def split(i, parts):
    for k, (a, s) in enumerate(parts):
        SUBS.append((T0[i] + a, T0[i] + parts[k + 1][0] if k + 1 < len(parts) else T1[i] + .3, i, s))
split(0, [(0, "Muchachos… los brownies de mi tía."), (3.2, "Dicen que pegan fuerte.")])
split(8, [(0, "Nah, ya pasó media hora y…"), (3.0, "ah, espérate."), (4.4, "Siento algo en las rodillas."), (6.6, "¡Jajaja! ¡Mis rodillas están felices!")])
KNEE = T0[8] + 6.4

# ---------- volumen: relleno + textura + luz + contorno ----------
def solid(p, pts, fill, sid, w=6, tex=None, amp=1.3):
    q = p.wob(list(pts) + [pts[0]], sid, amp)
    p.d.polygon(q, fill=fill)
    if tex: tex()
    xs, ys = [a for a, _ in q], [b for _, b in q]
    x0, y0, x1, y1 = int(min(xs)), int(min(ys)), int(max(xs)) + 1, int(max(ys)) + 1
    m = Image.new("L", (x1 - x0, y1 - y0)); ImageDraw.Draw(m).polygon([(a - x0, b - y0) for a, b in q], fill=255)
    yy, xx = np.mgrid[-1:1:64j, -1:1:64j]
    dark = np.clip((np.hypot(xx + .35, yy + .4) - .7) * .5, 0, .5)
    lite = .5 * np.exp(-((xx + .45) ** 2 / .05 + (yy + .55) ** 2 / .03)) + .14 * np.clip(1 - np.hypot(xx + .4, yy + .4), 0, 1)
    for col, al in (((60, 10, 50, 255), dark), ((255, 250, 225, 255), lite)):
        a = Image.fromarray((al * 255).astype(np.uint8)).resize(m.size, Image.BILINEAR)
        p.img.paste(col, (x0, y0), Image.fromarray((np.asarray(a, np.uint16) * np.asarray(m) // 255).astype(np.uint8)))
    p.d.line(q, fill=INK, width=int(w * S), joint="curve")

def face(p, x, y, r, sid, m, mood, t, lash=False):
    blink = (t * 1.0 + len(sid)) % 3.1 < .13 and mood != "shock"
    big = {"shock": 1.35, "worry": 1.12, "smug": .95}.get(mood, 1)
    for s in (-1, 1):
        ex, ey, ew, eh = x + s * .4 * r, y - .1 * r, .27 * r * big, .31 * r * big
        if blink: p.line([(ex - ew, ey), (ex, ey + .1 * r), (ex + ew, ey)], f"{sid}bl{s}", 5, INK)
        else:
            p.shape(ellipse(ex, ey, ew, eh, 18), "#ffffff", f"{sid}w{s}", 4, INK)
            k = .1 if mood == "shock" else .17
            dy = -.06 * r if mood == "smug" else 0
            for rad, c in ((k, "#5a3214"), (k * .6, "#160a10")):
                p.d.ellipse([(ex - rad * r) * S, (ey + dy - rad * r) * S, (ex + rad * r) * S, (ey + dy + rad * r) * S], fill=c)
            p.d.ellipse([(ex - .1 * r) * S, (ey + dy - .12 * r) * S, (ex - .02 * r) * S, (ey + dy - .04 * r) * S], fill="#ffffff")
            if lash:
                for q in range(3): p.line([(ex + s * (.08 + .09 * q) * r, ey - eh * (1 - .1 * q)), (ex + s * (.13 + .14 * q) * r, ey - eh * 1.28 + .06 * q * r)], f"{sid}l{s}{q}", 4, INK)
        inn, out = {"worry": (-.72, -.48), "shock": (-.8, -.74), "smug": (-.42, -.62), "happy": (-.66, -.56)}.get(mood, (-.6, -.54))
        p.line([(x + s * .16 * r, y + inn * r), (x + s * .42 * r, y + (min(inn, out) - .05) * r), (x + s * .68 * r, y + out * r)], f"{sid}br{s}", 9, INK)
    my = y + .5 * r
    if mood == "shock": m = max(m, .9)
    if mood == "happy":
        p.shape(ellipse(x, my - .12 * r, .42 * r, (.3 + .2 * m) * r, 18, 0, math.pi), "#6b1526", f"{sid}m", 5, INK)
        p.shape(rect(x - .33 * r, my - .11 * r, x + .33 * r, my + .01 * r), "#ffffff", f"{sid}d", 0)
    elif m > .15:
        o = min(m, 1.1)
        p.shape(ellipse(x, my, .3 * r, (.08 + .24 * o) * r, 18), "#6b1526", f"{sid}m", 5, INK)
        p.shape(ellipse(x, my + .13 * o * r, .16 * r, .09 * o * r, 10), "#ef7a86", f"{sid}t", 0)
        if mood != "shock": p.shape(rect(x - .17 * r, my - .24 * o * r, x + .17 * r, my - .13 * o * r), "#ffffff", f"{sid}d", 0)
    else: p.line([(x - .24 * r, my), (x, my + (.08 if mood != "worry" else -.06) * r), (x + .24 * r, my - (.08 if mood == "smug" else 0) * r)], f"{sid}m0", 6, INK)

def melon(p, cx, cy, rx, ry, sid, wob=0):
    def tex():
        for k, lon in enumerate(np.linspace(-1.3, 1.3, 6)):             # rayas como meridianos: siempre dentro de la fruta
            L, R = [], []
            for j, lat in enumerate(np.linspace(-1.45, 1.45, 16)):
                z = .035 if j % 2 else .1
                L.append((cx + rx * math.cos(lat) * math.sin(lon - z), cy + ry * math.sin(lat)))
                R.append((cx + rx * math.cos(lat) * math.sin(lon + z), cy + ry * math.sin(lat)))
            p.shape(L + R[::-1], "#2f7a34", f"{sid}s{k}", 0)
    solid(p, ellipse(cx, cy, rx + wob, ry - wob / 2, 48), "#7cc04b", sid, 7, tex)

def mood_of(who, t):
    i = line_at(t)
    if CRASH[0] <= t < T0[7]: return "shock"
    if who == "guata": return "smug" if i in (3, 9) else "worry" if i in (5, 7) else "calm"
    return "worry" if t > T1[1] + .8 and i < 4 or i in (7, 10) else "calm"

def guata(p, t, t12):
    m = talk("guata", t); cx = 285
    rum = ramp(t, T1[8] + .1, T1[8] + .4) * (1 - ramp(t, T0[9] - .1, T0[9] + .3))
    wob = rum * 16 * math.sin(t12 * 2.3) + 3 * math.sin(t12 * .5)
    solid(p, ellipse(cx, 1492, 325 + wob, 62, 48), "#a9d86a", "gPud", 7)     # barriga desparramada
    for s in (-1, 1): solid(p, ellipse(cx + s * 95, 1530, 58, 24, 20), "#5b2a1c", f"gSh{s}", 5)
    melon(p, cx, 1290, 268, 220, "gBel", wob)
    p.line(ellipse(cx, 1370, 16, 10, 10, 0, math.pi), "gNav", 5, INK)
    for s in (-1, 1):                                                   # saco morado que no cierra
        solid(p, [(cx + s * 28, 1080), (cx + s * 190, 1105), (cx + s * 268, 1290), (cx + s * 225, 1400), (cx + s * 150, 1290)], "#7b2f6e", f"gJk{s}", 6)
        solid(p, ellipse(cx + s * 215, 1395, 34, 30, 16), "#7cc04b", f"gHa{s}", 5)
    p.line(ellipse(cx, 1085, 88, 70, 18, 0, math.pi), "gCh", 9, GOLD)
    bob = 5 * m * ((t12 % 2) * 2 - 1); y = 965 + bob
    melon(p, cx, y, 138, 128, "gHd")
    p.shape([(cx - 14, y - 118), (cx + 2, y - 165), (cx + 26, y - 172), (cx + 14, y - 118)], "#4d7a2e", "gSt", 5, INK)
    face(p, cx, y, 112, "g", m, mood_of("guata", t), t)
    p.shape([(cx - 62, y + 42), (cx - 26, y + 14), (cx, y + 26), (cx + 26, y + 14), (cx + 62, y + 42), (cx + 24, y + 38), (cx, y + 36), (cx - 24, y + 38)], INK, "gMus", 0)

def fideo(p, t, t12):
    m = talk("fideo", t); x, fy = sk.fideo_pos(t); mood = mood_of("fideo", t)
    sway = 9 * math.sin(t * 2) * (fy < 1450)
    for s in (-1, 1):
        p.line([(x + s * 10, fy - 180), (x + s * 22 + sway, fy - 90), (x + s * 16 + 2 * sway, fy)], f"fL{s}", 7, "#6b4a12")
        solid(p, ellipse(x + s * 28 + 2 * sway, fy + 4, 30, 13, 14), "#8b2230", f"fS{s}", 4)
    top, L = fy - 545, 385
    mid = lambda u: x - 34 + 60 * math.sin(math.pi * u) ** 1.0 * .9
    hw = lambda u: 8 + 56 * math.sin(math.pi * min(max(u, 0), 1)) ** .55 * (1 - .38 * u)
    us = np.linspace(0, 1, 26)
    def tex():
        p.line([(mid(u) + hw(u) * .55, top + u * L) for u in us[2:-2]], "fRd", 4, "#d9a520")
        for k, (dx, u) in enumerate([(-.5, .62), (.2, .8), (-.2, .12), (.6, .5)]): p.shape(ellipse(mid(u) + dx * hw(u), top + u * L, 7, 11, 8), "#8a5a1c", f"fSp{k}", 0)
        for k in range(3): p.line([(mid(.66) - 26, top + (.64 + k * .07) * L), (mid(.66) + 22, top + (.65 + k * .07) * L)], f"fRb{k}", 4, "#c08a1a")  # costillas
    up = mood == "shock" or mood == "worry" and m > .1
    for s in (-1, 1):
        sx, sy = mid(.55) + s * hw(.55) * .9, top + .55 * L
        p.line([(sx, sy), (sx + s * 46, sy + (-20 if up else 55)), (sx + s * (22 if up else 38), sy + (-95 if up else 125))], f"fA{s}", 7, "#6b4a12")
    solid(p, [(mid(u) - hw(u), top + u * L) for u in us] + [(mid(u) + hw(u), top + u * L) for u in us[::-1]], "#ffd83d", "fB", 6, tex)
    p.shape(rect(mid(0) - 10, top - 34, mid(0) + 10, top + 6), "#7a5520", "fSt", 5, INK)
    hx, hy = mid(.33), top + .31 * L
    for s in (-1, 1): p.shape(ellipse(hx + s * 24, hy + 8, 19, 17, 12), "#b98a3a", f"fO{s}", 0)      # ojeras
    face(p, hx, hy, 58, "f", m, mood, t)
    by = top + .54 * L
    for s in (-1, 1): p.shape([(hx, by), (hx + s * 30, by - 15), (hx + s * 30, by + 15)], "#8b2230", f"fBw{s}", 4, INK)
    if line_at(t) == 7:                                                 # llanto de telenovela
        for s in (-1, 1):
            for k in range(3):
                u = (t * 1.6 + k / 3) % 1
                p.shape(ellipse(hx + s * (30 + 22 * u), hy + 14 + 130 * u * u, 7, 10, 10), "#8fd4ff", f"fT{s}{k}", 3, "#3b7fb0")

def zanca(p, t, t12):
    m = talk("zanca", t)
    knee = ramp(t, T0[8] + 4.4, KNEE) * (1 - ramp(t, T1[8] + .2, T1[8] + .8)); drunk = ramp(t, T0[10], T0[10] + 1.5)
    for s, x0 in ((-1, 880), (1, 1000)):
        kx = x0 + knee * 16 * math.sin(t12 * 1.9 + s) + drunk * 38 * math.sin(t * 2.2 + s * .4)
        foot = 1500 - (14 * m if s == 1 else 0)
        at = lambda y: kx + (x0 - kx) * min(max((y - 230) / 1070, 0), 1)
        hw = lambda y: 46 + 8 * math.exp(-((y - 235) / 70) ** 2) - 18 * min(max((y - 900) / 400, 0), 1)
        ys = np.linspace(-30, 1330, 24)
        def tex():
            for k, y in enumerate(range(-20, 1300, 58)):                # cáscara de piña
                for d in (-1, 1): p.line([(at(y) - d * hw(y), y), (at(y + 58) + d * hw(y + 58), y + 58)], f"zX{s}{k}{d}", 3, "#b8701c")
                p.shape(ellipse(at(y + 29), y + 29, 5, 7, 8), "#7a4a14", f"zE{s}{k}", 0)
        solid(p, [(at(y) - hw(y), y) for y in ys] + [(at(y) + hw(y), y) for y in ys[::-1]], "#f2a93b", f"zL{s}", 6, tex)
        solid(p, rect(x0 - 33, 1310, x0 + 33, foot - 25), "#f4f1e8", f"zK{s}", 5)
        for k in range(5): p.shape([(x0 - 40 + k * 16, 1322), (x0 - 40 + k * 20 - 6, 1270 - (k % 2) * 16), (x0 - 24 + k * 16, 1322)], "#4f9a3c", f"zF{s}{k}", 4, INK)
        solid(p, ellipse(x0 + s * 18, foot - 6, 64, 32, 20), "#241a2c", f"zS{s}", 5)
        if t > KNEE and knee > .1:                                      # las rodillas están felices de verdad
            solid(p, ellipse(kx, 235, 58, 60, 24), "#ffc95e", f"zN{s}", 5); face(p, kx, 232, 54, f"kn{s}", m, "happy", t)

def props(p, t):
    solid(p, ellipse(715, 1588, 135, 34, 28), "#d7dde2", "tray", 6)
    for k in range(6): p.shape(ellipse(640 + k * 30, 1580 + (k % 2) * 10, 7, 5, 6), "#5b3a26", f"cr{k}", 0)
    if t < T1[1] + .2: solid(p, rect(680, 1532, 750, 1582), "#6b4128", "brow", 5)

def rope(p, t):
    k = ramp(t, T1[3] - .6, T1[3] + .1)
    if k <= 0: return
    x, fy = sk.fideo_pos(t)
    p.line([(380 + (x + 20 - 380) * u, 1522 + (fy - 1522) * u + 60 * math.sin(math.pi * u)) for u in np.linspace(0, k, 14)], "rope", 5, "#fff6e0")

# ---------- salón de la hacienda ----------
def background():
    im = Image.new("RGB", (W * S, H * S)); p = Pen(im, 0); p.img = im; d = p.d
    yy, xx = np.mgrid[0:1:240j, 0:1:135j]
    glow = np.exp(-((xx - .5) ** 2 / .16 + (yy - .3) ** 2 / .12))[..., None]
    wall = np.array([88, 18, 44]) + glow * np.array([95, 45, 30])
    im.paste(Image.fromarray(np.clip(wall, 0, 255).astype(np.uint8)).resize(im.size, Image.BICUBIC))
    for r in range(13):                                                 # papel mural damasco
        for c in range(8):
            x, y = 70 + c * 135 + (r % 2) * 67, 60 + r * 110
            p.shape([(x, y - 30), (x + 16, y), (x, y + 30), (x - 16, y)], mix("#8a2a48", "#e0a050", .18), f"dm{r}{c}", 0)
    p.shape(rect(75, 330, 475, 850), "#1d2450", "win", 14, "#c9973b")   # ventanal con luna
    p.shape(ellipse(350, 450, 58, 58), "#fdf3c4", "moon", 0)
    p.line([(275, 330), (275, 850)], "wv", 9, "#c9973b"); p.line([(75, 590), (475, 590)], "wh", 9, "#c9973b")
    for s, x in ((1, 40), (-1, 510)): solid(p, [(x, 280), (x + s * 150, 280), (x + s * 95, 560), (x + s * 50, 720), (x + s * 70, 940), (x - s * 20, 940)], "#b3203a", f"cur{s}", 6)
    solid(p, rect(10, 262, 540, 300), "#d6a441", "rod", 5)
    solid(p, rect(575, 330, 815, 640), "#d6a441", "fr", 7); p.shape(rect(603, 358, 787, 612), "#3f5a4a", "fr2", 5, INK)
    solid(p, ellipse(695, 530, 62, 66), "#c3d24a", "pear1"); solid(p, ellipse(695, 455, 38, 46), "#c3d24a", "pear2")  # la tía, una pera
    face(p, 695, 475, 52, "tia", 0, "smug", 1.0, lash=True)
    floor = np.linspace(0, 1, 60)[:, None, None] * np.array([-35, -25, -15]) + np.array([128, 70, 42])
    im.paste(Image.fromarray(np.broadcast_to(floor, (60, 4, 3)).astype(np.uint8)).resize((W * S, (H - 1420) * S), Image.BILINEAR), (0, 1420 * S))
    for k in range(-6, 13): p.line([(540 + (k * 135 - 400) * .75, 1425), (540 + (k * 135 - 400) * 1.7, H)], f"fl{k}", 3, "#5c2f1e")
    solid(p, rect(0, 1395, W, 1428), "#d6a441", "bas", 5)
    solid(p, [(30, 1090), (140, 1010), (420, 985), (700, 1010), (800, 1090), (790, 1400), (40, 1400)], "#2f7d78", "sofa", 7)
    for k in range(5): p.shape(ellipse(150 + k * 130, 1120, 9, 9, 10), GOLD, f"bt{k}", 4, INK)
    solid(p, ellipse(520, 1640, 500, 120, 60), "#a3263f", "rug", 7); p.line(ellipse(520, 1640, 455, 98, 60), "rug2", 6, GOLD)
    p.line([(560, 0), (560, 90)], "cd", 7, GOLD)                        # lámpara
    for k in range(-2, 3):
        p.line([(560, 95), (560 + k * 60, 170), (560 + k * 75, 140)], f"ca{k}", 7, GOLD); p.shape(ellipse(560 + k * 75, 120, 13, 24, 14), "#fff0b0", f"cb{k}", 4, INK)
    return im
BGS = None

# ---------- cámara ----------
def camera(t):  # centro x, y, zoom
    g, z, wide = (300, 1050), 1.95, (540, 960, 1.0)
    fx, fy = sk.fideo_pos(t); f = (fx, fy - 330)
    i = line_at(t); u = 0 if i < 0 else t - T0[i]; push = .1 * smooth(u / 4)
    if CRASH[0] <= t < T0[7] - .2:
        k = min(int((t - CRASH[0]) / .65), 2); c = (g, f, (715, 1440))[k]
        return (*c, 1.35 + .75 * smooth((t - CRASH[k]) / .16))
    if i < 0: return wide
    after = t > T1[i] + .25
    if i == 0: return (540, 960, 1 + .06 * u) if u < 1.35 else (*g, z + push)
    if i == 1: return wide if after else (*f, z + push)
    if i == 2: return (*f, z + push)
    if i == 3: return (540, 960, 1.0) if u > 1.9 else (*g, z + push)
    if i == 4: return (810, 1440 - 960 * smooth((u - .3) / 2.4), 1.9)    # sube por las canillas... y no hay cara
    if i == 5: return (*g, 1.9 + .3 * smooth(u / 3))
    if i == 6: return (770, 1440, 1.9)
    if i == 7: return (*f, z + push)
    if i == 8:
        if after: return (300, 1290, 1.6)
        if u < 3: return (810, 1200, 1.7)
        if u < 9: return (810, 1200 - 720 * smooth((u - 3) / 1.6), 1.7 + .3 * smooth((t - KNEE) / .3))
        return wide
    if i == 9: return (*g, z + push)
    return (540, 960, 1 + .05 * smooth(u / 4))

def fit(s, name, size, maxw=980):
    f = font(name, size)
    return f if f.getlength(s) <= maxw else font(name, int(size * maxw / f.getlength(s)))

TAGS = [(T0[0] + 1.6, "DON GUATA", "Sandía · dueño de la bandeja"), (T0[1] + .3, "FIDEO", "Plátano · frágil de todo"), (T0[4] + .6, "ZANCA", "Piña · nadie le ha visto la cara")]

def overlay(im, t):
    d = ImageDraw.Draw(im)
    for a, n, s in TAGS:
        if a <= t < a + 2.3:
            x = int(-700 * (1 - smooth((t - a) / .25)) - 700 * smooth((t - a - 2.05) / .25))
            d.polygon([(x, 150), (x + 660, 150), (x + 620, 300), (x, 300)], fill="#7b1230"); d.rectangle([x, 300, x + 620, 308], fill=GOLD)
            d.text((x + 50, 200), n, font=FTAG, fill=GOLD, anchor="lm"); d.text((x + 50, 264), s, font=FTAG2, fill=CREAM, anchor="lm")
    for a, b, i, s in SUBS:
        if a <= t < b:
            rows, cur = [], ""
            for w in s.split():
                if cur and FSUB.getlength(cur + " " + w) > 980: rows.append(cur); cur = w
                else: cur = (cur + " " + w).strip()
            for r, row in enumerate(rows + [cur]):
                d.text((W / 2, 1490 + r * 78), row, font=FSUB, fill={"guata": "#b6ec7a", "fideo": "#ffe25c", "zanca": "#ffb95a"}[sk.LINES[i][1]], anchor="mm", stroke_width=9, stroke_fill=INK)

yy, xx = np.mgrid[-1:1:H * 1j, -1:1:W * 1j]
VIG = (1 - .42 * np.clip(np.hypot(xx, yy) - .55, 0, 1))[..., None]; del xx, yy

def card(im, big, small, k):
    im = Image.blend(im.filter(ImageFilter.GaussianBlur(14)), Image.new("RGB", im.size, "#4a0820"), .62); d = ImageDraw.Draw(im)
    f = fit(big, "Chewy-Regular.ttf", 210)
    f = f.font_variant(size=max(int(f.size * (1 + .5 * (1 - smooth(k / .25)))), 1))
    d.text((W / 2 + 8, 868), big, font=f, fill="#1c0410", anchor="mm"); d.text((W / 2, 860), big, font=f, fill=GOLD, anchor="mm", stroke_width=10, stroke_fill="#7b1230")
    if k > .4 and small: d.text((W / 2, 1030), small, font=font("PatrickHand-Regular.ttf", 80), fill=CREAM, anchor="mm", stroke_width=4, stroke_fill=INK)
    for y in (700, 1110): d.line([(W / 2 - 420 * smooth(k / .5), y), (W / 2 + 420 * smooth(k / .5), y)], fill=GOLD, width=6)
    return im

def frame(t):
    global BGS
    if BGS is None: b = background(); BGS = (b, b.filter(ImageFilter.GaussianBlur(9)))
    t0 = t; t = min(t, END0)                                            # al final la imagen se congela
    t12 = int(t * 12 + 1e-6); td = t12 / 12
    cx, cy, z = camera(t)
    img = BGS[z > 1.4].copy().convert("RGBA")
    p = Pen(img, (t12 // 2) % 3); p.img = img
    zanca(p, td, t12); guata(p, td, t12); rope(p, td); fideo(p, td, t12); props(p, td)
    if T1[1] + .2 < t < T1[1] + 1: p.text("¡ñam!", (570, 1090), font("Chewy-Regular.ttf", 90 * S), fill=GOLD, stroke=INK, sw=6)
    if T1[8] + .1 < t < T0[9] - .2: cx += 9 * math.sin(t * 60); cy += 9 * math.cos(t * 47)     # rugido de guata
    hw, hh = W / 2 / z, H / 2 / z
    cx, cy = min(max(cx, hw), W - hw), min(max(cy, hh), H - hh)
    im = img.convert("RGB").resize((W, H), Image.LANCZOS, box=((cx - hw) * S, (cy - hh) * S, (cx + hw) * S, (cy + hh) * S))
    return finish(im, t0)

def finish(im, t0):  # relámpagos, viñeta, carteles y subtítulos; también lo usa la versión de Blender
    t = min(t0, END0)
    a = np.asarray(im, np.float32) * VIG * (1.05, 1.0, .93)
    for c in CRASH: a += 150 * max(0, 1 - (t - c) / .15) * (t >= c)     # relámpago
    im = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    if t0 < T0[0] - .5: return np.asarray(card(im, "Pasión de Brownies", "Una frutinovela", t0))
    if CARD0 <= t0 < CARD0 + CARD: return np.asarray(card(im, "EL JUEVES", "", t0 - CARD0))
    if t0 > END0: return np.asarray(card(im, "Continuará…", "¿Quién le verá la cara a Zanca?", t0 - END0))
    overlay(im, t)
    return np.asarray(im)

# ---------- música: piano y cuerdas menores, y el «¡chan!» ----------
def score(path, sr=44100):
    n = int(TOTAL * sr); out = np.zeros(n + sr * 4)
    def note(at, midi, dur, vol, kind):
        x = np.arange(int(dur * sr)) / sr; f = 440 * 2 ** ((midi - 69) / 12)
        if kind == "piano": y = sum(np.sin(2 * math.pi * f * h * x) / h ** 1.6 for h in range(1, 6)) * np.exp(-3 * x)
        else:
            vib = 1 + .004 * np.sin(2 * math.pi * 5.5 * x)
            ph = 2 * math.pi * np.cumsum(f * vib) / sr
            y = sum(np.sin(h * ph) / h for h in range(1, 9)) * np.minimum(1, x / (.02 if kind == "sting" else .5))
            y *= np.exp(-1.7 * x) if kind == "sting" else np.minimum(1, (dur - x) / .5)
        y *= np.minimum(1, (dur - x) / .02); s = int(at * sr); e = min(s + len(y), len(out)); out[s:e] += vol * y[:e - s]
    chords = [(57, 60, 64), (53, 57, 60), (50, 53, 57), (52, 56, 59)]   # lam fa rem MI
    for b in range(int(TOTAL / 2.4) + 1):
        c = chords[b % 4]
        for m in c: note(b * 2.4, m, 2.7, .028, "str")
        for k, m in enumerate([c[0], c[1], c[2], c[0] + 12, c[2], c[1]]): note(b * 2.4 + k * .4, m + 12, 1.6, .055, "piano")
    for at, v in [(.05, .16), (CARD0, .2), (END0, .2)] + [(c, .15 + .03 * k) for k, c in enumerate(CRASH)]:
        for m in (33, 45, 51, 54, 60, 63, 69): note(at, m, 2.2, v * .5, "sting")   # acorde disminuido
        x = np.arange(sr) / sr; s = int(at * sr); out[s:s + sr] += v * 1.6 * np.sin(2 * math.pi * 55 * x) * np.exp(-5 * x)
    out = np.tanh(out[:n]); out[-sr:] *= np.linspace(1, 0, sr)
    with wave.open(path, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((out * 32000).astype(np.int16).tobytes())

def audio_args(music):
    ins, parts, lab = ["-i", music], ["[1:a]volume=0.75[mu]"], []
    for k, l in enumerate(sk.LINES):
        ins += ["-i", os.path.join(HERE, "voces", l[0] + ".mp3")]
        echo = "aecho=0.8:0.6:70:0.25," if l[1] == "zanca" else ""      # la voz de Zanca llega desde arriba
        parts.append(f"[{k + 2}:a]{echo}aresample=44100,adelay={int(T0[k] * 1000)}:all=1[v{k}]"); lab.append(f"[v{k}]")
    parts.append("".join(lab) + f"amix=inputs={len(lab)}:normalize=0,apad,atrim=0:{TOTAL:.2f},asplit[vo][key]")
    parts.append("[mu][key]sidechaincompress=threshold=0.03:ratio=5:attack=20:release=350[bed]")   # la música baja cuando hablan
    fx = [(T1[1] + .2, "click_002", .6), (T1[1] + .5, "phaserUp3", .35), (T1[3] - .3, "confirmation_001", .3), (KNEE, "powerUp2", .25), (T1[8] + .1, "lowDown", .7)]
    fl = []
    for j, (at, name, vol) in enumerate(fx):
        ins += ["-i", os.path.join(SFX, name + ".ogg")]
        parts.append(f"[{len(sk.LINES) + 2 + j}:a]aresample=44100,volume={vol},adelay={int(at * 1000)}:all=1[s{j}]"); fl.append(f"[s{j}]")
    parts.append("[vo][bed]" + "".join(fl) + f"amix=inputs={2 + len(fl)}:normalize=0:duration=first,alimiter=limit=0.89[a]")
    return ins, ";".join(parts)

if __name__ == "__main__":
    if sys.argv[1:2] == ["--still"]:
        Image.fromarray(frame(float(sys.argv[2]))).save(sys.argv[3]); sys.exit()
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "pasion_de_brownies.mp4")
    music = os.path.join(tempfile.mkdtemp(), "musica.wav"); score(music)
    ins, fc = audio_args(music)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           *ins, "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-crf", "18", "-preset", "medium",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    from multiprocessing import Pool
    with Pool(os.cpu_count()) as pool:
        for fr in pool.imap(frame, [i / FPS for i in range(int(TOTAL * FPS))], chunksize=4): ff.stdin.write(fr.tobytes())
    ff.stdin.close()
    if ff.wait(): sys.exit("ffmpeg falló")
    print("listo:", out, f"{TOTAL:.1f}s")
