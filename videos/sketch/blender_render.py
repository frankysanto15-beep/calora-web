"""«Pasión de Brownies» en 3D con Blender (Cycles por CPU). Tiempos, voces, cámara y rótulos vienen de frutinovela_render.py.
Requiere: python3 -m venv v && v/bin/pip install bpy pillow
Uso: python blender_render.py cuadros DIR [parte total]   (retomable: salta los que ya existen)
     python blender_render.py montar DIR salida.mp4 | python blender_render.py still SEG salida.png
Coordenadas: 100 px del dibujo 2D = 1 unidad; X derecha, Z arriba, la cámara mira desde -Y.
"""
import sys, os, math, subprocess, tempfile
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import frutinovela_render as fn
from frutinovela_render import sk, T0, T1, CRASH, KNEE, CARD0, CARD, END0, TOTAL, ramp, smooth, talk, line_at, mood_of

FPS, RES, SPP = 24, (608, 1080), 8
sin, cos, pi = math.sin, math.cos, math.pi

def source(k):  # cuadro que hay que renderizar para el cuadro k: los carteles van sobre una imagen fija
    t = k / FPS
    if t < T0[0] - .5: t = T0[0] - .4
    elif CARD0 <= t < CARD0 + CARD: t = CARD0 - .1
    elif t > END0: t = END0
    return int(t * FPS)
NF = int(TOTAL * FPS)

if __name__ == "__main__" and sys.argv[1] == "montar":
    d, out = sys.argv[2:4]
    need = sorted({source(k) for k in range(NF)}); miss = [k for k in need if not os.path.exists(f"{d}/{k:05d}.png")]
    assert not miss, f"faltan {len(miss)} cuadros"
    def post(k):
        im = Image.open(f"{d}/{source(k):05d}.png").convert("RGB").resize((fn.W, fn.H), Image.LANCZOS)
        return np.asarray(fn.finish(im, k / FPS)).tobytes()
    music = os.path.join(tempfile.mkdtemp(), "musica.wav"); fn.score(music); ins, fc = fn.audio_args(music)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{fn.W}x{fn.H}", "-r", str(FPS), "-i", "-", *ins,
                           "-filter_complex", fc, "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
                           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    from multiprocessing import get_context
    with get_context("fork").Pool(4) as pool:
        for b in pool.imap(post, range(NF), chunksize=4): ff.stdin.write(b)
    ff.stdin.close(); sys.exit(ff.wait())

import bpy
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene; COLL = SC.collection
Q = lambda x, y: ((x - 540) / 100, (1500 - y) / 100)

# ---------- materiales ----------
def lin(h): return tuple(((c / 12.92) if c <= .04045 else ((c + .055) / 1.055) ** 2.4) for c in (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))) + (1,)
def mat(name, col, rough=.45, metal=0, coat=0, sheen=0, emit=0, bump=0, bscale=8):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(col); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat; b.inputs["Coat Roughness"].default_value = .12; b.inputs["Sheen Weight"].default_value = sheen * .22; b.inputs["Sheen Tint"].default_value = lin(col)
    if emit: b.inputs["Emission Color"].default_value = lin(col); b.inputs["Emission Strength"].default_value = emit
    if bump:
        n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = bscale; bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump
        tc = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
        nt.links.new(n.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    return m
def vcol(m):  # color por vértice
    nt = m.node_tree; a = nt.nodes.new("ShaderNodeAttribute"); a.attribute_name = "Col"; nt.links.new(a.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"]); return m
def imgmat(name, pil, rough, scale=(1, 1), coat=0):
    p = os.path.join(TMP, name + ".png"); pil.save(p); m = mat(name, "#ffffff", rough, coat=coat); nt = m.node_tree
    i = nt.nodes.new("ShaderNodeTexImage"); i.image = bpy.data.images.load(p); mp = nt.nodes.new("ShaderNodeMapping"); tc = nt.nodes.new("ShaderNodeTexCoord")
    mp.inputs["Scale"].default_value = (*scale, 1); nt.links.new(tc.outputs["UV"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], i.inputs["Vector"])
    nt.links.new(i.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"]); return m
TMP = tempfile.mkdtemp()

# ---------- mallas ----------
def obj(me, name, m, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, me); COLL.objects.link(o); me.materials.append(m); o.location = loc
    if parent: o.parent = parent
    return o
def empty(name): o = bpy.data.objects.new(name, None); COLL.objects.link(o); return o
def grid(P, name, m, wrap=True, col=None, parent=None, loc=(0, 0, 0)):  # P[filas, columnas, 3]; wrap cierra las columnas
    nr, nc, _ = P.shape
    F = [(r * nc + c, r * nc + (c + 1) % nc, (r + 1) * nc + (c + 1) % nc, (r + 1) * nc + c) for r in range(nr - 1) for c in range(nc if wrap else nc - 1)]
    me = bpy.data.meshes.new(name); me.from_pydata(P.reshape(-1, 3).tolist(), [], F); me.shade_smooth()
    if col is not None:
        a = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.concatenate([col.reshape(-1, 3), np.ones((nr * nc, 1))], 1).astype(np.float32).ravel())
    return obj(me, name, m, parent, loc)
def setpts(o, P): o.data.vertices.foreach_set("co", np.asarray(P, np.float32).ravel()); o.data.update()
def ball(name, m, r=(1, 1, 1), loc=(0, 0, 0), parent=None, seg=40):
    me = bpy.data.meshes.new(name); import bmesh; bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1); bm.to_mesh(me); bm.free(); me.shade_smooth()
    o = obj(me, name, m, parent, loc); o.scale = r; return o
def box(name, m, size, loc, parent=None, bev=.08):
    import bmesh; me = bpy.data.meshes.new(name); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bev: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=4, profile=.5, affect="EDGES")
    bm.to_mesh(me); bm.free(); me.shade_smooth(); o = obj(me, name, m, parent, loc)
    w = o.modifiers.new("wn", "WEIGHTED_NORMAL"); w.keep_sharp = False; return o
