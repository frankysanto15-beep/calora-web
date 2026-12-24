"""Sketch «Los brownies»: Guata, Fideo y Zanca, en el estilo dibujado de cartoon_render.py (trazo que hierve, 12 dibujos/s).
Voces generadas en voces/NN_personaje.mp3; la boca se mueve con el volumen de cada frase.
Uso: python3 sketch_render.py [salida.mp4] | --still SEGUNDO salida.png
"""
import sys, os, math, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from cartoon_render import Pen, ellipse, capsule, rect, mix, smooth, W, H, S, FPS, INK, CREAM

FD = os.path.join(os.path.dirname(HERE), "fonts")
FNAME = ImageFont.truetype(os.path.join(FD, "Chewy-Regular.ttf"), 54 * S)
FSUB = ImageFont.truetype(os.path.join(FD, "PatrickHand-Regular.ttf"), 62 * S)
FBIG = ImageFont.truetype(os.path.join(FD, "Chewy-Regular.ttf"), 190 * S)
SFX = os.path.join(os.path.dirname(HERE), "sfx")
SKIN, SHIRT, BONE, SOCK, SHOE = "#f1b98a", "#c94f3d", "#efe6cf", "#f4f1e8", "#3b3340"
COL = {"guata": "#e8743c", "fideo": "#4fb3a9", "zanca": "#9b7fd1"}

# (archivo, quién, texto, pausa antes en segundos)
LINES = [("01_guata", "guata", "Muchachos… los brownies de mi tía. Dicen que pegan fuerte.", 1.4),
         ("02_fideo", "fideo", "Yo uno no más, que peso lo mismo que una hoja.", 0.35),
         ("03_fideo", "fideo", "…Guata. ¿Por qué el techo está tan cerca?", 1.6),
         ("04_guata", "guata", "Tranquilo, te amarro a la zapatilla.", 0.4),
         ("05_zanca", "zanca", "¿Y ustedes sienten algo? Yo nada.", 0.7),
         ("06_guata", "guata", "¿Cuántos te comiste?", 0.35),
         ("07_zanca", "zanca", "La bandeja.", 0.7),
         ("08_fideo", "fideo", "¡Zanca, te va a pegar durísimo!", 0.6),
         ("09_zanca", "zanca", "Nah, ya pasó media hora y… ah, espérate. Siento algo en las rodillas. ¡Jajaja! ¡Mis rodillas están felices!", 0.35),
         ("10_guata", "guata", "Tranquilos. A la cabeza le llega como el jueves.", 1.2),
         ("11_zanca", "zanca", "Uuuuuh… ahí llegó.", 3.0)]   # la pausa antes de la 11 lleva el cartel EL JUEVES
CARD = 2.3

def load(name):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", os.path.join(HERE, "voces", name + ".mp3"), "-ac", "1", "-ar", "12000", "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.int16) / 32768
    n = len(a) // 1000                                                   # 1000 muestras = 1/12 s
    env = np.sqrt((a[:n * 1000].reshape(n, 1000) ** 2).mean(1))
    return len(a) / 12000, env / max(np.percentile(env, 95), 1e-4)

T0, ENV, t = [], [], 0.0
for f, who, txt, gap in LINES:
    dur, env = load(f); t += gap; T0.append(t); ENV.append(env); t += dur
T1 = [a + len(e) / FPS for a, e in zip(T0, ENV)]
TOTAL = t + 1.6
CARD0 = T1[9] + 0.4
assert all(b > a for a, b in zip(T0, T0[1:])) and CARD0 + CARD < T0[10]

def line_at(t):  # índice de la última frase empezada
    return max([i for i, a in enumerate(T0) if t >= a], default=-1)
def talk(who, t):  # 0..1 cuánto abre la boca
    for i, (_, w, _, _) in enumerate(LINES):
        if w == who and T0[i] <= t < T1[i]:
            e = ENV[i]; k = int((t - T0[i]) * FPS); return float(min(e[min(k, len(e) - 1)], 1.3))
    return 0.0
def ramp(t, a, b): return smooth((t - a) / (b - a))

