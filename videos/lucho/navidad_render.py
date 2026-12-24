"""Publicidad navideña 9:16 de Lucho Detailing & Car Wash, hecha en Blender (Cycles por CPU).
Requiere: python3 -m venv v && v/bin/pip install bpy pillow
Camioneta: camioneta.npz, derivada de un modelo CC BY 4.0 (exige dar crédito, ver CREDITOS.txt).
Uso: python navidad_render.py cuadros DIR [parte total]   (retomable)
     python navidad_render.py still TOMA SEG salida.png ... | python navidad_render.py montar DIR salida.mp4
Metros; la camioneta mira hacia -Y.
"""
import sys, os, math, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
FPS, RES, SPP, W, H = 24, (720, 1280), 16, 1080, 1920
TOTAL, FADE = 18.0, .5
SHOTS = [("abre", 0, 5.2), ("capo", 4.7, 9.2), ("lado", 8.7, 12.2), ("final", 11.7, TOTAL)]   # se solapan FADE s para el fundido
TXT = 13.0
JOBS = [(s, k) for s, a, b in SHOTS for k in range(int(a * FPS), int(b * FPS))]
smooth = lambda x: (lambda u: u * u * (3 - 2 * u))(np.clip(x, 0, 1))

# ================= montaje =================
def cutlogo(h):
    im = Image.open(f"{HERE}/logo.jpg").convert("RGB"); g = np.asarray(im).max(2) > 14; m = Image.fromarray((g * 255).astype(np.uint8)).convert("L")
    m = m.filter(ImageFilter.MaxFilter(3)); ImageDraw.floodfill(m, (5, 5), 128)                      # solo el negro de afuera
    a = Image.fromarray(((np.asarray(m) != 128) * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(5)).filter(ImageFilter.GaussianBlur(1)); im.putalpha(a)
    im = im.crop(a.point(lambda v: 255 * (v > 128)).getbbox()); return im.resize((round(im.width * h / im.height), h), Image.LANCZOS)

def text_layer(txt, font, size, fill, track=0):  # texto centrado en capa propia, con espaciado
    f = ImageFont.truetype(f"{HERE}/../fonts/{font}", size); w = sum(f.getlength(c) + track for c in txt) - track; im = Image.new("L", (W, int(size * 1.6))); d = ImageDraw.Draw(im); x = (W - w) / 2
    assert w < W - 80, "texto muy ancho"
    for c in txt: d.text((x, size * .15), c, font=f, fill=255); x += f.getlength(c) + track
    a = np.asarray(im, np.float32) / 255; y = np.linspace(0, 1, im.height)[:, None, None]
    stops = np.array(fill, float); col = np.stack([np.interp(y[..., 0], np.linspace(.12, .85, len(stops)), stops[:, c]) for c in range(3)], -1); return a, np.broadcast_to(col, (*a.shape, 3))

def grade(a):  # resplandor de las luces altas, contraste, viñeta
    s = Image.fromarray(np.clip(np.maximum(a - 175, 0) * 3.2, 0, 255).astype(np.uint8)).resize((W // 4, H // 4), Image.BILINEAR)
    for r, k in ((4, .26), (18, .22)): a = a + k * np.asarray(s.filter(ImageFilter.GaussianBlur(r)).resize((W, H), Image.BILINEAR), np.float32) * (1, .9, .72)
    yy, xx = np.mgrid[-1:1:H * 1j, -1:1:W * 1j]; return a * (1 - .32 * np.clip(np.hypot(xx * .75, yy * .85) - .45, 0, 1) ** 1.4)[..., None]

def over(a, layer, alpha, y):  # capa (alfa, color) sobre el cuadro
    m, col = layer; h = m.shape[0]; k = (m * alpha)[..., None]; a[y:y + h] = a[y:y + h] * (1 - k) + col * k

def sound(path):  # «Noche de paz» (1818, dominio público) en campanas suaves, colchón cálido, espuma y agua
    sr = 44100; n = int(TOTAL * sr); t = np.arange(n) / sr; out = np.zeros((n, 2)); rng = np.random.default_rng(7)
    def note(m, at, vol, dur=3.2, pan=0, kind="bell"):
        i = int(at * sr); k = min(n - i, int(dur * sr))
        if k <= 0: return
        u = np.arange(k) / sr; f = 440 * 2 ** ((m - 69) / 12)
        if kind == "bell": s = sum(a * np.sin(2 * np.pi * f * r * u) * np.exp(-u * d) for r, a, d in ((1, 1, 1.5), (2.0, .35, 2.4), (2.76, .22, 4), (5.4, .1, 8))) * np.minimum(u / .004, 1)
        else: s = sum(np.sin(2 * np.pi * f * (1 + c) * u + c * 900) + .3 * np.sin(4 * np.pi * f * (1 + c) * u) for c in (-.002, 0, .0023)) / 3 * np.minimum(u / 1.0, 1) * np.minimum((dur - u) / 1.0, 1)
        out[i:i + k] += s[:, None] * vol * np.array([1 - pan, 1 + pan])
    b = .62; q = .35                                              # un tiempo del 3/4
    mel = [(67, 0, 1.5), (69, 1.5, .5), (67, 2, 1), (64, 3, 3), (67, 6, 1.5), (69, 7.5, .5), (67, 8, 1), (64, 9, 3), (74, 12, 2), (74, 14, 1), (71, 15, 3), (72, 18, 2), (72, 20, 1), (67, 21, 3)]
    for m, a, d in mel: note(m + 12, q + a * b, .15, pan=.12); note(m, q + a * b, .05, pan=-.2)
    for a, ch in ((0, (48, 55, 64)), (6, (48, 55, 64)), (12, (43, 59, 65)), (18, (48, 55, 64))): [note(m, q + a * b - .3, .045, 6 * b + 1.2, kind="pad") for m in ch]
    for k, m in enumerate((84, 88, 91, 96, 100)): note(m, TXT + .12 * k, .06, 3.5, pan=.3 * (-1) ** k)   # brillo al aparecer el texto
    for k in range(int((TOTAL - 1) / b)):                                                                 # cascabeles
        i = int((q + k * b) * sr); u = np.arange(int(.16 * sr)) / sr; s = sum(np.sin(2 * np.pi * f * u) for f in (6100, 7350, 8420, 9730)) * np.exp(-u * 32) * (.010 if k % 3 else .018); out[i:i + len(s)] += s[:len(out) - i, None]
    F = np.fft.rfftfreq(n, 1 / sr); band = lambda lo, hi: np.fft.irfft(np.fft.rfft(rng.standard_normal(n)) * np.exp(-((np.log(F + 1) - np.log(math.sqrt(lo * hi))) / np.log(hi / lo) * 2) ** 2), n)
    norm = lambda s: s / np.abs(s).max(); foam = smooth((t - .4) / 1.5) * (1 - smooth((t - 8.6) / 1)); rinse = smooth((t - 9) / .6) * (1 - smooth((t - 11.6) / 1.2))
    crack = np.where(rng.random(n) > .9985, rng.standard_normal(n), 0); crack = np.convolve(crack, np.exp(-np.arange(60) / 12), "same")
    out += (norm(band(2500, 9000)) * .035 * foam + norm(crack) * .03 * foam + norm(band(900, 7000)) * .09 * rinse)[:, None]
    ir = rng.standard_normal((int(2.4 * sr), 2)) * np.exp(-np.arange(int(2.4 * sr)) / sr * 2.6)[:, None]; L = n + len(ir)   # reverberación
    wet = np.fft.irfft(np.fft.rfft(out, L, axis=0) * np.fft.rfft(ir, L, axis=0), L, axis=0)[:n]; out = out + wet / np.abs(wet).max() * np.abs(out).max() * .45
    out *= (np.minimum(t / .3, 1) * np.minimum((TOTAL - t) / 1.4, 1))[:, None]; out = np.clip(out / np.abs(out).max() * .8, -1, 1)
    import wave
    with wave.open(path, "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr); w.writeframes((out * 32767).astype("<i2").tobytes())

def post(k):
    t = k / FPS; act = [(s, a) for s, a, b in SHOTS if int(a * FPS) <= k < int(b * FPS)]
    ims = [np.asarray(Image.open(f"{DIR}/{s}_{k:04d}.png").convert("RGB").resize((W, H), Image.LANCZOS), np.float32) for s, _ in act]
    a = ims[0]
    if len(ims) > 1: a = a + (ims[1] - a) * float(smooth((t - act[1][1]) / FADE))
    a = grade(a); u = float(smooth((t - TXT + .3) / 1.1))
    if u > 0:
        a[:] *= (1 - .5 * u * np.exp(-((np.arange(H) - 770) / 300.) ** 2))[:, None, None]              # oscurece detrás del texto
        v = float(smooth((t - TXT) / .9)); y0 = 630; m, col = TITLE; sh = (np.arange(W)[None] + np.arange(m.shape[0])[:, None] * .5 - ((t - TXT - .7) / 1.3 * 1700 - 300)) / 70
        shine = np.exp(-sh ** 2)[..., None]; over(a, (GLOW, np.broadcast_to(np.array([255., 178, 70]), (*GLOW.shape, 3))), .55 * v, y0 - 60); over(a, (m, col + (np.array([255., 252, 240]) - col) * shine), v, y0 + round(14 * (1 - v)))
        over(a, RULE, float(smooth((t - TXT - .4) / .8)), 802); over(a, SUB, float(smooth((t - TXT - .6) / .9)), 826)
        w = float(smooth((t - TXT - .9) / .9)); lw, lh = LOGO.size; x, y = (W - lw) // 2, H - lh - 110; L = np.asarray(LOGO, np.float32); k_ = L[..., 3:] / 255 * w; a[y:y + lh, x:x + lw] = a[y:y + lh, x:x + lw] * (1 - k_) + L[..., :3] * k_
    a *= float(np.clip(t / .5, 0, 1) * np.clip((TOTAL - t) / .4, 0, 1)); return np.clip(a + np.random.default_rng(k).normal(0, 1.6, (H, W, 1)), 0, 255).astype(np.uint8).tobytes()

def layers():
    global TITLE, GLOW, SUB, RULE, LOGO
    TITLE = text_layer("¡FELIZ NAVIDAD!", "Cinzel-Bold.ttf", 104, [(255, 244, 200), (246, 203, 104), (190, 128, 40), (255, 226, 150)], 4); m = TITLE[0]; g = np.zeros((m.shape[0] + 120, W), np.uint8); g[60:-60] = m * 255
    GLOW = np.asarray(Image.fromarray(g).filter(ImageFilter.GaussianBlur(22)), np.float32) / 255
    SUB = text_layer("Gracias por confiar en nosotros", "CormorantGaramond-SemiBold.ttf", 62, [(255, 255, 255), (238, 243, 255)], 1); x = np.abs(np.arange(W) - W / 2) / 300; r = np.zeros((3, W)); r[:] = np.clip(1 - x, 0, 1); RULE = (r, np.broadcast_to(np.array([240., 200, 110]), (3, W, 3))); LOGO = cutlogo(300)

if __name__ == "__main__" and sys.argv[1] == "montar":
    DIR, out = sys.argv[2:4]; miss = [j for j in JOBS if not os.path.exists(f"{DIR}/{j[0]}_{j[1]:04d}.png")]; assert not miss, f"faltan {len(miss)} cuadros"
    layers(); wav = os.path.join(tempfile.mkdtemp(), "a.wav"); sound(wav)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", wav, "-af", "loudnorm=I=-16:TP=-1.5", "-c:v", "libx264", "-crf", "17", "-preset", "medium",
                           "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "44100", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    from multiprocessing import get_context
    with get_context("fork").Pool(4) as pool:
        for b in pool.imap(post, range(int(TOTAL * FPS)), chunksize=4): ff.stdin.write(b)
    ff.stdin.close(); sys.exit(ff.wait())

# ================= escena =================
import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True); SC = bpy.context.scene; COLL = SC.collection; RNG = np.random.default_rng(3)
def lin(h): return tuple(((c / 12.92) if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for c in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))) + (1,)
def mat(name, col, rough=.5, metal=0, coat=0, emit=0, trans=0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    for k, v in (("Base Color", lin(col)), ("Roughness", rough), ("Metallic", metal), ("Coat Weight", coat), ("Coat Roughness", .02), ("Transmission Weight", trans)): b.inputs[k].default_value = v
    if emit: b.inputs["Emission Color"].default_value = lin(col); b.inputs["Emission Strength"].default_value = emit
    m.cycles.emission_sampling = "NONE"; return m
def bump(m, scale, k, detail=2, kind="ShaderNodeTexNoise", dist=.01, rough=None):  # relieve; rough=(a,b) además varía la rugosidad
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; n = nt.nodes.new(kind); n.inputs["Scale"].default_value = scale; tc = nt.nodes.new("ShaderNodeNewGeometry"); nt.links.new(tc.outputs["Position"], n.inputs["Vector"])
    out = n.outputs["Distance"] if "Voronoi" in kind else n.outputs[0]
    if "Noise" in kind: n.inputs["Detail"].default_value = detail
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = k; bp.inputs["Distance"].default_value = dist; nt.links.new(out, bp.inputs["Height"]); nt.links.new(bp.outputs[0], b.inputs["Normal"])
    if rough: r = nt.nodes.new("ShaderNodeMapRange"); [setattr(r.inputs[i], "default_value", v) for i, v in ((1, .42), (2, .62), (3, rough[0]), (4, rough[1]))]; nt.links.new(out, r.inputs[0]); nt.links.new(r.outputs[0], b.inputs["Roughness"])
    return m
def mesh(name, V, F, m, sm=True):
    me = bpy.data.meshes.new(name); V = np.asarray(V, np.float32); F = np.asarray(F, np.int32); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel()); nf, c = F.shape
    me.loops.add(nf * c); me.loops.foreach_set("vertex_index", F.ravel()); me.polygons.add(nf); me.polygons.foreach_set("loop_start", np.arange(nf) * c); me.update(calc_edges=True)
    if sm: me.shade_smooth()
    o = bpy.data.objects.new(name, me); COLL.objects.link(o); me.materials.append(m); return o
def box(name, m, lo, hi):
    a, b = np.array(lo, float), np.array(hi, float); V = [[(a, b)[i][0], (a, b)[j][1], (a, b)[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)]; return mesh(name, V, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], m, False)
def sphere(n=10, r=6):  # esfera unitaria (V, F de triángulos)
    P = [(0, 0, 1)] + [(math.sin(p) * math.cos(a), math.sin(p) * math.sin(a), math.cos(p)) for p in np.linspace(0, math.pi, r + 1)[1:-1] for a in np.linspace(0, 2 * math.pi, n, endpoint=False)] + [(0, 0, -1)]
    F = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    for k in range(r - 2):
        for i in range(n): a, b = 1 + k * n + i, 1 + k * n + (i + 1) % n; F += [(a, a + n, b + n), (a, b + n, b)]
    e = 1 + (r - 2) * n; F += [(len(P) - 1, e + (i + 1) % n, e + i) for i in range(n)]; return np.array(P), np.array(F)
def many(name, m, P, S, n=8, r=5, N=None):  # muchas esferas en una malla; N = normal para achatarlas contra la superficie
    V, F = sphere(n, r); P, S = np.asarray(P, float), np.broadcast_to(np.asarray(S, float).reshape(-1, 1, 1), (len(P), 1, 1)); U = V[None] * S
    if N is not None: d = (U * N[:, None]).sum(2, keepdims=True); U = U - .55 * d * N[:, None]
    return mesh(name, (P[:, None] + U).reshape(-1, 3), (F[None] + np.arange(len(P))[:, None, None] * len(V)).reshape(-1, 3), m)
def noise(p, s, seed=0):  # ruido suave barato: suma de senos con direcciones fijas
    g = np.random.default_rng(seed); return sum(np.sin(p @ (g.normal(size=3) * s) + g.uniform(0, 6.3)) for _ in range(6)) / 3.5

# ---------- camioneta ----------
def truck():
    d = np.load(f"{HERE}/camioneta.npz"); P, F, C, cat = d["P"], d["F"], d["C"], [str(c) for c in d["cat"]]
    paint = mat("pintura", "#0b2a66", .3, .5, 1); nt = paint.node_tree; b = nt.nodes["Principled BSDF"]; lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs[0].default_value = .35; mx = nt.nodes.new("ShaderNodeValToRGB")
    mx.color_ramp.elements[0].color = lin("#0b2f82"); mx.color_ramp.elements[1].color = lin("#030f30"); nt.links.new(lw.outputs["Facing"], mx.inputs[0]); nt.links.new(mx.outputs[0], b.inputs["Base Color"])
    glass = mat("vidrio", "#04060a", .03); glass.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = .22; glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = .72
    M = dict(pintura=paint, vidrio=glass, cromo=mat("cromo", "#c9d1dc", .1, 1), llanta=mat("llanta", "#aab2bf", .18, 1, .5), goma=mat("goma", "#0b0b0c", .75), negro=mat("negro", "#08090c", .35), interior=mat("interior", "#1b1a1c", .7), faro=mat("faro", "#fff1d6", .1, .2, 1, emit=.8), rojo=mat("rojo", "#7a0508", .15, 0, 1, emit=.5))
    for i, c in enumerate(cat):
        f = F[C == i]; u, inv = np.unique(f, return_inverse=True); o = mesh(c, P[u], inv.reshape(-1, 3), M[c]); o.data.set_sharp_from_angle(angle=math.radians(32))
    p = os.path.join(tempfile.mkdtemp(), "escudo.png"); g = cutlogo(512); g.save(p); h = .27; w = h * g.width / g.height; e = mat("escudo", "#ffffff", .3, 0, 1); nt = e.node_tree; b = nt.nodes["Principled BSDF"]; i = nt.nodes.new("ShaderNodeTexImage"); i.image = bpy.data.images.load(p)
    nt.links.new(i.outputs[0], b.inputs["Base Color"]); nt.links.new(i.outputs[1], b.inputs["Alpha"]); o = mesh("escudo", [(-w / 2, -2.87, 1.02 - h / 2), (w / 2, -2.87, 1.02 - h / 2), (w / 2, -2.86, 1.02 + h / 2), (-w / 2, -2.86, 1.02 + h / 2)], [(0, 1, 2, 3)], e, False); o.data.uv_layers.new().data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1])
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons(P.tolist(), F.tolist()), np.array(cat)[C]
def cast(tri, O, d, ok=None):  # rayos paralelos contra la camioneta: puntos y normales de afuera
    bv, cat = tri; P, N = [], []; d = Vector(d)
    for o in O:
        p, n, i, _ = bv.ray_cast(Vector(o), d)
        if p is not None and (ok is None or cat[i] in ok): P.append(p); N.append(n if n.dot(d) < 0 else -n)
    return np.array(P).reshape(-1, 3), np.array(N).reshape(-1, 3)