def rings(path, rad, n=14):  # tubo: anillos perpendiculares al camino
    path = np.asarray(path, float); T = np.gradient(path, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9
    ref = np.where(np.abs(T[:, 1:2]) > .9, [[1., 0, 0]], [[0, 1., 0]]); A = np.cross(T, ref); A /= np.linalg.norm(A, axis=1, keepdims=True); B = np.cross(T, A)
    a = np.linspace(0, 2 * pi, n, endpoint=False); rad = np.broadcast_to(rad, len(path))[:, None, None]
    return path[:, None] + rad * (A[:, None] * np.cos(a)[None, :, None] + B[:, None] * np.sin(a)[None, :, None])
def curve(pts, n=20):  # Catmull-Rom
    p = np.asarray(pts, float); p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); out = []
    for u in np.linspace(0, len(p) - 3 - 1e-6, n):
        i = int(u); f = u - i; a, b, c, d = p[i:i + 4]
        out.append(.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f * f + (3 * b - a - 3 * c + d) * f ** 3))
    return np.array(out)
def capped(r, n):  # radio con puntas redondeadas
    u = np.linspace(0, 1, n); return r * np.clip(np.minimum(u, 1 - u) * 12, .02, 1) ** .5
class Tube:
    def __init__(s, name, m, r, n=20, parent=None): s.r, s.n = r, n; s.o = grid(np.zeros((n, 14, 3)), name, m, parent=parent)
    def set(s, pts): setpts(s.o, rings(curve(pts, s.n), capped(s.r, s.n)))
def lathe(name, m, prof, loc=(0, 0, 0), n=64, parent=None):
    a = np.linspace(0, 2 * pi, n, endpoint=False); P = np.array([[(r * cos(x), r * sin(x), z) for x in a] for r, z in prof]); return grid(P, name, m, loc=loc, parent=parent)
def torus(name, m, R, r, loc, rot=(0, 0, 0), parent=None):
    a = np.linspace(0, 2 * pi, 49)[:-1]; b = np.linspace(0, 2 * pi, 13)
    o = grid(np.array([[((R + r * cos(y)) * cos(x), (R + r * cos(y)) * sin(x), r * sin(y)) for x in a] for y in b]), name, m, loc=loc, parent=parent); o.rotation_euler = rot; return o

GOLD = mat("oro", "#e0a83a", .22, 1); INKM = mat("tinta", "#1c0f12", .5, sheen=.3); WHITE = mat("blanco", "#fbf7ee", .3); RED = mat("boca", "#5a0f1c", .5); LIP = mat("labio", "#8c2a35", .35, coat=.4)
TONGUE = mat("lengua", "#e8707c", .35, coat=.5); BLACK = mat("charol", "#141018", .12, coat=1); LIMB = mat("rama", "#7a531a", .6, bump=.3); GLOVE = mat("guante", "#f6efe0", .6)

def eyemat():
    m = mat("ojo", "#ffffff", .08, coat=1); nt = m.node_tree; N, L = nt.nodes, nt.links
    tc, sp, r = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeValToRGB"); L.new(tc.outputs["Object"], sp.inputs[0])
    mp = N.new("ShaderNodeMath"); mp.operation = "MULTIPLY"; mp.inputs[1].default_value = -1; L.new(sp.outputs["Y"], mp.inputs[0]); L.new(mp.outputs[0], r.inputs[0])
    e = r.color_ramp.elements; e[0].position = 0; e[0].color = lin("#fdfbf5"); e[1].position = .855; e[1].color = lin("#fdfbf5")
    for pos, c in ((.865, "#2c1608"), (.89, "#8a4f1c"), (.955, "#6a3610"), (.962, "#080405")): x = e.new(pos); x.color = lin(c)
    L.new(r.outputs[0], N["Principled BSDF"].inputs["Base Color"]); return m
EYE = eyemat()