# ---------- living (fondo pintado, no hierve) ----------
def background():
    rng = np.random.default_rng(3)
    y = np.linspace(0, 1, H)[:, None, None]
    img = np.broadcast_to(np.array(mix("#e9cf98", "#d9b67a", 0)) * (1 - y) + np.array(mix("#d9b67a", "#d9b67a", 0)) * y, (H, W, 3)).copy()
    img[1420:] = mix("#9c6b45", "#9c6b45", 0)
    low = np.array(Image.fromarray((rng.random((24, 14)) * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC)) / 255 - 0.5
    img *= (1 + 0.09 * low)[..., None]; img *= (1 + 0.035 * (rng.random((H, W)) - 0.5))[..., None]
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)); d = ImageDraw.Draw(im)
    for k in range(18): d.line([(0, 140 + k * 70), (W, 140 + k * 70)], fill=mix("#d9b67a", "#c89c62", 0.6), width=2)  # papel mural a rayas
    d.rectangle([90, 330, 470, 760], fill=mix("#8fc3e0", "#8fc3e0", 0), outline=INK, width=9)                  # ventana
    d.line([(280, 330), (280, 760)], fill=INK, width=7); d.line([(90, 545), (470, 545)], fill=INK, width=7)
    d.ellipse([130, 380, 250, 430], fill="#f6f2ea"); d.ellipse([330, 600, 440, 645], fill="#f6f2ea")
    d.rectangle([600, 420, 800, 600], fill="#6f8f5a", outline=INK, width=8)                                    # cuadro
    d.polygon([(620, 580), (690, 480), (740, 540), (780, 500), (780, 580)], fill="#4c6b3e")
    for k in range(8): d.line([(0, 1440 + k * 60), (W, 1436 + k * 62)], fill=mix("#9c6b45", INK, 0.25), width=3)  # tablas
    d.polygon([(60, 1080), (700, 1080), (720, 1420), (40, 1420)], fill="#6d5a8c", outline=INK)                 # sillón detrás de Guata
    d.rectangle([40, 1180, 720, 1420], fill="#5d4c7a", outline=INK, width=8)
    d.line([(0, 1420), (W, 1416)], fill=INK, width=7)
    return im.filter(ImageFilter.GaussianBlur(0.8))
BG = None

# ---------- personajes ----------
def face(p, x, y, r, sid, m, mood="calm"):
    for s in (-1, 1):
        p.shape(ellipse(x + s * .36 * r, y - .15 * r, .1 * r, .15 * r, 10), INK, f"{sid}e{s}", 0)
        if mood == "worry": p.line([(x + s * .18 * r, y - .52 * r), (x + s * .5 * r, y - .42 * r)], f"{sid}b{s}", 5)
        if mood == "smug": p.line([(x + s * .2 * r, y - .4 * r), (x + s * .52 * r, y - .4 * r)], f"{sid}b{s}", 5)
    if m > 0.15: p.shape(ellipse(x, y + .32 * r, .26 * r, .06 * r + .22 * r * min(m, 1), 14), "#5a1f24", f"{sid}m", 5)
    else: p.line([(x - .22 * r, y + .32 * r), (x + .22 * r, y + .36 * r)], f"{sid}m0", 5)

def guata(p, t, t12):
    m = talk("guata", t)
    rum = ramp(t, T1[8] + 0.1, T1[8] + 0.4) * (1 - ramp(t, T0[9] + 0.6, T0[9] + 1.2))
    wob = rum * 14 * math.sin(t12 * 2.3)
    p.shape(ellipse(300, 1490, 330 + wob, 62, 40), SKIN, "gPud", 9)                 # barriga desparramada en el piso
    for s in (-1, 1): p.shape(ellipse(300 + s * 85, 1525, 46, 20, 14), SHOE, f"gShoe{s}", 6)
    p.shape(ellipse(300, 1300 - abs(wob) / 2, 270 + wob, 215 - wob / 2, 40), SKIN, "gBelly", 10)
    p.shape(ellipse(300, 1145, 200, 80, 30, math.pi, 2 * math.pi) + [(500, 1145), (100, 1145)], SHIRT, "gShirt", 8)  # polera que no alcanza
    p.line(ellipse(300, 1330, 16, 10, 10, 0, math.pi), "gNavel", 5)
    for s in (-1, 1): p.line([(300 + s * 190, 1120), (300 + s * 255, 1210 + 6 * m * s)], f"gArm{s}", 9)
    bob = 4 * m * ((t12 % 2) * 2 - 1)
    p.shape(ellipse(300, 1005 + bob, 78, 72, 24), SKIN, "gHead", 9)
    face(p, 300, 1010 + bob, 78, "g", m, "smug" if 3 <= line_at(t) <= 6 else "calm")

def fideo_pos(t):
    up = ramp(t, T1[1] + 0.5, T0[2] + 0.4)
    return 720 + 18 * math.sin(t * 1.7) * up, 1500 - 680 * up + 10 * math.sin(t * 2.6) * up

