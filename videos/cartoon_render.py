"""Explicador de las piezas del termo en estilo dibujo animado de los 90, sincronizado con una locución.
Rasgos: contorno que "hierve" (3 variantes que rotan 6 veces por segundo), trazo oscuro grueso, relleno plano
descuadrado del contorno, fondo pintado con grano de papel y animación a 12 dibujos por segundo.
Guion, tiempos de frase y efectos vienen de locucion_render.py.
Uso: python3 cartoon_render.py locucion.mp3 [salida.mp4] | --still SEG locucion.mp3 salida.png
"""
import sys, os, math, zlib, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import locucion_render as lr

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, S, FPS = 1080, 1920, 2, 12                                     # se dibuja a 2x y se reduce: trazo suave
FCAP = ImageFont.truetype(os.path.join(HERE, "fonts", "Chewy-Regular.ttf"), 64 * S)
FLAB = ImageFont.truetype(os.path.join(HERE, "fonts", "PatrickHand-Regular.ttf"), 50 * S)
FLOGO = ImageFont.truetype(os.path.join(HERE, "fonts", "Chewy-Regular.ttf"), 210 * S)
FSUB = ImageFont.truetype(os.path.join(HERE, "fonts", "PatrickHand-Regular.ttf"), 66 * S)
INK, CREAM, GREEN, ORANGE = "#2b2a33", "#f0ebdf", "#2c5247", "#df6432"
HOT, COLD, BRASS, STEEL, RUST, FOAM, RED, COPPER = "#e8743c", "#5b9bd5", "#d9b25a", "#9aa5ab", "#8a4a2a", "#f2d36b", "#d6453b", "#c07a45"

def mix(a, b, k):
    a, b = (np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)]) for c in (a, b))
    return tuple(int(v) for v in a + (b - a) * min(max(k, 0), 1))

def smooth(x): x = min(max(x, 0), 1); return x * x * (3 - 2 * x)

# ---------- trazo que hierve ----------
class Pen:
    def __init__(self, img, var): self.d, self.var = ImageDraw.Draw(img), var
    def wob(self, pts, sid, amp=3.2, step=22):
        dense = []
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            n = max(1, int(math.hypot(x1 - x0, y1 - y0) / step))
            dense += [(x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n) for k in range(n)]
        dense.append(pts[-1])
        rng = np.random.default_rng(zlib.crc32(f"{sid}|{self.var}".encode()))
        off = rng.normal(0, 1, (len(dense) + 4, 2))
        off = (off[:-4] + off[1:-3] + off[2:-2] + off[3:-1] + off[4:]) / 5 * amp * 2.2  # ruido suave a lo largo del trazo
        return [((x + dx) * S, (y + dy) * S) for (x, y), (dx, dy) in zip(dense, off)]
    def shape(self, pts, fill, sid, w=9, ink=INK, closed=True):
        if closed: pts = list(pts) + [pts[0]]
        if fill is not None:
            rng = np.random.default_rng(zlib.crc32(f"{sid}o{self.var}".encode()))
            dx, dy = rng.uniform(-4, 4, 2)                            # el color no calza justo con la línea
            self.d.polygon(self.wob([(x + dx, y + dy) for x, y in pts], sid + "f", 2), fill=fill)
        if w: self.d.line(self.wob(pts, sid), fill=ink, width=int(w * S), joint="curve")
    def line(self, pts, sid, w=9, ink=INK): self.shape(pts, None, sid, w, ink, closed=False)
    def text(self, s, xy, font, fill=INK, stroke=None, sw=0, anchor="mm"):
        jx, jy = np.random.default_rng(zlib.crc32(f"{s}{self.var}".encode())).uniform(-2, 2, 2)
        self.d.text(((xy[0] + jx) * S, (xy[1] + jy) * S), s, font=font, fill=fill, anchor=anchor, stroke_width=sw * S, stroke_fill=stroke)