# ---------- cara ----------
class Face:  # front(dx, dz) devuelve la Y de la superficie de la fruta en ese punto
    def __init__(s, parent, c, r, front, skin, bag=None, brow=INKM, lash=False):
        s.c, s.r, s.front = c, r, front; s.eyes, s.up, s.brow = [], [], []
        a, b = np.linspace(0, pi, 25), np.linspace(0, pi, 13)
        dome = np.array([[(cos(x) * sin(y) if 0 else cos(x), -sin(x) * cos(y), sin(x) * sin(y)) for y in b] for x in a])  # media esfera z>0
        for sd in (-1, 1):
            dx, dz = sd * .42 * r, .1 * r; er = .33 * r; at = (c[0] + dx, front(dx, dz) + .10 * r, c[1] + dz)
            e = ball("ojo", EYE, (er,) * 3, at, parent); s.eyes.append(e)
            u = grid(dome * 1.07, "parpado", skin, wrap=False, parent=parent, loc=at); u.scale = (er,) * 3; s.up.append(u)
            lo = grid(dome * 1.07, "bolsa", bag or skin, wrap=False, parent=parent, loc=at); lo.scale = (er,) * 3; lo.rotation_euler = (pi + math.radians(28 if bag else 48), 0, 0)
            s.brow.append(Tube("ceja", brow, .075 * r, 14, parent))
            if lash:
                for k in range(3): Tube("pest", INKM, .02 * r, 8, parent).set([(at[0] + sd * (.1 + .09 * k) * r, at[1] - .25 * r, at[2] + .27 * r - .05 * k * r), (at[0] + sd * (.2 + .14 * k) * r, at[1] - .34 * r, at[2] + .42 * r - .07 * k * r), (at[0] + sd * (.26 + .16 * k) * r, at[1] - .34 * r, at[2] + .5 * r - .07 * k * r)])
        s.lip = grid(np.zeros((40, 10, 3)), "labios", LIP, parent=parent); s.hole = grid(np.zeros((6, 39, 3)), "boca", RED, parent=parent)
        s.teeth = grid(np.zeros((6, 14, 3)), "dientes", WHITE, wrap=False, parent=parent); s.tong = grid(np.zeros((8, 16, 3)), "lengua", TONGUE, wrap=False, parent=parent)
    def set(s, m, mood, t, look=(0, 0), seed=0):
        r, (cx, cz) = s.r, s.c
        ph = (t + seed) % 3.1; bl = max(0, 1 - abs(ph - .08) / .08) if mood != "shock" else 0
        lid = {"shock": -80, "smug": -14, "worry": -42, "happy": -50}.get(mood, -40)
        size = 1.18 if mood == "shock" else 1
        inn, out = {"worry": (.72, .47), "shock": (.86, .78), "smug": (.5, .68), "happy": (.72, .62)}.get(mood, (.6, .56))
        for k, sd in enumerate((-1, 1)):
            for o in (s.eyes[k], s.up[k]): o.scale = (.33 * r * size,) * 3
            s.eyes[k].rotation_euler = (-look[1], 0, look[0]); s.up[k].rotation_euler = (math.radians(lid + (62 - lid) * bl), 0, 0)
            zz = [(.14, inn), (.42, max(inn, out) + .06), (.72, out)]
            s.brow[k].set([(cx + sd * x * r, s.front(sd * x * r, z * r) - .13 * r, cz + z * r) for x, z in zz])
        smile = {"happy": .2, "smug": .1, "calm": .06, "worry": -.09, "shock": 0}[mood]
        o = max(m, .95) if mood == "shock" else max(m, .5) if mood == "happy" else m
        o = min(max(o - .1, 0), 1.05); w = (.33 - .07 * o + (.12 if mood == "happy" else 0)) * r; h = .27 * o * r; mz = cz - .5 * r
        a = np.linspace(0, 2 * pi, 40); dx = w * np.cos(a); dz = np.where(np.sin(a) > 0, .55, 1) * h * np.sin(a) + smile * r * (np.cos(a) ** 2 * 1.3 - .5)
        fr = np.vectorize(s.front); Y = fr(dx, mz - cz + dz)
        edge = np.stack([cx + dx, Y - .015 * r, mz + dz], 1); setpts(s.lip, rings(edge, .036 * r, 10))
        c = edge[:-1].mean(0); ks = np.linspace(1, 0, 6)[:, None, None]
        H = c + (edge[None, :-1] - c) * ks; H[..., 1] = fr(H[..., 0] - cx, H[..., 2] - cz) - .012 * r; setpts(s.hole, H)
        def patch(o_, x0, z0, z1, off, nr, nc):  # tira curva pegada al interior de la boca
            u = np.linspace(-1, 1, nc); P = []
            for v in np.linspace(0, 1, nr):
                x = u * x0; z = z0 + (z1 - z0) * v + smile * r * ((x / w) ** 2 * 1.3 - .5); P.append(np.stack([cx + x, fr(x, mz - cz + z) - off, mz + z], 1))
            setpts(o_, P)
        vis = h > .06 * r; s.teeth.hide_render = s.tong.hide_render = not vis
        if vis: patch(s.teeth, w * .74, .33 * h, .12 * h, .03 * r, 6, 14); patch(s.tong, w * .5, -.82 * h, -.42 * h, .025 * r, 8, 16)

def melonmat(name, freq=7, squash=1):
    m = mat(name, "#6fbf45", .28, coat=.6); nt = m.node_tree; N, L = nt.nodes, nt.links
    tc, nz, sp = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeTexNoise"), N.new("ShaderNodeSeparateXYZ"); nz.inputs["Scale"].default_value = 3.2; nz.inputs["Detail"].default_value = 4
    L.new(tc.outputs["Object"], nz.inputs["Vector"]); L.new(tc.outputs["Object"], sp.inputs[0])
    def M(op, a, b):
        n = N.new("ShaderNodeMath"); n.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            elif v is not None: L.new(v, n.inputs[i])
        return n.outputs[0]
    ang = M("ARCTAN2", sp.outputs["X"], sp.outputs["Y"]); wob = M("MULTIPLY", M("SUBTRACT", nz.outputs["Fac"], .5), 4.2)
    f = M("ADD", M("MULTIPLY", M("SINE", M("ADD", M("MULTIPLY", ang, freq), wob), None), .5), .5)
    r = N.new("ShaderNodeValToRGB"); e = r.color_ramp.elements; e[0].position = .30; e[0].color = lin("#0f4a1e"); e[1].position = .52; e[1].color = lin("#86cf4e"); x = e.new(.40); x.color = lin("#2f8a34")
    L.new(f, r.inputs[0]); L.new(r.outputs[0], N["Principled BSDF"].inputs["Base Color"]); return m