def skin(tri, seed, top, side, front, ok=None):  # muestreo de la superficie desde arriba, los lados y el frente
    g = np.random.default_rng(seed); U = lambda n, a, b: g.uniform(a, b, (n, 3)); R = [cast(tri, U(top, (-1.05, -2.95, 4), (1.05, 3.3, 4)), (0, 0, -1), ok)]
    for x in (-3, 3): R.append(cast(tri, U(side, (x, -2.8, .5), (x, 3.2, 1.95)), (-np.sign(x), 0, 0), ok))
    R.append(cast(tri, U(front, (-.95, -5, .55), (.95, -5, 1.4)), (0, 1, 0), ok)); return np.concatenate([a for a, _ in R]), np.concatenate([b for _, b in R])

# ---------- espuma ----------
RIN = 9.0                                                       # empieza el retiro
class Foam:
    def __init__(s, tri):
        s.P, s.N = skin(tri, 11, 17000, 1500, 900, ("pintura", "vidrio", "negro", "cromo")); ok = (s.P[:, 1] < 1.15) | (s.P[:, 2] > 1.15); s.P, s.N = s.P[ok], s.N[ok]; g = np.random.default_rng(5); n = len(s.P)
        k = noise(s.P, 5, 1) + .55 * noise(s.P, 13, 2); s.top = s.N[:, 2] > .3; cover = np.clip(.62 + .45 * k, 0, 1.4)
        s.r = np.where(s.top, .034 + .05 * cover, .018 + .034 * np.clip(k, 0, 1.4)) * g.uniform(.85, 1.15, n); s.keep = np.where(s.top, k > -1.15, k > .35)
        s.lift = s.r * g.uniform(.1, .6, n) + np.where(s.top, .06 * np.clip(k, 0, 2) * g.random(n), 0); s.drift = noise(s.P, 3, 8)
        s.t0 = 1.1 + 2.2 * np.clip(np.hypot(s.P[:, 0], (s.P[:, 1] + 2.0) * .6) / 1.9, 0, 2.2) + .7 * g.random(n) + .5 * noise(s.P, 4, 4)        # crece desde el centro del capó
        s.t1 = RIN + .15 + 1.9 * np.clip((3.2 - s.P[:, 1]) / 6.1, 0, 1) + .35 * noise(s.P, 4, 6)                                                    # se retira desde atrás hacia adelante
        m = 170; s.fx = g.uniform((-.85, -2.7), (.85, -1.0), (m, 2)); s.land = np.sort(g.uniform(.7, 6.6, m)); s.fr = g.uniform(.022, .06, m); s.fz = cast(tri, [(x, y, 4) for x, y in s.fx], (0, 0, -1))[0][:, 2]
        s.sub = g.normal(0, 1, (m, 14, 3)); s.sr = g.uniform(.55, 1, (m, 14))
        s.me = bpy.data.meshes.new("espuma"); s.o = bpy.data.objects.new("espuma", s.me); COLL.objects.link(s.o); f = mat("espuma", "#dfe4ec", .5)
        s.m = bump(f, 110, .7, kind="ShaderNodeTexVoronoi", dist=.007); s.gn()
    def gn(s):
        g = bpy.data.node_groups.new("espuma", "GeometryNodeTree"); g.interface.new_socket("G", in_out="INPUT", socket_type="NodeSocketGeometry"); g.interface.new_socket("G", in_out="OUTPUT", socket_type="NodeSocketGeometry"); N, L = g.nodes, g.links
        i, o, mp, pv, vm, sm, st = (N.new(k) for k in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeMeshToPoints", "GeometryNodePointsToVolume", "GeometryNodeVolumeToMesh", "GeometryNodeSetShadeSmooth", "GeometryNodeSetMaterial"))
        at = N.new("GeometryNodeInputNamedAttribute"); at.data_type = "FLOAT"; at.inputs["Name"].default_value = "rad"; ra = next(x for x in at.outputs if x.enabled and x.type == "VALUE")
        for n in (pv, vm):
            if "Resolution Mode" in n.inputs: n.inputs["Resolution Mode"].default_value = "Size"
            else: n.resolution_mode = "VOXEL_SIZE"
        s.vox = [n.inputs["Voxel Size"] for n in (pv, vm)]; vm.inputs["Threshold"].default_value = .12; pv.inputs["Density"].default_value = 1; st.inputs["Material"].default_value = s.m
        # relieve de grumos sobre la malla ya unida
        sp, nz, nn, vmth, sub = (N.new(k) for k in ("GeometryNodeSetPosition", "ShaderNodeTexNoise", "GeometryNodeInputNormal", "ShaderNodeVectorMath", "ShaderNodeMath")); vmth.operation = "SCALE"; sub.operation = "MULTIPLY_ADD"; sub.inputs[1].default_value = .03; sub.inputs[2].default_value = -.013; nz.inputs["Scale"].default_value = 11; nz.inputs["Detail"].default_value = 3
        L.new(nz.outputs[0], sub.inputs[0]); L.new(nn.outputs[0], vmth.inputs[0]); L.new(sub.outputs[0], vmth.inputs["Scale"]); L.new(vmth.outputs[0], sp.inputs["Offset"])
        bl, ps = N.new("GeometryNodeBlurAttribute"), N.new("GeometryNodeInputPosition"); bl.data_type = "FLOAT_VECTOR"; s.blur = bl.inputs["Iterations"]; L.new(ps.outputs[0], next(x for x in bl.inputs if x.enabled and x.type == "VECTOR")); L.new(next(x for x in bl.outputs if x.enabled), sp.inputs["Position"])   # alisa la unión: crema, no palomitas
        for a, b in ((i, mp), (mp, pv), (pv, vm), (vm, sp), (sp, sm), (sm, st), (st, o)): L.new(a.outputs[0], b.inputs[0] if b is not sm else b.inputs[0])
        L.new(ra, mp.inputs["Radius"]); L.new(ra, pv.inputs["Radius"]); s.o.modifiers.new("gn", "NODES").node_group = g
    def set(s, t, shot):
        if shot in ("abre", "capo"): t = float(np.interp(t, [0, 4.7, 9.2], [.3, 2.15, 4.4]))          # cámara lenta mientras cae
        g = smooth((t - s.t0) / 1.3); u = np.clip((t - s.t1) / 1.1, 0, 1); r = s.r * g * (1 - u) ** .8 * s.keep; P = s.P + s.N * (s.lift * g * (1 - u))[:, None]
        P = P + np.stack([0 * u, -.28 * u * u, -.10 * u * u * (s.P[:, 2] > .5)], 1); side = ~s.top; P[side, 2] -= .035 * np.clip(t - s.t0[side], 0, 6) * (.5 + .5 * s.drift[side])   # resbala por los costados
        ok = r > .008; P, r = P[ok], r[ok]; h = s.land - t; f = (h > -.5) & (h < 3.2)                                                                                    # copos cayendo en cámara lenta
        if f.any() and t < RIN + 1:
            z = s.fz[f] + np.clip(h[f], 0, 9) * .62; q = np.clip(-h[f] / .5, 0, 1); c = np.stack([s.fx[f, 0] + .05 * np.sin(h[f] * 2 + s.fx[f, 1] * 9), s.fx[f, 1], z], 1); sq = np.stack([1 + q, 1 + q, 1 - .7 * q], 1)
            Q = c[:, None] + s.sub[f] * (s.fr[f, None, None] * .48) * sq[:, None]; P = np.concatenate([P, Q.reshape(-1, 3)]); r = np.concatenate([r, (s.fr[f, None] * s.sr[f] * (1 - .55 * q[:, None])).ravel()])
        if shot == "capo": ok = P[:, 1] < -.5; P, r = P[ok], r[ok]
        s.o.hide_render = len(P) < 5; s.me.clear_geometry(); s.me.from_pydata(P.tolist(), [], []); a = s.me.attributes.get("rad") or s.me.attributes.new("rad", "FLOAT", "POINT"); a.data.foreach_set("value", r.astype(np.float32)); s.me.update()
        s.blur.default_value = 11 if shot == "capo" else 6
        for v in s.vox: v.default_value = .0085 if shot == "capo" else .014

# ---------- patio ----------
class Yard:
    def __init__(s):
        floor = bump(mat("hormigón mojado", "#15181f", .3, 0, .0), 1.3, .12, 6, rough=(.03, .38)); mesh("piso", [(-30, -30, 0), (30, -30, 0), (30, 30, 0), (-30, 30, 0)], [(0, 1, 2, 3)], floor, False)
        wall, tile, steel, gold = mat("muro azul", "#1a3263", .45, .4), mat("cerámica", "#3a4a68", .2), mat("acero", "#2b3340", .3, .9), mat("dorado", "#c8963c", .3, 1)
        x = np.linspace(-12, 12, 481); dz = .06 * np.clip(np.sin(x * 14) * 2, -1, 1)
        for sd in range(3):                                                   # muros de plancha corrugada: fondo y dos lados
            P = np.array([[(a, 7.5 + d, z) for a, d in zip(x, dz)] for z in (0, 5.5)]).reshape(-1, 3)
            if sd: P = np.stack([(P[:, 1] + 3) * (1 if sd == 1 else -1), P[:, 0], P[:, 2]], 1)
            n = len(x); mesh("muro", P, [(i, i + 1, i + n + 1, i + n) for i in range(n - 1)], wall)
        box("zócalo", tile, (-12, 7.3, 0), (12, 7.4, 1.1)); box("viga", steel, (-7, 3.9, 3.5), (7, 4.1, 3.75)); [box("columna", steel, (x - .09, 3.9, 0), (x + .09, 4.1, 3.6)) for x in (-3.4, 3.4)]
        for x in (-2, 2): box("cortina", mat("portón", "#0f1a30", .35, .6), (x - 1.6, 7.2, 0), (x + 1.6, 7.35, 3)); box("marco", gold, (x - 1.7, 7.15, 3), (x + 1.7, 7.35, 3.08))
        G, L = [], []                                                         # ampolletas (posición, color, tamaño del desenfoque)
        gold_, warm, blue, white = (1, .42, .07), (1, .5, .13), (.12, .32, 1), (1, .72, .4)
        def add(p, c, r): G.append((*p, *c, r * RNG.uniform(.6, 1.25)))
        for a, b, sag in (((-7, 6.8, 4.6), (7, 6.8, 4.4), .7), ((-6.5, 5, 4.3), (3.4, 4, 3.6), .5), ((-3.4, 4, 3.6), (6.8, 5.5, 4.4), .6), ((-7, -4, 4.2), (-7, 6.5, 4.4), .7), ((7, -4, 4.2), (7, 6.5, 4.4), .7), ((-7, 1, 4.2), (7, 2.6, 4.3), .8), ((-7, -2.5, 4.4), (7, -1.5, 4.4), .8), ((-9.5, 7, 6.6), (9.5, 6.5, 6.2), .9), ((-9.5, 3, 6.4), (9.5, 7, 7.4), 1.0)):
            for u in np.linspace(0, 1, 22): p = np.array(a) * (1 - u) + np.array(b) * u; add(p - (0, 0, sag * 4 * u * (1 - u)), warm, .13)
        for x in (-3.4, 3.4):
            for k in range(30): add((x + .13 * math.cos(k * 1.1), 4 + .13 * math.sin(k * 1.1), .1 + k * .115), gold_, .1)
        pine = bump(mat("pino", "#0c2a18", .8), 9, 1, 4, dist=.2)
        for x, y, h in ((-4.9, 5.6, 3.6), (5.0, 5.8, 3.2), (-6, .6, 2.6), (-6.1, -3, 2.9), (2.2, 6.6, 2.9), (7.8, 4.4, 3.5), (-7.8, 4.2, 3.3), (-1.6, 6.7, 2.4), (8.3, .8, 3), (-8.3, 7, 3.8)):
            a = np.linspace(0, 2 * math.pi, 40, endpoint=False); V, F = [], []
            for k in range(5):
                z0, r0 = .35 + k * h * .17, (1 - k * .18) * h * .3; b = len(V); V += [(x + r0 * (1 + .13 * (i % 2)) * math.cos(q), y + r0 * (1 + .13 * (i % 2)) * math.sin(q), z0 - .05 * (i % 2)) for i, q in enumerate(a)] + [(x, y, z0 + h * .33)]; F += [(b + i, b + (i + 1) % 40, b + 40) for i in range(40)]
            mesh("pino", V, F, pine)
            for k in range(95): u = RNG.random() ** 1.4; q = RNG.uniform(0, 6.28); r = h * .32 * (1 - u) + .04; add((x + r * math.cos(q), y + r * math.sin(q), .4 + u * h * .95), (gold_, white, warm, blue)[RNG.choice(4, p=(.5, .2, .2, .1))], RNG.uniform(.07, .13))
            add((x, y, .45 + h), white, .2)
        s.G = np.array(G); lit = s.G[:, 3:6]
        for c in {tuple(q) for q in lit}: i = (lit == c).all(1); m = mat("luz", "#ffffff", emit=1); b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Emission Color"].default_value = (*c, 1); b.inputs["Emission Strength"].default_value = 60; o = many("ampolletas", m, s.G[i, :3], .028, 6, 4); o.visible_camera = False
        # discos de desenfoque: solo los ve la cámara, así no meten ruido
        m = bpy.data.materials.new("bokeh"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); o_, ad, tr, em, at = (nt.nodes.new("ShaderNode" + k) for k in ("OutputMaterial", "AddShader", "BsdfTransparent", "Emission", "Attribute")); at.attribute_name = "Col"; m.cycles.emission_sampling = "NONE"
        nt.links.new(at.outputs["Color"], em.inputs[0]); nt.links.new(tr.outputs[0], ad.inputs[0]); nt.links.new(em.outputs[0], ad.inputs[1]); nt.links.new(ad.outputs[0], o_.inputs[0]); em.inputs[1].default_value = 1
        n = len(s.G); s.K = 28; s.B = mesh("bokeh", np.zeros((n * s.K, 3)), np.arange(n * s.K).reshape(n, s.K), m, False); s.B.data.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); s.ph = RNG.uniform(0, 6.28, n)
        for k in ("visible_diffuse", "visible_glossy", "visible_transmission", "visible_shadow"): setattr(s.B, k, False)
        for x in (-1.15, 1.15): t = mat("tubo", "#fff0d8", emit=9); o = box("tubo", t, (x - .05, -3.2, 3.4), (x + .05, 2.6, 3.44)); o.visible_camera = False
    def set(s, t, eye):
        n = len(s.G); C = s.G[:, :3]; d = eye - C; D = np.linalg.norm(d, axis=1, keepdims=True); d = d / D; r = np.cross(d, (0, 0, 1)); r /= np.linalg.norm(r, axis=1, keepdims=True); u = np.cross(r, d); a = np.linspace(0, 2 * math.pi, s.K, endpoint=False)
        R = (s.G[:, 6:7] * np.clip(D / 9, .6, 1.4))[:, :, None]; P = (C + d * .4)[:, None] + R * (r[:, None] * np.cos(a)[None, :, None] + u[:, None] * np.sin(a)[None, :, None]); s.B.data.vertices.foreach_set("co", P.astype(np.float32).ravel())
        w = .75 + .45 * np.sin(t * 1.7 + s.ph); w *= np.clip((D[:, 0] - 2.5) / 2, 0, 1); col = np.concatenate([s.G[:, 3:6] * w[:, None] * .5, np.ones((n, 1))], 1); s.B.data.color_attributes["Col"].data.foreach_set("color", np.repeat(col, s.K, 0).astype(np.float32).ravel()); s.B.data.update()