def fideo(p, t, t12):
    m = talk("fideo", t); x, fy = fideo_pos(t)
    sway = 8 * math.sin(t * 2) * (fy < 1450)
    hip, sh, hy = fy - 230, fy - 380, fy - 455
    for s in (-1, 1):
        p.line([(x + s * 12, hip), (x + s * 22 + sway, fy - 110), (x + s * 16 + 2 * sway, fy)], f"fLeg{s}", 6)
        p.shape(ellipse(x + s * 26 + 2 * sway, fy + 4, 26, 11, 12), SHOE, f"fShoe{s}", 5)
    p.shape(capsule(x, (hip + sh) / 2, 30, (hip - sh) / 2 + 20), "#e9e2f4", "fShirt", 6)
    for k in range(4): p.line([(x - 22, sh + 30 + k * 26), (x + 22, sh + 34 + k * 26)], f"fRib{k}", 3)  # costillas que se marcan
    arm = -1.2 if line_at(t) in (2, 7) and m > 0.1 else 0.3                         # brazos arriba cuando se asusta
    for s in (-1, 1):
        p.line([(x + s * 26, sh + 10), (x + s * 70, sh + 10 + 90 * math.sin(arm)), (x + s * 80, sh + 10 + 170 * math.sin(arm) * (arm > 0) - 60 * (arm < 0))], f"fArm{s}", 6)
    p.line([(x, sh - 10), (x, hy + 50)], "fNeck", 6)
    p.shape(ellipse(x, hy, 58, 66, 22), BONE, "fHead", 8)
    for s in (-1, 1): p.shape(ellipse(x + s * 22, hy - 6, 17, 21, 10), "#8a7c9a", f"fSock{s}", 0)  # ojeras de calavera
    face(p, x, hy, 58, "f", m, "worry" if line_at(t) in (2, 7) else "calm")

def zanca(p, t, t12):
    m = talk("zanca", t)
    knee = ramp(t, T0[8] + 4.3, T0[8] + 5.0) * (1 - ramp(t, T1[8] + 0.3, T1[8] + 1.2))
    drunk = ramp(t, T0[10], T0[10] + 1.5)
    for s, x0 in ((-1, 905), (1, 995)):
        kx = x0 + knee * 26 * math.sin(t12 * 1.9 + s) + drunk * 40 * math.sin(t * 2.2 + s * .4)
        lift = 14 * m if s == 1 else 0                                              # pie que golpetea al hablar
        top, foot = -40, 1500 - lift
        p.shape([(kx - 34, top), (kx + 34, top), (kx + 44, 120), (x0 + 30, 1300), (x0 + 30, foot - 50), (x0 - 30, foot - 50), (x0 - 30, 1300), (kx - 44, 120)],
                SKIN, f"zLeg{s}", 9)
        for k in range(5): p.line([(x0 - 10 + k * 7, 500 + k * 130), (x0 - 2 + k * 7, 520 + k * 130)], f"zHair{s}{k}", 3)  # pelos de canilla
        p.shape(rect(x0 - 33, 1300, x0 + 33, foot - 40), SOCK, f"zSock{s}", 7)
        for k in range(2): p.line([(x0 - 33, 1325 + k * 30), (x0 + 33, 1325 + k * 30)], f"zStr{s}{k}", 8, COL["zanca"])
        p.shape(ellipse(x0 + s * 22, foot - 10, 62, 30, 16), SHOE, f"zShoe{s}", 7)
    if knee > 0.3:  # rodillas felices
        for s in (-1, 1):
            hx, hy = 800 + s * 50, 200 + 20 * math.sin(t12 * 1.3 + s)
            p.shape([(hx + 2.4 * 16 * math.sin(a) ** 3, hy - 2.4 * (13 * math.cos(a) - 5 * math.cos(2 * a) - 2 * math.cos(3 * a) - math.cos(4 * a)))
                     for a in np.linspace(0, 2 * math.pi, 30)], "#e05a6a", f"heart{s}", 6)

def tray(p, t):
    p.shape(ellipse(640, 1610, 120, 32, 24), "#c9cfd3", "tray", 7)
    for k in range(4): p.shape(ellipse(590 + k * 33, 1603 + (k % 2) * 6, 6, 4, 6), "#5b3a26", f"crumb{k}", 0)
    if t < T1[1] + 0.2: p.shape(rect(610, 1570, 670, 1605), "#6b4128", "brownie", 6)
    elif t < T1[1] + 0.8: p.text("¡ñam!", (760, 1540), FNAME, fill=CREAM, stroke=INK, sw=5)