# ---------- Guata (sandía) ----------
class Guata:
    X = -2.55
    def __init__(s):
        s.root = empty("guata"); s.root.location = (s.X, 0, 0); s.belly = empty("panza"); s.belly.parent = s.root; s.belly.location = (0, 0, 2.05)
        skin = melonmat("sandia"); LIGHT = mat("pulpa", "#a4d968", .35, coat=.4)
        ball("panza", skin, (2.65, 2.35, 2.25), parent=s.belly, seg=64)
        s.pud = ball("derrame", melonmat("sandia2", 9), (3.2, 2.9, .62), (0, -.35, .3), s.root, 64)
        ball("ombligo", INKM, (.11, .05, .07), (0, -2.27, -.62), s.belly)
        th = np.linspace(.42, 1.95, 30)                                 # saco: cáscara de la esfera abierta por delante
        P = np.array([[(2.78 * sin(a) * cos(p), 2.48 * sin(a) * sin(p), 2.36 * cos(a)) for p in np.linspace(-pi / 2 + g, 1.5 * pi - g, 60)] for a, g in zip(th, np.interp(th, [.42, 1.2, 1.95], [.16, .55, .95]))])
        vel = mat("terciopelo", "#6a2260", .7, sheen=1, bump=.12, bscale=30); j = grid(P, "saco", vel, wrap=False, parent=s.belly); q = j.modifiers.new("s", "SOLIDIFY"); q.thickness = .09
        for e in (0, -1): Tube("solapa", mat("raso", "#a03a80", .25, sheen=.5), .1, 30, s.belly).set(P[:, e] * 1.015)
        s.arms = [Tube("manga", vel, .42, 40, s.root) for _ in range(2)]; s.hands = [ball("mano", LIGHT, (.38, .34, .34), parent=s.root) for _ in range(2)]
        for sd in (-1, 1): ball("zapato", mat("cuero", "#4a1f14", .2, coat=.8), (.55, .8, .3), (sd * .95, -3.0, .3), s.root)
        torus("cadena", GOLD, .95, .075, (0, -.42, 4.18), (math.radians(20), 0, 0), s.root); ball("medalla", GOLD, (.24, .07, .24), (0, -1.55, 3.78), s.root)
        s.head = empty("cabeza"); s.head.parent = s.root
        ball("cabeza", skin, (1.4, 1.32, 1.3), parent=s.head, seg=64)
        Tube("tallo", mat("tallo", "#4f7a2c", .6, bump=.4), .12, 16, s.head).set([(0, 0, 1.2), (.03, 0, 1.55), (.22, -.05, 1.75), (.42, -.1, 1.72)])
        front = lambda x, z: -1.32 * math.sqrt(max(1 - (x / 1.4) ** 2 - (z / 1.3) ** 2, .04))
        s.face = Face(s.head, (0, .02), 1.14, front, LIGHT)
        for sd in (-1, 1):
            n = 18; c = curve([(sd * .02, front(0, -.27) - .1, -.27), (sd * .3, front(.3, -.3) - .13, -.24), (sd * .58, front(.58, -.42) - .1, -.42), (sd * .78, front(.78, -.28) - .08, -.24)], n)
            grid(rings(c, np.interp(np.linspace(0, 1, n), [0, .35, .8, 1], [.09, .15, .06, .01])), "bigote", INKM, parent=s.head)
    def set(s, t):
        m = talk("guata", t); i = line_at(t); mood = mood_of("guata", t)
        rum = ramp(t, T1[8] + .1, T1[8] + .4) * (1 - ramp(t, T0[9] - .1, T0[9] + .3)); w = rum * .07 * sin(t * 38) + .012 * sin(t * 2.4)
        s.belly.scale = (1 + w, 1 + w, 1 - w); s.pud.scale = (3.2 * (1 + 1.3 * w), 2.9 * (1 + w), .62 * (1 - w))
        s.head.location = (0, -.4, 5.25 + .05 * m + .02 * sin(t * 2.4)); up = i == 5 or CRASH[0] <= t < T0[7]
        s.head.rotation_euler = (.05 * m, .06 * sin(t * 1.3) + (.1 if i == 9 else 0), .12 * sin(t * .9) + (.14 if i in (3, 5) else 0))
        g = .35 * m * sin(t * 5)
        for k, sd in enumerate((-1, 1)):
            h = (sd * 2.75, -1.9, 1.5 + g * .5) if not (sd == 1 and i in (0, 3) and t < T1[i]) else (2.1, -2.9, 2.6 + g)
            s.arms[k].set([(sd * 1.75, -.3, 3.35), (sd * 2.85, -.9, 2.5), h]); s.hands[k].location = Vector(h) + Vector((0, -.2, -.05))
        s.face.set(m, mood, t, look=(.25 if i in (1, 3, 4, 5) else 0, .22 if i in (2, 3) else 0))