class Drops:  # gotas sobre la pintura y gotas suspendidas
    def __init__(s, tri):
        water = mat("agua", "#ffffff", .0, trans=1); water.node_tree.nodes["Principled BSDF"].inputs["IOR"].default_value = 1.33; P, N = skin(tri, 21, 15000, 9000, 3500, ("pintura", "vidrio", "cromo")); g = np.random.default_rng(2)
        ok = noise(P, 7, 9) + g.normal(0, .5, len(P)) > .1; P, N = P[ok], N[ok]; s.o = many("gotas", water, P, .0022 + .0062 * g.random(len(P)) ** 3.2, 7, 4, N)
        n = 240; s.p = g.uniform((-1.4, -3.9, 0), (1.4, .6, 2.6), (n, 3)); s.v = g.uniform(.16, .4, n); s.V, F = sphere(8, 6); s.sz = (.0035 + .008 * g.random(n) ** 2)[:, None, None] * np.array([1, 1, 1.25]); s.n = n
        s.f = mesh("gotas al aire", np.zeros((n * len(s.V), 3)), (F[None] + np.arange(n)[:, None, None] * len(s.V)).reshape(-1, 3), water)
    def set(s, t):
        z = (s.p[:, 2] - s.v * t) % 2.6 + .1; P = s.p.copy(); P[:, 2] = z; s.f.data.vertices.foreach_set("co", (P[:, None] + s.V[None] * s.sz).astype(np.float32).ravel()); s.f.data.update(); s.f.hide_render = t > 13.6