def rope(p, t):
    k = ramp(t, T1[3] - 0.6, T1[3])
    if k <= 0: return
    x, fy = fideo_pos(t); x0, y0 = 385, 1520
    pts = [(x0 + (x + 20 - x0) * u, y0 + (fy - y0) * u + 60 * math.sin(math.pi * u)) for u in np.linspace(0, k, 12)]
    p.line(pts, "rope", 4, "#f6f2ea")

def subtitle(p, i):
    who, txt = LINES[i][1], LINES[i][2]
    words, rows, cur = txt.split(), [], ""
    for w in words:
        tst = (cur + " " + w).strip()
        if p.d.textlength(tst, font=FSUB) > 960 * S and cur: rows.append(cur); cur = w
        else: cur = tst
    rows.append(cur)
    p.text(who.upper(), (60, 1655), FNAME, fill=COL[who], stroke=INK, sw=6, anchor="lm")
    for r, row in enumerate(rows): p.text(row, (60, 1725 + r * 64), FSUB, fill=CREAM, stroke=INK, sw=5, anchor="lm")

def frame(t):
    global BG
    if BG is None: BG = background()
    t12 = int(t * FPS)
    img = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    p = Pen(img, (t12 // 2) % 3)
    if CARD0 <= t < CARD0 + CARD:  # cartel
        p.d.rectangle([0, 0, W * S, H * S], fill=INK)
        pop = [1.25, 0.95, 1.03, 1][min(int((t - CARD0) * 12), 3)]
        p.text("EL JUEVES", (W / 2, H / 2), FBIG.font_variant(size=int(190 * S * pop)), fill=CREAM, stroke="#e8743c", sw=8)
        return np.asarray(img.resize((W, H), Image.LANCZOS).convert("RGB"))
    zanca(p, t, t12); guata(p, t, t12); rope(p, t); fideo(p, t, t12); tray(p, t)
    i = line_at(t)
    if i >= 0 and t < T1[i] + 0.4: subtitle(p, i)
    if t < T0[0]: p.text("Los brownies", (W / 2, 230), FBIG.font_variant(size=150 * S), fill=CREAM, stroke=INK, sw=9)
    small = img.resize((W, H), Image.LANCZOS)
    out = BG.copy()
    shake = ramp(t, T1[8] + 0.1, T1[8] + 0.4) * (1 - ramp(t, T0[9] + 0.6, T0[9] + 1.2))
    out.paste(small, (int(8 * shake * math.sin(t12 * 3.1)), int(6 * shake * math.cos(t12 * 2.7))), small)
    return np.asarray(out.convert("RGB"))

def audio_args():
    ins, parts, labels = [], [], []
    for k, (f, *_ ) in enumerate(LINES):
        ins += ["-i", os.path.join(HERE, "voces", f + ".mp3")]
        parts.append(f"[{k + 1}:a]adelay={int(T0[k] * 1000)}:all=1[v{k}]"); labels.append(f"[v{k}]")
    fx = [(0.1, "jingles_NES03", .35), (T1[1] + 0.2, "click_002", .6), (T1[1] + 0.5, "phaserUp3", .4), (T1[3] - 0.3, "confirmation_001", .4),
          (T1[6] + 0.05, "impactPunch_heavy_000", .35), (T0[8] + 6.2, "powerUp2", .3), (T1[8] + 0.1, "lowDown", .7),
          (CARD0, "impactMetal_heavy_002", .4), (T0[10], "glitch_001", .25)]
    n = len(LINES) + 1
    for j, (at, name, vol) in enumerate(fx):
        ins += ["-i", os.path.join(SFX, name + ".ogg")]
        parts.append(f"[{n + j}:a]volume={vol},adelay={int(at * 1000)}:all=1[s{j}]"); labels.append(f"[s{j}]")
    parts.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0,apad,atrim=0:{TOTAL:.2f}[a]")
    return ins, ";".join(parts)

if __name__ == "__main__":
    if sys.argv[1:2] == ["--still"]:
        Image.fromarray(frame(float(sys.argv[2]))).resize((540, 960)).save(sys.argv[3]); sys.exit()
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "los_brownies.mp4")
    ins, fc = audio_args()
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                           *ins, "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-r", "24", "-c:v", "libx264", "-crf", "17", "-preset", "medium",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    from multiprocessing import Pool
    with Pool(os.cpu_count()) as pool:
        for fr in pool.imap(frame, [i / FPS for i in range(int(TOTAL * FPS))], chunksize=4): ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    print("listo:", out, f"{TOTAL:.1f}s")