# ---------- Fideo (plátano) ----------
class Fideo:
    L = 3.95
    def __init__(s):
        s.root = empty("fideo"); s.b = empty("fcuerpo"); s.b.parent = s.root
        s.mid = lambda u: -.34 + .54 * sin(pi * u); s.hw = lambda u: .1 + .56 * sin(pi * min(max(u, 0), 1)) ** .55 * (1 - .38 * u)
        us = np.linspace(0, 1, 90); a = np.linspace(0, 2 * pi, 48, endpoint=False); rng = np.random.default_rng(4); sp = [(rng.uniform(0, 1), rng.uniform(0, 2 * pi), rng.uniform(.03, .075)) for _ in range(26)]
        P, C = np.zeros((90, 48, 3)), np.zeros((90, 48, 3)); Y, G, B, K = (np.array(lin(c)[:3]) for c in ("#ffdf24", "#9fae2c", "#6b3f12", "#d99a16"))
        for r, u in enumerate(us):
            rib = max(0, sin((u - .66) / .055 * pi)) * (.64 < u < .9)
            for c, x in enumerate(a):
                fr = max(0, -sin(x)); rad = s.hw(u) * (1 + .035 * cos(5 * x) - .05 * rib * fr)
                P[r, c] = (s.mid(u) + rad * cos(x), rad * sin(x), -u * s.L); k = Y + (K - Y) * (.75 * rib * fr + .25 * (cos(5 * x) > .93))
                k = k + (G - k) * max(0, 1 - min(u, 1 - u) / .09) * .7
                d = min(math.hypot((u - q) * 3, min(abs(x - w), 2 * pi - abs(x - w)) * .5) / z for q, w, z in sp)
                k = k + (B - k) * smooth((1.15 - d) / .4) * (.85 if not (.18 < u < .52 and fr > .5) else 0); C[r, c] = k
        grid(P, "platano", vcol(mat("platano", "#ffdf24", .38, coat=.35, bump=.05)), col=C, parent=s.b)
        Tube("cabo", LIMB, .11, 12, s.b).set([(s.mid(0), 0, -.12), (s.mid(0) - .02, 0, .2), (s.mid(0) + .06, 0, .46)]); ball("punta", INKM, (.1, .1, .08), (s.mid(1), 0, -s.L), s.b)
        cx, cu = s.mid(.32), .32; cz = -cu * s.L
        def front(x, z):
            u = min(max(cu - z / s.L, .02), .98); q = (cx + x - s.mid(u)) / s.hw(u); return -s.hw(u) * math.sqrt(max(1 - q * q, .05))
        s.face = Face(s.b, (cx, cz), .68, front, mat("parp", "#f0bd22", .4), bag=mat("ojera", "#a5724a", .5))
        by, bz = front(0, -.24 * s.L) - .06, -.555 * s.L; bow = mat("corbatin", "#a01830", .35, sheen=.6)
        for sd in (-1, 1):
            n = 8; grid(np.array([[(cx + sd * x, by - .02 + .07 * sin(q), bz + (.06 + .5 * x) * cos(q)) for q in np.linspace(0, 2 * pi, 16, endpoint=False)] for x in np.linspace(0, .38, n)]), "corb", bow, parent=s.b)
        ball("nudo", bow, (.08, .09, .09), (cx, by - .03, bz), s.b)
        s.legs = [Tube("pierna", LIMB, .06, 20, s.root) for _ in range(2)]; s.arms = [Tube("brazo", LIMB, .055, 20, s.root) for _ in range(2)]
        s.hands = [ball("guante", GLOVE, (.15, .13, .15), parent=s.root) for _ in range(2)]; s.shoes = [ball("zap", mat("rojo", "#8b1d2a", .15, coat=1), (.2, .36, .15), parent=s.root) for _ in range(2)]
        drop = mat("lagrima", "#7fd0ff", .05, coat=1, emit=.25); s.tears = [ball("lag", drop, (.07, .07, .1), parent=s.b, seg=16) for _ in range(8)]; s.cx, s.cz, s.front = cx, cz, front
    def pos(s, t): x, y = sk.fideo_pos(t); X, Z = Q(x, y); return X, -1.3, Z
    def set(s, t):
        m = talk("fideo", t); i = line_at(t); mood = mood_of("fideo", t); X, Y, Z = s.pos(t); fly = smooth(Z / 2); s.root.location = (X, Y, Z)
        s.b.location = (0, 0, 5.5 + .03 * m); s.b.rotation_euler = (.05 * m, .05 * sin(t * 1.9) * (1 + fly), .1 * sin(t * 1.1) - .1); hip = 5.5 - s.L + .2
        sw = .22 * sin(t * 2) * fly; up = mood == "shock" or mood == "worry" and m > .1
        for k, sd in enumerate((-1, 1)):
            f = (sd * .2 + sw, .25 * fly * sin(t * 2.6 + sd), .15); s.legs[k].set([(sd * .1 - .1, 0, hip), (sd * .22 + sw * .5, -.12 * fly, hip * .5), f]); s.shoes[k].location = (f[0] + sd * .05, f[1] - .15, f[2])
            sx = s.mid(.52) + sd * s.hw(.52) * .85; sz = 5.5 - .52 * s.L; sh = .05 * sin(t * 22 + sd) * up
            h = (sx + sd * .28, -.75, sz + 1.0 + sh) if up else (sx + sd * .38, -.35 - .3 * m, sz - 1.15 + .5 * m)
            s.arms[k].set([(sx, 0, sz), (sx + sd * .55, -.2, sz - .25 if up else sz - .55), h]); s.hands[k].location = h
        for k, o in enumerate(s.tears):
            o.hide_render = i != 7; u = (t * 1.5 + (k // 2) / 4) % 1; sd = k % 2 * 2 - 1; x, z = sd * (.3 + .2 * u), -.02 - 1.5 * u * u; o.location = (s.cx + x, s.front(min(max(x, -.5), .5), z) - .3 - .25 * u, s.cz + z)
        s.face.set(m, mood, t, look=((-.35 if i in (2, 3) else .4 if i >= 7 else 0), (-.3 if i == 3 else 0)), seed=1.4)

# ---------- Zanca (piña: solo canillas) ----------
class Zanca:
    def __init__(s):
        s.leg, s.parts = [], []; nz, na = 420, 72; z = np.linspace(1.55, 21, nz); a = np.linspace(0, 2 * pi, na, endpoint=False); ZZ, AA = np.meshgrid(z, a, indexing="ij")
        R = np.interp(z, [1.5, 4, 8, 12.65, 15, 21], [.3, .4, .47, .5, .5, .56])[:, None]
        p, q = 6 * AA + ZZ * 5.2, 6 * AA - ZZ * 5.2; d = np.abs(np.sin(p / 2)) * np.abs(np.sin(q / 2)); R = R * (1 + .13 * d ** .5); tip = (d > .93)[..., None]
        s.P = np.stack([R * np.cos(AA), R * np.sin(AA), ZZ], -1) + 0.0; s.P[..., 0] += .05 * tip[..., 0] * np.cos(AA); s.P[..., 1] += .05 * tip[..., 0] * np.sin(AA)
        A, B, D = (np.array(lin(c)[:3]) for c in ("#7a3f0c", "#ffae2b", "#5a2c0a")); g = np.clip(d ** .5 * 1.35, 0, 1)[..., None]; col = A + (B - A) * g; col = np.where(tip, D, col)
        m = vcol(mat("pina", "#f2a93b", .42, coat=.3)); leaf = mat("hoja", "#3f8f35", .4, coat=.3); s.zz = z
        for sd, x0 in ((-1, 3.4), (1, 4.6)):
            s.leg.append(grid(s.P, "canilla", m, col=col)); f = empty("pie"); s.parts.append((sd, x0, f))
            lathe("calcetin", mat("media", "#f3efe4", .85, bump=.3, bscale=40), [(.3, .35), (.34, .6), (.31, 1.1), (.34, 1.5), (.4, 1.62), (.36, 1.7), (.28, 1.68)], parent=f)
            for zz in (1.25, 1.42): torus("raya", mat("lila", "#8a5fd0", .8), .325, .035, (0, 0, zz), parent=f)
            for k in range(11):
                an = k * 2 * pi / 11; h = .75 + .25 * (k % 2); c, s_ = cos(an), sin(an)
                Pp = curve([(c * .3, s_ * .3, 1.6), (c * .5, s_ * .5, 1.6 + h * .5), (c * .85, s_ * .85, 1.6 + h)], 10); grid(rings(Pp, np.linspace(.13, .008, 10), 8), "hoja", leaf, parent=f)
            ball("zapato", BLACK, (.42, .85, .36), (0, -.38, .33), f)
        s.kn = []
        for k in range(2):
            e = empty("rodilla"); ball("rodilla", mat("piel", "#ffbe4d", .35, coat=.5), (.74, .66, .74), parent=e); s.kn.append((e, Face(e, (0, .02), .66, lambda x, z: -.66 * math.sqrt(max(1 - (x / .74) ** 2 - (z / .74) ** 2, .05)), mat("pk", "#f5a637", .4))))
    def set(s, t):
        m = talk("zanca", t); knee = ramp(t, T0[8] + 4.4, KNEE) * (1 - ramp(t, T1[8] + .2, T1[8] + .8)); dr = ramp(t, T0[10], T0[10] + 1.5)
        for k, (sd, x0, f) in enumerate(s.parts):
            off = knee * .14 * sin(t * 23 + sd) + dr * .42 * sin(t * 2.2 + sd * .4); lift = .16 * m if sd == 1 else 0
            P = s.P.copy(); P[..., 0] += x0 + off * np.clip((s.zz - 1.5) / 11, 0, 1.4)[:, None] ** 1.5; P[..., 1] -= .8; P[..., 2] += lift; setpts(s.leg[k], P); f.location = (x0, -.8, lift)
            f.rotation_euler = (0, 0, sd * .22); e, face = s.kn[k]; pop = smooth((t - KNEE + .1) / .25) * (1 - smooth((t - T1[8] - .3) / .3)); e.scale = (max(pop, .001),) * 3; e.location = (x0 + off * 1.0, -.95, 12.65)
            for o in e.children_recursive: o.hide_render = pop < .01
            if pop > .01: face.set(m, "happy", t, look=(-sd * .3, 0), seed=k)

# ---------- salón ----------
class Room:
    def __init__(s):
        im = Image.new("RGB", (512, 768), "#7a1430"); d = ImageDraw.Draw(im)
        for ox, oy in ((0, 0), (512, 0), (0, 768), (512, 768), (256, 384)):
            for f, c in ((1, "#94233f"), (.72, "#7a1430"), (.5, "#a5344a")): d.polygon([(ox + f * 170 * sin(q) * (1 + .25 * cos(4 * q)), oy - f * 270 * cos(q) * (1 + .18 * cos(6 * q))) for q in np.linspace(0, 2 * pi, 80)], fill=c)
        def plane(name, m, pts):
            me = bpy.data.meshes.new(name); me.from_pydata(pts, [], [(0, 1, 2, 3)]); uv = me.uv_layers.new(); uv.data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1]); return obj(me, name, m)
        W = 22; plane("pared", imgmat("damasco", im, .55, (14, 8)), [(-W, 5, 0), (W, 5, 0), (W, 5, 24), (-W, 5, 24)])
        rng = np.random.default_rng(1); fl = Image.new("RGB", (1024, 1024)); d = ImageDraw.Draw(fl)
        for r in range(16):
            for c in range(-1, 3):
                x, y = c * 512 + (r * 197) % 512, r * 64; v = rng.uniform(.8, 1.15); base = tuple(int(q * v) for q in (120, 62, 34)); d.rectangle([x, y, x + 511, y + 63], fill=base, outline=(45, 20, 12), width=2)
                for _ in range(9): yy = y + rng.integers(4, 60); d.line([(x + 4, yy), (x + 508, yy + rng.integers(-5, 6))], fill=tuple(int(q * .88) for q in base), width=1)
        plane("piso", imgmat("madera", fl, .22, (5, 6), coat=.3), [(-W, -45, 0), (W, -45, 0), (W, 5, 0), (-W, 5, 0)])
        wood = mat("caoba", "#3c1610", .3, coat=.4); box("zocalo", wood, (44, .2, 2.4), (0, 4.95, 1.2)); box("moldura", GOLD, (44, .3, .14), (0, 4.88, 2.45), bev=.04)
        for k in range(-7, 8): box("panel", wood, (2.3, .12, 1.6), (k * 2.9, 4.84, 1.25))
        # ventanal
        x0, x1, z0, z1 = -5.0, -.9, 6.6, 12.2; plane("noche", mat("noche", "#141d52", .9, emit=.7), [(x0, 4.9, z0), (x1, 4.9, z0), (x1, 4.9, z1), (x0, 4.9, z1)]); ball("luna", mat("luna", "#fff2c0", .9, emit=3), (.62, .1, .62), (-2.2, 4.82, 10.9))
        for k, (x, z) in enumerate(rng.uniform((x0 + .3, z0 + .5), (x1 - .3, z1 - .3), (14, 2))): ball("estrella", mat("est", "#ffffff", .9, emit=4), (.03,) * 3, (x, 4.85, z), seg=8)
        for x in (x0, (x0 + x1) / 2, x1): box("marco", GOLD, (.2, .3, z1 - z0), (x, 4.75, (z0 + z1) / 2), bev=.05)
        for z in (z0, (z0 + z1) / 2, z1): box("marco", GOLD, (x1 - x0 + .2, .3, .2), ((x0 + x1) / 2, 4.75, z), bev=.05)
        cur = mat("cortina", "#a01228", .65, sheen=1)
        for sd, x in ((1, x0 - .6), (-1, x1 + .6)):
            P = [[(x + sd * u * (1.75 - .95 * math.exp(-((z - 7) / 1.6) ** 2)), 4.25 + .2 * sin(u * 26), z) for u in np.linspace(0, 1, 90)] for z in np.linspace(2.5, 13, 40)]; grid(np.array(P), "cortina", cur, wrap=False)
            torus("lazo", GOLD, .45, .07, (x + sd * .4, 4.2, 7)).scale = (1, .6, 1)
        Tube("barra", GOLD, .13, 20).set([(x0 - 1.1, 4.2, 13.05), (-3, 4.2, 13.05), (x1 + 1.1, 4.2, 13.05)])
        for x in (x0 - 1.2, x1 + 1.2): ball("bola", GOLD, (.25,) * 3, (x, 4.2, 13.05))
        # sofá
        tq = mat("sofa", "#125a58", .6, sheen=1, bump=.08, bscale=25); box("asiento", tq, (8.6, 2.6, 1.3), (-1.6, 3.0, 1.35), bev=.35); box("respaldo", tq, (8.6, .9, 3.6), (-1.6, 4.0, 3.0), bev=.4)
        for x in (-6, 2.8): box("brazo", tq, (1.0, 2.8, 2.5), (x, 3.0, 1.9), bev=.42)
        for k in range(6):
            for r in range(2): ball("boton", GOLD, (.09, .06, .09), (-5 + k * 1.35, 3.53, 3.3 + r * .8), seg=16)
        # retrato de la tía, una pera
        X, Z = Q(695, 500); Z += .3
        for w, h, dy, m in ((2.9, 3.6, .3, GOLD), (2.35, 3.05, .42, mat("lienzo", "#24453a", .8))): box("cuadro", m, (w, dy, h), (X, 4.95, Z), bev=.1 if m is GOLD else 0)
        e = empty("tia"); e.location = (X, 4.7, Z); e.scale = (1, .45, 1); pear = mat("pera", "#b9c93c", .4, coat=.4, bump=.05)
        pr = [(max(.001, r), z) for r, z in ((0, -1.15), (.5, -1.08), (.78, -.75), (.8, -.35), (.62, .1), (.47, .5), (.4, .8), (.25, 1.02), (0, 1.08))]; c = curve([(r, 0, z) for r, z in pr], 50); lathe("pera", pear, [(max(q[0], .001), q[2]) for q in c], parent=e)
        Tube("cabito", LIMB, .05, 8, e).set([(0, 0, 1.0), (.03, 0, 1.2), (.1, 0, 1.33)])
        Face(e, (0, .38), .46, lambda x, z: -math.sqrt(max((.62 - .28 * z) ** 2 - x * x, .02)), pear, lash=True).set(0, "smug", 1)
        # lámpara
        lx, lz = .3, 15.6; Tube("cadena", GOLD, .06, 10).set([(lx, 1, 24), (lx, 1, 20), (lx, 1, lz)]); lathe("cuerpo", GOLD, [(.001, -.5), (.25, -.35), (.45, 0), (.2, .3), (.12, .8), (.001, .9)], (lx, 1, lz)); torus("aro", GOLD, 2.2, .08, (lx, 1, lz + .1))
        bulb = mat("vela", "#ffd58a", .5, emit=9); cry = mat("cristal", "#dfeaff", .05, coat=1)
        for k in range(10):
            an = k * 2 * pi / 10; c, s_ = cos(an), sin(an); Tube("brazo", GOLD, .05, 12).set([(lx, 1, lz), (lx + c * 1.2, 1 + s_ * 1.2, lz - .45), (lx + c * 2.2, 1 + s_ * 2.2, lz + .1)])
            lathe("vela", WHITE, [(.1, .1), (.1, .65), (.001, .66)], (lx + c * 2.2, 1 + s_ * 2.2, lz), 16); ball("llama", bulb, (.09, .09, .2), (lx + c * 2.2, 1 + s_ * 2.2, lz + .87), seg=16); ball("gota", cry, (.09, .09, .18), (lx + c * 2.2, 1 + s_ * 2.2, lz - .25), seg=12)
        # alfombra y bandeja
        lathe("alfombra", mat("alfombra", "#7d1230", .95, sheen=.6, bump=.4, bscale=60), [(.001, .05), (5.6, .05), (5.7, .0)], (0, -3.4, 0), 96).scale = (1, .62, 1); torus("ribete", mat("ribete", "#d9a441", .8), 5.0, .07, (0, -3.4, .05)).scale = (1, .62, .5)
        sil = mat("plata", "#dfe4ea", .14, 1); s.tx, s.ty = 1.45, -4.3; lathe("bandeja", sil, [(.001, .1), (1.15, .1), (1.4, .24), (1.46, .26), (1.42, .18), (1.1, .04)], (s.tx, s.ty, 0))
        choc = mat("brownie", "#4a2413", .6, coat=.15, bump=.6, bscale=9); s.br = box("brownie", choc, (.85, .85, .5), (s.tx, s.ty, .37), bev=.08); s.br.rotation_euler = (0, 0, .5)
        for k in range(16): r, an = rng.uniform(.3, 1.05), rng.uniform(0, 2 * pi); ball("miga", choc, (rng.uniform(.03, .08),) * 3, (s.tx + r * cos(an), s.ty + r * sin(an), .15), seg=8)
        s.rope = Tube("cuerda", mat("cuerda", "#f3ead2", .8), .045, 40)
    def set(s, t, fid):
        u = smooth((t - T1[1] - .1) / .35); X, Y, Z = fid.pos(t)            # el brownie vuela a la boca de Fideo
        s.br.location = np.array((s.tx, s.ty, .37)) * (1 - u) + np.array((X - .1, Y - .9, Z + 3.9)) * u + (0, 0, 1.2 * sin(pi * u)); s.br.scale = (max(1 - .75 * u, .01),) * 3; s.br.hide_render = u >= 1
        k = ramp(t, T1[3] - .6, T1[3] + .1); s.rope.o.hide_render = k <= .02
        if k > .02:
            a, b = np.array((-1.6, -3.2, .45)), np.array((X + .2 + .22 * sin(t * 2), Y - .1, Z + .1)); s.rope.set([a + (b - a) * v + np.array((.5, 0, -.3)) * sin(pi * v) for v in np.linspace(0, k, 8)])