def light(loc, tgt, power, col, sx, sy):
    l = bpy.data.lights.new("luz", "AREA"); l.energy = power; l.color = lin(col)[:3]; l.shape = "RECTANGLE"; l.size, l.size_y = sx, sy; o = bpy.data.objects.new("luz", l); COLL.objects.link(o); o.location = loc; o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); o.visible_camera = False

def setup():
    SC.render.engine = "CYCLES"; c = SC.cycles; c.device = "CPU"; c.samples = SPP; c.use_adaptive_sampling = True; c.adaptive_threshold = .04; c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = 4; c.diffuse_bounces = 1; c.glossy_bounces = 2; c.transmission_bounces = 3; c.transparent_max_bounces = 24; c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 4; c.sample_clamp_direct = 20; c.light_sampling_threshold = .02
    r = SC.render; r.resolution_x, r.resolution_y = RES; r.use_persistent_data = True; r.image_settings.file_format = "PNG"; SC.view_settings.view_transform = "AgX"; SC.view_settings.look = "AgX - Medium High Contrast"; SC.view_settings.exposure = .5
    w = bpy.data.worlds.new("w"); SC.world = w; w.use_nodes = True; b = w.node_tree.nodes["Background"]; b.inputs[0].default_value = lin("#1d3a78"); b.inputs[1].default_value = .22
    light((-4, 5.9, .35), (-4, 7.6, 2.6), 60, "#ff9a3c", 5, .3); light((4, 5.9, .35), (4, 7.6, 2.6), 60, "#ff9a3c", 5, .3); light((0, 0, 4.6), (0, 0, 0), 115, "#ffc880", 2.2, 6.5); light((-5.5, -4, 2.8), (0, -1.5, 1), 170, "#ffb45c", 1.0, 3.5); light((5.5, -1, 3), (0, -.5, 1), 190, "#5d92ff", 1.2, 4); light((-4, 5.5, 3.4), (0, 0, 1), 170, "#ffb050", 3, 1); light((3, -9.5, 3.4), (0, -2, .9), 200, "#ffe9cc", 4, 1.4); light((-7.5, -8.5, 3.6), (0, -.8, 1), 200, "#b9d0ff", 2, 4)
    cd = bpy.data.cameras.new("cam"); cd.sensor_fit = "VERTICAL"; cd.clip_start = .05; cam = bpy.data.objects.new("cam", cd); COLL.objects.link(cam); SC.camera = cam; cam.rotation_mode = "QUATERNION"; cd.dof.use_dof = True; return cam