def ellipse(cx, cy, rx, ry, n=40, a0=0, a1=2 * math.pi):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * k / n), cy + ry * math.sin(a0 + (a1 - a0) * k / n)) for k in range(n + (a1 - a0 < 6.28))]
def capsule(cx, cy, hw, hh):
    r, s = hw, hh - hw
    return ellipse(cx, cy - s, r, r, 20, math.pi, 2 * math.pi) + ellipse(cx, cy + s, r, r, 20, 0, math.pi)
def rect(x0, y0, x1, y1): return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

# ---------- fondo pintado (no hierve, como en las series de la época) ----------
def background():
    rng = np.random.default_rng(7)
    y = np.linspace(0, 1, H)[:, None, None]
    wall = np.array(mix("#a9cdc3", "#7fa79e", 0)) * (1 - y) + np.array(mix("#7fa79e", "#7fa79e", 0)) * y
    img = np.broadcast_to(wall, (H, W, 3)).copy()
    img[1440:] = mix("#b99674", "#b99674", 0)
    low = np.array(Image.fromarray((rng.random((24, 14)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)) / 255 - 0.5
    img *= (1 + 0.09 * low)[..., None]                                # manchas de pincel
    img *= (1 + 0.035 * (rng.random((H, W)) - 0.5))[..., None]        # grano de papel
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for k in range(9):  # azulejos sueltos, pintados a mano
        yy = 230 + k * 135 + rng.integers(-4, 5)
        d.line([(0, yy), (W, yy + rng.integers(-6, 7))], fill=mix("#7fa79e", INK, 0.18), width=3)
    for k in range(9):
        xx = 60 + k * 135 + rng.integers(-5, 6)
        d.line([(xx, 160), (xx + rng.integers(-8, 9), 1440)], fill=mix("#7fa79e", INK, 0.14), width=3)
    d.line([(0, 1440), (W, 1436)], fill=INK, width=7)
    return im.filter(ImageFilter.GaussianBlur(0.8))
BG = None

# ---------- estado de la escena según la frase que suena ----------
class St:
    def __init__(self, t, T):
        self.t, self.T = t, T
        self.g = max(k for k, s in enumerate(T) if t >= s)
        self.u = (t - T[self.g]) / ((T[self.g + 1] if self.g + 1 < len(T) else T[-1] + 4) - T[self.g])
    def E(self, g, a=0.0, b=1.0):  # 0 antes de la frase g, 1 después; en ella sube con suavidad de a a b
        return 0.0 if self.g < g else 1.0 if self.g > g else smooth((self.u - a) / (b - a))

def state(t, T):
    s = St(t, T); E = s.E; g = s.g
    k = dict(appear=E(0, 0, .25), res=E(0, .3, .6), plug=E(0, .7, .95), therm=E(3, 0, .3), insul=E(6, .2, .9),
             dip=E(9, .1, .6) if g < 19 else 1, anode=E(13, .2, .6), valve=E(16, 0, .3), mood="happy", labels=[])
    k["on"] = k["plug"] >= 1
    if g <= 1: heat = 0.12
    elif g == 2: heat = 0.12 + 0.88 * E(2, 0, .8)
    elif g == 3: heat = 0.12 + 0.43 * E(3, .3, 1)
    elif g == 4: heat = 0.55; k["on"] = False
    elif g == 5: heat = 0.55 - 0.1 * E(5, 0, .7) + 0.1 * E(5, .75, 1); k["on"] = s.u > 0.75; k["losses"] = True
    elif g in (6, 7): heat = 0.55; k["on"] = False
    elif g == 8: heat = 0.85; k["mixk"] = E(8, .1, .7); k["flow"] = True
    else: heat = 0.85
    k["heat"] = heat; k["boil"] = g == 2 and E(2, 0, .8) > 0.6
    k["T"] = 15 + 85 * heat if g < 3 else 15 + 45 * (heat - 0.12) / 0.43 if g < 8 else 60
    if g >= 9: k["strat"] = 0.55 - 0.5 * E(11, .45, .85) + 0.5 * E(12, 0, .3); k["flow"] = g in (9, 10, 11)
    k["rust"] = E(12, .2, 1) * (1 - E(14, .1, .9)); k["corr"] = E(14, .1, .9)
    k["bulge"] = E(15, .2, .8) * (1 - E(16, .55, .75)); k["drip"] = g >= 16 and (g > 16 or s.u > 0.6)
    if g == 2 and k["boil"] or g == 8 and s.u > .5 or g == 11 and s.u > .6 or g == 12 or g == 15: k["mood"] = "sad"
    if g == 11 and s.u > .75 or g == 15 and s.u > .6: k["mood"] = "shock"
    L = k["labels"]
    if g == 0 and s.u > .35: L += [("depósito", (860, 560), (790, 640)), ("resistencia", (230, 1290), (470, 1180))]
    if g == 4: L.append(("termostato", (860, 1200), (640, 1130)))
    if g == 7: L.append(("aislante", (880, 520), (820, 600)))
    if g == 8 and s.u > .6: k["stamp"] = True
    if g == 10: L.append(("tubo de entrada", (250, 1330), (395, 1180)))
    if g == 11: L += [("caliente", (900, 700), (760, 720)), ("fría", (900, 1080), (760, 1060))]
    if g >= 13 and g <= 14 and s.u > .3: L.append(("ánodo", (880, 560), (680, 640)))
    if g in (16, 17) and k["valve"] >= 1: L.append(("válvula de seguridad", (300, 270 + 170), (205, 345)))
    return s, k

# ---------- dibujo ----------
CX, CY, HW, HH = 540, 880, 250, 420

def tank(p, k, t12):
    a = k["appear"]
    if a <= 0: return
    b = k["bulge"]
    sx = 1 + 0.13 * b
    cx = CX + (((t12 % 2) * 2 - 1) * 5 if b > 0.5 else 0)
    hw, hh = HW * a * sx, HH * a
    top, bot = CY - hh, CY + hh
    if a >= 1:  # cañerías: entrada fría a la izquierda (con válvula), salida caliente al centro
        p.shape(rect(60, 330, cx - 150, 362), COPPER, "inP", 7)
        p.shape(rect(cx - 152, 330, cx - 120, top + 95), COPPER, "inV", 7)
        p.shape(rect(36, 318, 66, 374), COLD, "inC", 7)
        p.shape(rect(cx - 16, 240, cx + 16, top + 30), COPPER, "out", 7)
        p.shape(rect(cx - 28, 228, cx + 28, 262), HOT, "outC", 7)
        if k["valve"] > 0:
            vy = 250 + 96 * k["valve"]
            p.shape(rect(180, vy - 44, 232, vy + 28), RED, "valve", 8)
            p.shape(rect(194, vy - 74, 218, vy - 44), STEEL, "valveH", 6)
            if k["drip"]:
                dy = vy + 50 + (t12 * 26) % 420
                p.shape(ellipse(206, dy, 11, 16, 12), COLD, f"drop{t12 % 3}", 5)
    if k["insul"] > 0:
        e = 42 * k["insul"]
        p.shape(capsule(cx, CY, hw + e, hh + e), FOAM, "foam", 9)
        rng = np.random.default_rng(1)
        for i in range(int(60 * k["insul"])):  # textura de espuma
            an = rng.uniform(0, 2 * math.pi); r = rng.uniform(0.25, 0.85) * e
            x, y = cx + (hw + r) * math.cos(an), CY + (hh - hw) * np.sign(math.sin(an)) + (hw + r) * math.sin(an)
            p.d.ellipse([(x - 4) * S, (y - 4) * S, (x + 4) * S, (y + 4) * S], fill=mix(FOAM, INK, 0.25))
    p.shape(capsule(cx, CY, hw, hh), CREAM, "shell", 10)
    # agua dentro de la cápsula interior: mezcla, capas o color según temperatura
    inner = capsule(cx, CY, hw - 26, hh - 26)
    layer = Image.new("RGBA", p.img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    wtop, wbot = top + 26, bot - 26
    if "strat" in k:
        ld.rectangle([0, 0, layer.width, layer.height], fill=COLD)
        yb = wtop + (wbot - wtop) * k["strat"]
        wave = [(x, yb + 10 * math.sin(x / 40 + t12 * 0.9)) for x in range(int(cx - hw), int(cx + hw) + 20, 20)]
        ld.polygon([(x * S, y * S) for x, y in [(cx - hw, 0)] + wave + [(cx + hw, 0)]], fill=HOT)
    elif "mixk" in k:
        ld.rectangle([0, 0, layer.width, layer.height], fill=mix(HOT, "#a38c95", k["mixk"]))
        for j in range(5):  # remolinos de la mezcla
            yy = wtop + 120 + j * 120 + 8 * math.sin(t12 + j)
            ld.line([(x * S, (yy + 18 * math.sin(x / 35 + j + t12 * .7)) * S) for x in range(int(cx - 180), int(cx + 180), 12)], fill=COLD, width=6 * S)
    else:
        ld.rectangle([0, 0, layer.width, layer.height], fill=mix(COLD, HOT, k["heat"] / 0.55 if k["heat"] < 0.55 else 1) if k["heat"] < 0.9 else mix(HOT, RED, (k["heat"] - .9) * 6))
    mask = Image.new("L", p.img.size, 0)
    ImageDraw.Draw(mask).polygon(p.wob(inner + [inner[0]], "innerM", 2), fill=255)
    p.img.paste(layer, (0, 0), Image.composite(layer, Image.new("RGBA", p.img.size), mask).getchannel("A"))
    p.line(inner + [inner[0]], "inner", 5, mix(INK, CREAM, 0.35))
    if k["rust"] > 0:
        rng = np.random.default_rng(4)
        for i in range(int(46 * k["rust"])):
            an = rng.uniform(0, 2 * math.pi)
            x, y = cx + (hw - 24) * math.cos(an), CY + (hh - hw) * np.sign(math.sin(an)) + (hw - 24) * math.sin(an)
            r = rng.uniform(9, 20)
            p.shape(ellipse(x, y, r, r * .8, 10), RUST, f"rust{i}", 4)
    if k["on"] or k["boil"]:  # burbujas
        for i in range(16 if k["boil"] else 8):
            bx = cx - 150 + (i * 67) % 300; by = wbot - 60 - (t12 * (34 if k["boil"] else 20) + i * 97) % (wbot - wtop - 120)
            r = 13 if k["boil"] else 8
            p.shape(ellipse(bx, by, r, r, 10), mix(CREAM, COLD, 0.1), f"bub{i}", 4)
    if k["boil"]:  # vapor
        for i in range(4):
            sy = top - 40 - (t12 * 14 + i * 60) % 220
            p.shape(ellipse(cx - 110 + i * 70, sy, 46, 34, 16), "#ffffff", f"steam{i}", 6)
    if k["dip"] > 0:
        tb = wtop + 40 + (wbot - 110 - wtop) * k["dip"]
        p.shape(rect(cx - 150, top + 60, cx - 122, tb), "#f7f4ec", "dip", 6)
        if k.get("flow") and k["dip"] >= 1:
            for i in range(4):
                fy = top + 80 + (t12 * 30 + i * 140) % int(tb - top - 100)
                p.d.rectangle([(cx - 142) * S, fy * S, (cx - 130) * S, (fy + 34) * S], fill=COLD)
    if k.get("flow"):
        for i in range(3):
            fy = top + 20 - (t12 * 24 + i * 70) % 210
            p.d.rectangle([(cx - 7) * S, fy * S, (cx + 7) * S, (fy + 36) * S], fill=HOT)
    if k["anode"] > 0:
        L = (wbot - wtop - 360) * (1 - 0.4 * k["corr"])
        at = top - 30 - 300 * (1 - k["anode"])
        p.shape(rect(cx + 120, at, cx + 146 - 6 * k["corr"], at + L), STEEL, "anode", 7)
        rng = np.random.default_rng(6)
        for i in range(int(14 * k["corr"])):
            y = at + rng.uniform(0.1, 0.95) * L
            p.shape(ellipse(cx + 133, y, 12, 9, 8), RUST, f"arust{i}", 3)
    # brida, resistencia y termostato entran desde abajo
    oy = 360 * (1 - k["res"])
    if k["res"] > 0:
        pts = [(cx - 70 + (24 if i % 2 else -24) * (0 < i < 10), wbot - 10 - i * 36 + oy) for i in range(11)]
        p.line(pts, "coil", 14, INK); p.line(pts, "coilc", 8, "#ffd27a" if k["on"] else STEEL)
        p.shape(rect(cx - 150, bot - 8 + oy, cx + 150, bot + 22 + oy), STEEL, "flange", 8)
    if k["therm"] > 0:
        ty = 300 * (1 - k["therm"])
        p.shape(rect(cx + 60, wbot - 300 + ty, cx + 80, bot - 8 + ty), BRASS, "therm", 6)
    if k["res"] >= 1:
        p.shape(rect(cx - 70, bot + 22, cx + 70, bot + 100), GREEN, "box", 8)
        p.shape(ellipse(cx, bot + 61, 18, 18, 14), "#7be38f" if k["on"] else "#8a3a35", "lamp", 5)
        if k["plug"] > 0:
            ex = cx + 70 + 280 * k["plug"]
            p.line([(cx + 70, bot + 61), ((cx + 70 + ex) / 2, bot + 140), (ex, bot - 20)], "cable", 8)
            p.shape(rect(880, bot - 80, 960, bot + 10), "#fbf8f0", "socket", 7)
    if k.get("losses"):
        for i in range(8):
            an = i * math.pi / 4 + 0.4; r = hw + 40 + (t12 * 12 + i * 20) % 120
            x, y = cx + r * math.cos(an), CY + (hh - hw) * np.sign(math.sin(an)) + r * math.sin(an)
            p.line([(x - 14, y), (x - 5, y - 10), (x + 5, y + 10), (x + 14, y)], f"heat{i}", 6, RED)
    if b > 0.8:
        p.line([(cx + hw - 6, CY - 80), (cx + hw - 40, CY - 40), (cx + hw - 14, CY), (cx + hw - 44, CY + 40)], "crack", 7, INK)

def thermometer(p, T):
    x, y0, y1 = 110, 660, 1160
    p.shape(rect(x - 22, y0, x + 22, y1), "#fbf8f0", "thT", 7)
    lv = y1 - (y1 - y0 - 30) * min(T, 100) / 100
    col = RED if T > 80 else HOT if T > 40 else COLD
    p.d.rectangle([(x - 10) * S, lv * S, (x + 10) * S, (y1 + 10) * S], fill=col)
    p.shape(ellipse(x, y1 + 30, 40, 40, 20), col, "thB", 7)
    p.text(f"{int(round(T))} °C", (x, y1 + 110), FLAB)

def mascot(p, x, y, r, mood, t12, wave=False):
    bob = [0, -6, -10, -6][t12 % 4]
    y += bob
    for s in (-1, 1): p.shape(rect(x + s * 0.4 * r - 10, y + 1.1 * r, x + s * 0.4 * r + 10, y + 1.6 * r), ORANGE, f"leg{s}", 6)
    p.shape(capsule(x, y, r, 1.4 * r), CREAM, "mBody", 8)
    ey = y - 0.35 * r
    for s in (-1, 1):
        if mood == "shock":
            p.shape(ellipse(x + s * 0.32 * r, ey, 0.2 * r, 0.24 * r, 14), "#ffffff", f"eyeW{s}", 5)
            p.d.ellipse([(x + s * .32 * r - 6) * S, (ey - 6) * S, (x + s * .32 * r + 6) * S, (ey + 6) * S], fill=INK)
        else:
            p.shape(ellipse(x + s * 0.3 * r, ey, 0.1 * r, 0.14 * r, 12), INK, f"eye{s}", 0)
        if mood == "sad": p.line([(x + s * 0.18 * r, ey - 0.3 * r), (x + s * 0.44 * r, ey - 0.38 * r)], f"brow{s}", 6)
    my = y + 0.05 * r
    if mood == "happy": p.shape(ellipse(x, my, 0.3 * r, 0.24 * r, 16, 0, math.pi), INK, "mouthH", 5)
    elif mood == "sad": p.line(ellipse(x, my + 0.2 * r, 0.24 * r, 0.14 * r, 10, math.pi, 2 * math.pi), "mouthS", 6)
    else: p.shape(ellipse(x, my + 0.08 * r, 0.12 * r, 0.16 * r, 12), INK, "mouthO", 5)
    a = [-1.0, -0.55, -1.0, -1.45][(t12 // 2) % 4] if wave else 0.9
    p.line([(x + r, y + 0.05 * r), (x + r + 0.6 * r * math.cos(a), y + 0.05 * r + 0.6 * r * math.sin(a))], "armR", 7)
    p.line([(x - r, y + 0.05 * r), (x - r - 0.35 * r, y + 0.6 * r)], "armL", 7)

def caption(p, text):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if p.d.textlength(test, font=FCAP) > 960 * S and cur: lines.append(cur); cur = w
        else: cur = test
    lines.append(cur)
    for i, ln in enumerate(lines):
        p.text(ln, (W / 2, 96 + i * 76), FCAP, fill=CREAM, stroke=INK, sw=6)

def frame(t, T):
    global BG
    if BG is None: BG = background()
    t12 = int(t * FPS)
    img = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    p = Pen(img, (t12 // 2) % 3); p.img = img
    s, k = state(t, T)
    if s.g < len(T) - 1:
        tank(p, k, t12)
        thermometer(p, k["T"])
        for txt, (lx, ly), (ax, ay) in k["labels"]:
            p.line([(lx, ly + 30), ((lx + ax) / 2 + 20, (ly + ay) / 2), (ax, ay)], "lead" + txt, 5)
            p.text(txt, (lx, ly), FLAB, fill=INK, stroke=CREAM, sw=4)
        if k.get("stamp") and (t12 // 3) % 3:
            p.shape(rect(330, 820, 750, 960), "#3a2f2f", "stamp", 9, RED)
            p.text("¡TIBIA!", (540, 890), FLOGO.font_variant(size=110 * S), fill=RED)
        mascot(p, 880, 1660, 105, k["mood"], t12)
        caption(p, lr.SCRIPT[s.g][0])
    else:  # cierre: logo, mascota saludando y llamada a compartir
        bounce = [-200, 40, -20, 10, 0][min(int(s.u * 30), 4)]
        p.text("calora", (W / 2, 420 + bounce), FLOGO, fill=CREAM, stroke=INK, sw=10)
        p.text("Mantención de termos", (W / 2, 600), FSUB, fill=INK, stroke=CREAM, sw=4)
        mascot(p, W / 2, 1100, 170, "happy", t12, wave=True)
        caption(p, lr.SCRIPT[s.g][0])
    small = img.resize((W, H), Image.LANCZOS)
    out = BG.copy(); out.paste(small, (0, 0), small)
    return np.asarray(out.convert("RGB"))

if __name__ == "__main__":
    if sys.argv[1] == "--still":
        T, _, _ = lr.timings(sys.argv[3]); Image.fromarray(frame(float(sys.argv[2]), T)).resize((540, 960)).save(sys.argv[4]); sys.exit()
    mp3 = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "calora_termo_cartoon.mp4")
    T, T1, total = lr.timings(mp3)
    n12 = int(math.ceil((total + 0.6) * FPS))
    sins, sfc = lr.sfx_mix(T, T1, 2)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           "-i", mp3, *sins, "-filter_complex", ";".join(sfc), "-map", "0:v", "-map", "[a]", "-r", "24",
                           "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                           "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    from multiprocessing import Pool
    from functools import partial
    with Pool(os.cpu_count()) as pool:
        for fr in pool.imap(partial(frame, T=T), [i / FPS for i in range(n12)], chunksize=4): ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    print("listo:", out)