def light(kind, loc, tgt, power, col, size):
    l = bpy.data.lights.new("luz", kind); l.energy = power; l.color = lin(col)[:3]; l.size = size; o = bpy.data.objects.new("luz", l); COLL.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

def setup():
    c = SC.cycles if hasattr(SC, "cycles") else None; SC.render.engine = "CYCLES"; c = SC.cycles; c.device = "CPU"; c.samples = SPP; c.use_adaptive_sampling = True; c.adaptive_threshold = .1; c.adaptive_min_samples = 4; c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = 3; c.diffuse_bounces = 1; c.use_light_tree = False; c.light_sampling_threshold = .05; c.use_fast_gi = True; c.fast_gi_method = "REPLACE"; c.ao_bounces_render = 1; c.glossy_bounces = 2; c.transmission_bounces = 0; c.caustics_reflective = c.caustics_refractive = False; c.sample_clamp_indirect = 3
    r = SC.render; r.resolution_x, r.resolution_y = RES; r.use_persistent_data = True; r.image_settings.file_format = "PNG"
    SC.view_settings.view_transform = "AgX"; SC.view_settings.look = "AgX - Medium High Contrast"; SC.view_settings.exposure = .35
    w = bpy.data.worlds.new("w"); SC.world = w; w.light_settings.distance = 6; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = lin("#b98a9a"); w.node_tree.nodes["Background"].inputs[1].default_value = .35
    light("AREA", (-9, -15, 19), (-1, 0, 5), 3600, "#ffdcae", 7); light("AREA", (11, -13, 8), (1, 0, 5), 1100, "#ffb3c4", 8); light("AREA", (6, 3.5, 19), (0, -1, 5), 1500, "#ffcf80", 4); light("AREA", (-3, -2, 21), (-1, 3, 6), 900, "#ffd9a0", 6)
    cd = bpy.data.cameras.new("cam"); cd.sensor_fit = "VERTICAL"; cd.angle = math.radians(36); cam = bpy.data.objects.new("cam", cd); COLL.objects.link(cam); SC.camera = cam; cam.rotation_mode = "QUATERNION"
    cd.dof.use_dof = True; return cam