def shoot(cam, shot, t):  # (azimut desde el frente, distancia, altura, blanco, ángulo vertical, diafragma) inicio → fin
    A = {"abre": ((50, 10.2, 1.5, (0, -.3, 1.55), 47, 1.6), (28, 9.0, 1.9, (0, -.6, 1.4), 47, 1.6)), "capo": ((38, 3.3, 2.5, (.05, -1.95, 1.4), 38, .9), (6, 3.1, 2.35, (0, -1.95, 1.42), 38, .9)),
         "lado": ((56, 4.9, 1.35, (.6, -1.9, 1.05), 42, .9), (76, 4.7, 1.25, (.75, -.5, 1.05), 42, .9)), "final": ((-38, 10.4, 1.0, (0, -.3, 2.0), 47, 1.8), (-27, 9.5, 1.05, (0, -.3, 1.98), 47, 1.8))}[shot]
    a, b = next((a, b) for s, a, b in SHOTS if s == shot); u = (t - a) / (b - a); f = lambda i: np.array(A[0][i], float) * (1 - u) + np.array(A[1][i], float) * u
    az = math.radians(f(0)); tg = f(3); e = tg + np.array([math.sin(az) * f(1), -math.cos(az) * f(1), 0]); e[2] = f(2); cam.location = e; q = Vector(tg - e); cam.rotation_quaternion = q.to_track_quat("-Z", "Y"); cam.data.angle = math.radians(f(4)); cam.data.dof.focus_distance = q.length - (.9 if shot in ("abre", "final") else .15); cam.data.dof.aperture_fstop = f(5) * .6; return e

if __name__ == "__main__":
    cam = setup(); tri = truck(); FO, YA, DR = Foam(tri), Yard(), Drops(tri)
    def render(shot, t, path): e = shoot(cam, shot, t); FO.set(t, shot); YA.set(t, e); DR.set(t); SC.render.filepath = path; bpy.ops.render.render(write_still=True)
    if sys.argv[1] == "still":
        if os.environ.get("CHICO"): SC.render.resolution_percentage = int(os.environ["CHICO"])
        for s, t, p in zip(sys.argv[2::3], sys.argv[3::3], sys.argv[4::3]): render(s, float(t), p)
    else:
        d = sys.argv[2]; a, n = (int(v) for v in sys.argv[3:5]) if len(sys.argv) > 4 else (0, 1); os.makedirs(d, exist_ok=True); SC.render.threads_mode = "FIXED"; SC.render.threads = max(1, os.cpu_count() // n)
        for s, k in JOBS[a::n]:
            p = f"{d}/{s}_{k:04d}.png"
            if not os.path.exists(p): render(s, k / FPS, p + ".tmp.png"); os.replace(p + ".tmp.png", p)