def shoot(cam, t):
    cx, cy, z = fn.camera(t); i = line_at(t); crash = CRASH[0] <= t < T0[7] - .2
    if T1[8] + .1 < t < T0[9] - .2: cx += 8 * sin(t * 60); cy += 8 * cos(t * 47)
    X, Z = Q(cx, cy); h = 19.2 / z; D = h / 2 / math.tan(math.radians(18)); wide = z < 1.3
    ox, oz = (0, .1) if wide else (.16, .03) if X < -1 else (-.14, .02) if i not in (4, 6, 8) or crash else (-.16, -.07)
    if wide: Z -= .6; X = 0
    elif t >= CRASH[2] and crash or i == 6 and not crash: ox, oz, Z = -.05, .5, 1.0          # picado: se ve la bandeja vacía
    elif i in (4, 8): Z = max(Z, 3.4)
    tgt = Vector((X, -1, Z)); loc = tgt + Vector(((ox + .025 * sin(t * .8)) * D, -D, oz * D)); loc.z = max(loc.z, .9)
    cam.location = loc; cam.rotation_quaternion = (tgt - loc).to_track_quat("-Z", "Y"); cam.data.dof.focus_distance = (tgt - loc).length - (1 if X < -1 else .8); cam.data.dof.aperture_fstop = 1.2 if wide else .16

if __name__ == "__main__":
    cam = setup(); G, F, Zn, R = Guata(), Fideo(), Zanca(), Room()
    for m in bpy.data.materials: m.cycles.emission_sampling = "NONE"             # velas y luna brillan sin costar rayos
    def render(t, path):
        G.set(t); F.set(t); Zn.set(t); R.set(t, F); shoot(cam, t); SC.render.filepath = path; bpy.ops.render.render(write_still=True)
    if sys.argv[1] == "still":
        for t, p in zip(sys.argv[2::2], sys.argv[3::2]): render(float(t), p)
    else:
        d = sys.argv[2]; a, n = (int(v) for v in sys.argv[3:5]) if len(sys.argv) > 4 else (0, 1); os.makedirs(d, exist_ok=True); SC.render.threads_mode = "FIXED"; SC.render.threads = max(1, os.cpu_count() // n)
        for k in sorted({source(k) for k in range(NF)})[a::n]:
            p = f"{d}/{k:05d}.png"
            if not os.path.exists(p): render(k / FPS, p + ".tmp.png"); os.replace(p + ".tmp.png", p)
