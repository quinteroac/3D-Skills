"""Maid gatita: modelo limpio, rig y físicas.  blender -b --python-exit-code 1 --python scripts/build.py -- [--mesh]   -> maid.blend

Medidas en metros. px(x), pz(y) convierten píxeles de ref/front.png (1536x2688) a X/Z del modelo.
"""
import os, sys, math
import numpy as np
import bpy
from mathutils import Vector
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.environ.get("CHARKIT", ""), R + "/../../skills/character-turntable-to-blender/tools/blender", R + "/../../tools/blender"]   # charkit.py: desde proyectos/ o desde examples/
import charkit as ck
from charkit import *
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MESH_ONLY = "--mesh" in ARGS
K = .000685; FLOOR = 2550; CX = 770
px = lambda x: (x - CX) * K
pz = lambda y: (FLOOR - y) * K
sc = ck.reset(); rng = np.random.default_rng(7)
C_BODY, C_CLOTH, C_HAIR, C_ACC, C_PHYS = (coll(n) for n in ("Cuerpo", "Ropa", "Pelo", "Accesorios", "Fisicas")); C_PHYS.hide_render = True

# ------------------------------------------------------------------ materiales
BLUE, BLUE_S, HAIR, HAIR_S = "A3CFF0", "7C9FD8", "6FB1F2", "5577C6"
PINK, PINK_S, HOT, HOT_S = "FF86C0", "D9609F", "F2568F", "C2376F"
WHITE, WHITE_S, SKIN, SKIN_S = "FFFBFD", "D3C7E2", "FBD9CD", "E59AA4"
m_dress = toon("Vestido", BLUE, BLUE_S); m_white = toon("Blanco", WHITE, WHITE_S, threshold=.42); m_skin = toon("Piel", SKIN, SKIN_S, threshold=.30)
m_hair = toon("Pelo", HAIR, HAIR_S, threshold=.30, gloss=.0); m_pink = toon("Pelo rosa", PINK, PINK_S, threshold=.30); m_hot = toon("Rosa", HOT, HOT_S, gloss=.8, gloss_color="FFC4DC", threshold=.25)
m_hat = toon("Gorro", "A9D2F3", "7FA6DC", threshold=.30); m_hatpink = toon("Gorro rosa", "FF7DB6", "DB5A98", threshold=.25); m_nose = toon("Nariz gorro", "C24A7C", "9A3563")
m_shoe = toon("Zapato", "A5B6FA", "7C88D8", gloss=.6, gloss_color="DCE4FF"); m_metal = toon("Metal", "D7DCE8", "9298B0", gloss=1); m_nail = toon("Uñas", "5DB2EA", "3F86C6", gloss=1)
m_yellow = toon("Amarillo", "F7F08A", "D6C255"); m_dark = flat("Tinta", "3A2A44"); m_line = flat("Linea", "1D1C38"); m_fold = flat("Pliegue", "8E86B8"); m_sky = toon("Celeste", "86CDEB", "5BA3CF")
_f = lambda n: R + f"/tex/{n}.png"
_mix = [(_f("face_" + e), e) for e in ("smile", "blink") if os.path.exists(_f("face_" + e))]
m_face = toon("Cara", SKIN, tex=_f("face"), tint="F0C0C4", threshold=.06, mixes=_mix)


def stripes():
    """Rayas de las medias leídas de la ilustración a lo largo del eje de la pierna."""
    im = bpy.data.images.load(R + "/ref/front.png"); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(h, w, 4)[::-1]
    z = np.linspace(.085, .652, 1024); x = table(LEG, z)[:, 0]; c = a[(FLOOR - z / K).astype(int).clip(0, h - 1), (CX - x / K).astype(int)]
    blue = np.convolve((c[:, 0] < .75).astype(float), np.ones(15) / 15, "same") > .5; out = np.ones((1024, 8, 4), np.float32); hx = lambda s: [int(s[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    out[:, :, :3] = np.where(blue[:, None, None], hx("9CD0F4"), hx(WHITE)); t = bpy.data.images.new("medias", 8, 1024); t.pixels.foreach_set(out.ravel()); t.pack(); bpy.data.images.remove(im); return t


# ------------------------------------------------------------------ cuerpo
#        z      xc     yc     semiancho semifondo   (secciones de la malla de Pixal3D)
LEG = [(.085, .061, .040, .027, .034), (.150, .061, .042, .0265, .035), (.210, .0655, .0445, .0255, .031), (.270, .070, .0445, .031, .037), (.330, .075, .0425, .041, .047), (.390, .076, .0365, .046, .049), (.450, .072, .0165, .0428, .0465), (.510, .0645, .0075, .0415, .047),
       (.570, .0675, .0065, .047, .055), (.630, .074, .002, .0545, .060), (.690, .0775, .000, .063, .067), (.750, .080, .000, .072, .075), (.82, .080, .000, .076, .078)]
TORSO = [(1.004, 0, -.006, .087, .061), (1.030, 0, -.008, .086, .059), (1.055, 0, -.011, .093, .063), (1.085, 0, -.013, .095, .066), (1.120, 0, -.014, .098, .070), (1.165, 0, -.010, .102, .072), (1.205, 0, -.002, .104, .067),
         (1.240, 0, .007, .102, .057), (1.262, 0, .010, .090, .050), (1.279, 0, .011, .068, .045), (1.292, 0, .011, .048, .041), (1.304, 0, .010, .038, .037)]
HIPS = [(.790, 0, .000, .146, .080), (.840, 0, .000, .146, .083), (.900, 0, .000, .128, .078), (.960, 0, .000, .102, .067), (1.004, 0, .000, .086, .058)]
SH, EL, WR = np.array([.098, .014, 1.221]), np.array([.221, .025, 1.059]), np.array([.345, .027, .893])
HIP, KNEE, ANK = np.array([.080, .006, .880]), np.array([.066, .002, .490]), np.array([.061, .040, .115])

leg = loft(LEG, 28, steps=60); p_leg = Part(*[leg.V[leg.V[:, 2] > -1], leg.F, leg.UV])
skin_leg = loft([r for r in LEG if r[0] >= .551], 28, steps=26)
S0 = np.linspace(.085, .652, 80); q = table(LEG, S0); sock = loft([(z, *r[:2], r[2] + .0014, r[3] + .0014) for z, r in zip(S0, q)], 28)
top = table(LEG, .652)[0]; a = superellipse(28); sock_top = torus((0, 0, 0), 1, .0001); ring = np.c_[top[0] + a[:, 0] * (top[2] + .001), top[1] + a[:, 1] * (top[3] + .001), np.full(28, .649)]
sock_rim = sheet(np.array([ring * [1, 1, 1], ring + np.c_[a * .0035, np.full(28, .000)], ring + np.c_[a * .0035, np.full(28, .006)], ring + np.c_[a * .0005, np.full(28, .007)]]), True)
FT = [(-.112, .012, .012), (-.100, .030, .026), (-.075, .0395, .036), (-.045, .0405, .050), (-.015, .037, .074), (.015, .033, .100), (.045, .030, .106), (.066, .022, .075), (.073, .008, .03)]


def arch(rows, z0, n=15, hf=1.0, wf=1.0, grow=0.0, xc=.060, steps=30, clip=None):
    """Medio túnel a lo largo del pie: filas (y, semiancho, alto)."""
    y = np.linspace(rows[0][0], rows[-1][0], steps); r = table(rows, y); G = []; t = np.linspace(0, math.pi, n)
    for yy, (w, h) in zip(y, r):
        H = (h * hf if clip is None else min(h * hf, clip(yy))) + grow; W = w * wf + grow; G.append(np.r_[np.c_[xc + np.sign(np.cos(t)) * np.abs(np.cos(t)) ** .8 * W, np.full(n, yy), z0 + np.sin(t) ** .8 * H], [[xc - W * .9, yy, z0 - .001], [xc + W * .9, yy, z0 - .001]]])
    return sheet(np.array(G), True, (True, True))


def sole2d(grow=0.0, y0=-.125, y1=.080):
    y = np.linspace(-.120 - grow, .076 + grow, 40); w = table([(-.120, .0), (-.114, .020), (-.100, .034), (-.070, .0435), (-.040, .0435), (0, .037), (.040, .034), (.066, .026), (.076, .0)], y / (1 + grow * 8))[:, 0] + grow * .5
    P = np.r_[np.c_[.060 + w, y], np.c_[.060 - w, y][::-1]]; P[:, 1] = P[:, 1].clip(y0, y1); return P


def prism(P2, z0, z1, bev=.004):
    c = P2.mean(0); f = lambda s, z: np.c_[c + (P2 - c) * s, np.full(len(P2), z)]; return sheet(np.array([f(.95, z0), f(1, z0 + bev), f(1, z1 - bev), f(.97, z1)]), True, (True, True))


sole = join([prism(sole2d(), .026, .047), prism(sole2d(0, -.125, .012), 0, .040), prism(sole2d(0, .024, .080), 0, .040)])
foot = arch([(y, w * (.94 if y < .02 else .82), h) for y, w, h in FT[:-2]] + [(.058, .014, .07), (.062, .006, .04)], .045, hf=.93)
OPEN = [(-.125, .06), (-.050, .055), (-.040, .046), (-.030, .032), (.030, .034), (.055, .058), (.080, .062)]
shoe = arch(FT, .045, grow=.0035, clip=lambda y: float(table(OPEN, y)[0, 0]))
fs = Surface(arch(FT, .045, grow=.0045)); t_ = np.radians(np.linspace(-112, 112, 23))
band = strap([(.060 + .043 * math.sin(a), -.002 - .006 * max(0, math.cos(a)), .062 + .060 * math.cos(a)) for a in t_], .014, fs, .002, .003, out=lambda p: (p[0] - .060, 0, p[2] - .06), n=26)
bk = badge(heart2d(), (0, 0), .0125, Surface(sheet([[(-1, 0, -1), (1, 0, -1)], [(-1, 0, 1), (1, 0, 1)]])), .004, 0, hole=.55).rot("X", -28).rot("Z", 38).move((.094, -.016, .104))
FOOTROT = lambda p: Part(p.V * [1, 1.06, 1] + [0, .014, 0], p.F, p.UV, p.M).rot("Z", 5, (.061, .040, 0))

# manos: caja de palma + dedos fundidos, en ejes locales (X hacia los dedos, Y hacia el pulgar, Z dorso)
def hand():
    P = [tube([(-.018, 0, 0), (.0, 0, 0), (.022, .001, .001), (.045, .0, .001), (.060, -.001, .000)], [.0155, .0165, .0215, .0235, .019], [.0125, .0115, .0115, .0105, .008], (0, 0, 1), 18, 2.5)]; N = []
    for y, l, sp in ((.0165, .056, 7), (.0055, .062, 1.5), (-.0058, .057, -4), (-.0160, .045, -11)):
        s, c = math.sin(math.radians(sp)), math.cos(math.radians(sp)); f = [(.046, y * .9, .001), (.060 + .2 * l * c, y + .2 * l * s, .002), (.060 + .6 * l * c, y + .6 * l * s, .000), (.060 + l * c, y + l * s, -.006)]
        P.append(tube(f, [.0068, .0066, .0060, .0046], None, (0, 0, 1), 12)); N.append(ellipsoid(np.array(f[-1]) * [1, 1, 1] + [-.0042 * c, -.0042 * s, .0030], (.0062, .0040, .0028), 12, 8))
    f = [(.006, .010, -.002), (.022, .026, -.004), (.040, .037, -.006), (.054, .043, -.008)]; P.append(tube(f, [.0095, .0085, .0070, .0050], None, (0, 0, 1), 12)); N.append(ellipsoid((.0505, .0422, -.0042), (.0060, .0040, .0028), 12, 8))
    return join(P), join(N)


d = unit(WR - EL); w_ = unit(np.cross(np.cross(d, [0, -1, 0]), d)); nrm = np.cross(d, w_); nrm = nrm if nrm[0] > 0 else -nrm
tw = math.radians(28); w2 = w_ * math.cos(tw) - nrm * math.sin(tw); n2 = nrm * math.cos(tw) + w_ * math.sin(tw); BASIS = np.stack([d, w2, n2])
hp, hn = hand(); HAND, NAIL = Part(hp.V @ BASIS + WR + d * .012, hp.F, hp.UV), Part(hn.V @ BASIS + WR + d * .012, hn.F, hn.UV)

# ------------------------------------------------------------------ cabeza
#         z     semiancho  y_frente y_centro y_detrás
HEAD = [(1.3095, .002, -.066, -.058, -.050), (1.3125, .012, -.0735, -.056, -.040), (1.318, .0205, -.0775, -.050, -.026), (1.326, .031, -.080, -.042, -.010), (1.337, .0455, -.082, -.030, .012), (1.349, .0590, -.0835, -.020, .036), (1.361, .0690, -.0845, -.010, .064),
        (1.378, .0785, -.0855, .000, .090), (1.404, .0885, -.0845, .010, .108), (1.428, .0945, -.0870, .014, .118), (1.456, .1000, -.0900, .016, .124), (1.496, .1010, -.0880, .018, .124), (1.535, .0900, -.0730, .020, .110), (1.565, .0640, -.0440, .022, .080), (1.582, .0280, -.0060, .024, .046), (1.585, .001, .022, .024, .026)]


def head_at(z, a, grow=0.0):
    """Punto de la cabeza a la altura z y ángulo a (0 = frente, +90° = su izquierda)."""
    r = table(HEAD, z); s, c = np.sin(a), np.cos(a); w, f, m, b = r[:, 0] + grow, r[:, 1] - grow, r[:, 2], r[:, 3] + grow
    P = 2.25; k = (np.abs(s) ** P + np.abs(c) ** P) ** (-1 / P); return np.stack([w * s * k, np.where(c > 0, m - (m - f) * c * k, m - (b - m) * c * k), np.broadcast_to(z, np.shape(k))], -1)


zs = np.r_[np.linspace(1.3095, 1.33, 9), np.linspace(1.334, 1.50, 48), np.linspace(1.51, 1.585, 14)]; ang = np.linspace(-math.pi, math.pi, 97)[:-1]
G = np.array([head_at(np.full(96, z), ang) for z in zs]); g_ = np.exp(-(G[..., 0] / .0065) ** 2 - ((G[..., 2] - 1.377) / np.where(G[..., 2] > 1.377, .016, .006)) ** 2) * (G[..., 1] < 0); G[..., 1] -= .0085 * g_
FK = 4.124e-4 * 900 / 2048; head = sheet(G, True, (True, True)); FC, FCX = 1816, 1032                     # escala y mentón de tex/face.png
head.UV = np.stack([(head.V[:, 0] / (FK * .955) + FCX) / 2048, 1 - (FC - (head.V[:, 2] - 1.3095) / FK) / 2048], 1); back = head.V[:, 1] > .02; head.UV[back] = [.5, .95]
ear = join([ellipsoid((.0, .0, .0), (.0085, .0175, .031), 18, 12), torus((.006, -.002, .002), .0145, .0030, "X", 20, 6, squash=1.0)]).scale((1, .9, 1)).rot("Y", 12).rot("Z", 18).move((.0915, .010, 1.392)); ear_in = ellipsoid((.0985, .005, 1.392), (.0035, .009, .017), 14, 10)
neck = tube([(0, .014, 1.365), (0, .012, 1.335), (0, .010, 1.300), (0, .010, 1.270)], [.028, .0275, .030, .036], [.030, .029, .031, .036], (0, -1, 0), 24)

# ------------------------------------------------------------------ gorro
def hat(t, a, grow=0.0):
    t, a = np.broadcast_arrays(np.asarray(t, float), np.asarray(a, float)); r = (1 - np.clip(t, 0, 1) ** 2.7) ** (1 / 2.7) * (1 + .055 * np.sin(np.clip(t, 0, 1) * math.pi)) ; z0 = 1.476 + .0635 * np.cos(a)
    return np.stack([(.1165 * r + grow) * np.sin(a), .017 - (.127 * r + grow) * np.cos(a), z0 + (1.610 + grow - z0) * t], -1)


ha = np.linspace(-math.pi, math.pi, 73)[:-1]; dome = sheet(np.array([hat(t, ha) for t in np.r_[np.linspace(0, .9, 22), .94, .97, .985, .996]]), True, (False, True))
brim = tube(np.vstack([hat(.0, ha), hat(.0, ha[:1])]), .0045, .0065, up=np.vstack([unit(hat(0, ha, .01) - hat(0, ha)), unit(hat(0, ha[:1], .01) - hat(0, ha[:1]))]), seg=10, cap=(False, False)).move((0, 0, .003))
band_l = seam([hat(.232, a, .0052) for a in np.radians(np.linspace(86, 274, 60))], .0003); band_h = sheet(np.array([hat(t, ha, g) for t, g in ((.0, .001), (.02, .0050), (.21, .0055), (.235, .001))]), True)
HAT = Surface(dome)


def cat_ear(s=1.0, off=0.0, depth=.024):
    b0, b1, tip = np.array([.034, -.006, 1.594]), np.array([.1030, .004, 1.540]), np.array([.0895, .000, 1.632]); c = (b0 + b1 + tip) / 3; b0, b1, tip = (c + (v - c) * s for v in (b0, b1, tip)); G = []
    for t in np.r_[np.linspace(0, .80, 12), .86, .90, .93, .95]:
        l, r = b0 + (tip - b0) * t, b1 + (tip - b1) * t; m, h = (l + r) / 2, (r - l) / 2; round_ = 1 - .25 * max(0, t - .8) / .2; q_ = superellipse(20, 1.7); G.append(m + np.outer(q_[:, 0], h) * round_ + np.c_[np.zeros(20), q_[:, 1] * depth * (1 - t) ** .7 + off, np.zeros(20)] + [0, 0, 0])
    return sheet(np.array(G), True, (False, True))


e_out, e_in = cat_ear(), cat_ear(.74, -.0125, .016)
face_hat = [badge(turn2d(ellipse2d(.0150, .0110), 6), (-.0118, 1.5675), 1, HAT, .004, .001, dome=.6), badge(turn2d(ellipse2d(.0150, .0110), -6), (.0118, 1.5675), 1, HAT, .004, .001, dome=.6)]
eyes_hat = [badge(turn2d(ellipse2d(.0075, .0050), s * -18), (s * -.0365, 1.5815), 1, HAT, .003, .001) for s in (1, -1)]; nose_hat = badge(ellipse2d(.0065, .0033), (0, 1.5775), 1, HAT, .0075, .001); eyes_hat = [p_.scale((1, 1, 1)) for p_ in eyes_hat]

# ------------------------------------------------------------------ pelo
cap_a = np.radians(np.linspace(44, 316, 71)); lowz = lambda a: np.interp(np.degrees(a), [44, 58, 72, 88, 108, 140, 180, 220, 252, 272, 288, 302, 316], [1.44, 1.400, 1.392, 1.418, 1.400, 1.352, 1.345, 1.352, 1.400, 1.418, 1.392, 1.400, 1.44])
scalp = sheet(np.array([[head_at(np.array([lowz(a) + (1.56 - lowz(a)) * t]), np.array([a]), .0065 + .004 * math.sin(math.pi * min(1, t * 1.4)))[0] for a in cap_a] for t in np.linspace(0, 1, 18)]))
def shell(x, z, off=0.0):
    """Superficie del flequillo: elipse por delante de la frente."""
    w = .1135 + off; return (x, .014 - (float(np.interp(z, [1.29, 1.36, 1.42, 1.49, 1.55], [.098, .108, .118, .128, .118])) + off) * math.sqrt(max(.02, 1 - (x / w) ** 2)), z)


out_h = lambda p: unit(np.array([p[0], p[1] - .014, 0.0]))
def bang(pts, w, off=0.0, m=0, tip=4.0, thick=.13, **k): P = np.array([shell(x, z, off) for x, z in pts]); return lock(P, w, thick, np.array([out_h(p) for p in P]), root=.8, tip=tip, M=m, **k)


under = sheet(np.array([[shell(x * (.75 + .25 * t), 1.552 - (.118) * t, -.004) for x in np.linspace(-.088, .034, 26)] for t in np.linspace(0, 1, 12)]))
BANGS = [under, bang([(-.050, 1.545), (-.066, 1.49), (-.069, 1.424)], .034, .001, blunt=True), bang([(-.034, 1.55), (-.046, 1.49), (-.0485, 1.4205)], .030, .003, blunt=True), bang([(-.014, 1.552), (-.024, 1.49), (-.0285, 1.4185)], .021, .0052, 1, blunt=True),
         bang([(.000, 1.553), (-.003, 1.49), (-.0035, 1.4165)], .042, .0032, blunt=True), bang([(.010, 1.553), (.020, 1.49), (.0245, 1.4185)], .020, .0054, 1, blunt=True), bang([(.018, 1.55), (.031, 1.50), (.0350, 1.428)], .012, .0015, tip=3),
         bang([(.024, 1.545), (.052, 1.505), (.078, 1.44), (.080, 1.37)], .046, .003, tip=2.4), bang([(.050, 1.535), (.082, 1.48), (.090, 1.40), (.078, 1.330)], .044, .001, tip=2.0)]
for s in (-1, 1):
    BANGS += [bang([(s * .078, 1.522), (s * .0905, 1.485), (s * .0935, 1.43), (s * .086, 1.36), (s * .050, 1.288)], .040, .004, tip=1.6), bang([(s * .068, 1.524), (s * .082, 1.485), (s * .083, 1.44), (s * .075, 1.39), (s * .050, 1.366)], .026, .006, tip=1.5), bang([(s * .084, 1.505), (s * .0915, 1.45), (s * .086, 1.39), (s * .070, 1.335), (s * .042, 1.311)], .028, .006, tip=1.5)]
TB = np.array([.112, .046, 1.497])                                    # nacimiento de las coletas
for s in (-1, 1):
    for a0, z0, z1 in ((178, 1.348, 1.47), (160, 1.350, 1.475), (142, 1.354, 1.48), (124, 1.372, 1.488), (106, 1.400, 1.495)):
        a_ = np.radians(np.linspace(a0, 84, 5)) * s; z_ = np.linspace(z0, z1, 5) + [0, .008, .012, .006, 0]; P = np.array([head_at(np.array([z]), np.array([a]), .012)[0] for a, z in zip(a_, z_)]); BANGS.append(lock(P, .036, .10, np.array([out_h(p) for p in P]), root=.35, tip=5, belly=.5))
for a0 in (-28, -10, 9, 27): P = np.array([head_at(np.array([z]), np.array([math.pi + math.radians(a0)]), .010 - i * .003)[0] for i, z in enumerate((1.40, 1.355, 1.328))]); BANGS.append(lock(P, .026, .14, (0, 1, 0), tip=1.4))
#        x     y      z     semi x  semi y
TAIL = np.array([(.104, .044, 1.490, .020, .022), (.124, .048, 1.522, .029, .028), (.150, .056, 1.522, .034, .032), (.167, .064, 1.480, .037, .034), (.172, .070, 1.410, .040, .035), (.171, .078, 1.340, .047, .036), (.175, .087, 1.250, .055, .039), (.188, .100, 1.170, .054, .042),
                 (.212, .115, 1.080, .054, .046), (.236, .128, .990, .060, .050), (.251, .137, .900, .062, .048), (.267, .134, .810, .055, .048), (.281, .128, .730, .050, .047), (.281, .117, .660, .049, .040), (.268, .111, .590, .034, .031), (.236, .108, .530, .018, .018), (.196, .106, .492, .006, .008)])
def tail():
    N = 160; S = curve(TAIL, N); _, SX, NY = transport(S[:, :3], (1, 0, 0), from_end=False) if False else transport(S[:, :3], (1, 0, .2), from_end=True); L = []
    def strand(phi, rho, t0, t1, w, m=0, curl=0.0, th=.42, late=.55, lift=0.0):
        """phi: posición alrededor de la coleta (0 = fuera, 90° = frente), rho: distancia al eje, curl: apertura de la punta."""
        n = 64; u = np.linspace(0, 1, n); t = (t0 + (t1 - t0) * u) * (N - 1); at = lambda A: np.stack([np.interp(t, np.arange(N), A[:, k]) for k in range(A.shape[1])], 1); c, sx, ny = at(S), at(SX), at(NY)
        o = sx * (math.cos(phi) * (c[:, 3] * rho + lift))[:, None] + ny * (math.sin(phi) * (c[:, 4] * rho + lift))[:, None]; e = smooth(u, .72, 1.0) * u ** 3; P = c[:, :3] + o + (sx * math.cos(phi) + ny * math.sin(phi)) * (curl * e)[:, None]
        up = unit(sx * math.cos(phi) + ny * math.sin(phi)); prof = c[:, 3] / S[:, 3].max(); W = w * (.30 + .70 * prof) * smooth(u, -.10 if t0 == 0 else -.012, .12) * np.maximum(1 - np.clip((u - late) / (1 - late), 0, 1) ** 1.7, .008) * (.70 + .30 * np.sin(u * 13 + phi * 2.3) if m and t0 < .1 else 1); L.append(tube(P, W / 2, W * th, up, 12, 1.6, M=m))
    strand(0, 0, 0, .90, .092, th=.40, late=.6)
    for i, (f, t1, cu) in enumerate(((20, .97, .012), (70, .93, .004), (120, 1.0, -.006), (165, .90, .020), (215, .96, .006), (265, .99, .0), (315, .92, .012))): strand(math.radians(f), .62, 0, t1, .076, curl=cu, th=.25)
    for f, t1, w in ((48, .97, .021), (102, .99, .015), (250, 1.0, .023), (296, .97, .015)): strand(math.radians(f), .86, .055, t1, w, 1, .004, .20, .6, .0075)
    for f, t0, t1, w, m, cu in ((150, .60, .94, .040, 1, .030), (200, .64, .90, .034, 0, .034), (175, .70, .98, .030, 1, .024), (100, .66, 1.0, .034, 1, .010), (10, .62, 1.0, .036, 0, .012)): strand(math.radians(f), .80, t0, t1, w, m, cu, .24, .35, .002)
    return join(L)
TAILP = tail()

# ------------------------------------------------------------------ vestido
torso = loft(TORSO, 48, 2.15, steps=44); TS = Surface(torso)
AX = curve([SH + [-.030, -.002, .006], SH, (SH + EL) / 2 + [.003, 0, .003], EL, (EL + WR) / 2 + [.004, 0, .004], WR - d * .030, WR - d * .006], 40); sr = np.interp(np.linspace(0, 1, 40), [0, .07, .18, .5, .72, .88, .95, 1], [.036, .0425, .0405, .0365, .0365, .0405, .036, .0275])
sleeve = tube(AX, sr, sr * .98, (0, -1, 0), 24); fold = np.sin(np.linspace(0, 1, 40) * 9 * math.pi) * np.interp(np.linspace(0, 1, 40), [0, .5, .85, 1], [0, .0006, .0022, 0]); sleeve.V[:40 * 24] += np.repeat(fold, 24)[:, None] * unit(sleeve.V[:40 * 24] - np.repeat(AX, 24, 0))
cuff = tube([WR - d * .030, WR - d * .024, WR + d * .002, WR + d * .007], [.0265, .0295, .0290, .0245], None, (0, -1, 0), 24, cap=(False, False)); cuff_in = tube([WR + d * .0065, WR + d * .006], [.0245, .006], None, (0, -1, 0), 24, cap=(False, True))
ca = np.linspace(.13, TAU - .13, 72); cl = smooth(np.minimum(ca - .13, TAU - .13 - ca), -.16, .46); CG = []
for t in np.linspace(0, 1, 9):
    row = []
    for a, l in zip(ca, cl):
        i, o = np.array([.0385 * math.sin(a), .010 - .0375 * math.cos(a), 1.304]), np.array([(.082 + .004 * math.cos(2 * a)) * math.sin(a), .010 - .074 * math.cos(a), 1.268 - .012 * math.cos(a)]); p_ = i + (o - i) * t * (.55 + .45 * l) + [0, 0, .010 * math.sin(math.pi * min(1, t * 1.6 + .1))]
        row.append(TS.near(p_, .0085 + .003 * (1 - t), out=(p_[0], p_[1] - .01, .3))[0] if t > .25 else p_ + [0, 0, .003])
    CG.append(row)
CG = np.array(CG); CG[1:-1] = (CG[:-2] + 2 * CG[1:-1] + CG[2:]) / 4; collar = join([sheet(CG), sheet(CG - [0, 0, .0035]).flip()]); collar_line = seam(np.vstack([CG[1:, 0], CG[-1, 1:-1], CG[1:, -1][::-1]]) + [0, -.0004, .0003], .0002); zipper = [strap([(0, -.05, 1.272), (0, -.057, 1.24), (0, -.062, 1.200)], .0095, TS, .0015, .002), ]
zip_pull = [torus((0, TS.front(0, 1.252)[0][1] - .007, 1.250), .0045, .0014, "Y", 16, 6, squash=1.5), tube([(0, TS.front(0, 1.268)[0][1] - .005, 1.268), (0, TS.front(0, 1.256)[0][1] - .006, 1.257)], .0028, .002, seg=8)]

# falda: superficie paramétrica (a = ángulo, t = 0 cintura .. 1 bajo)
SK = [(0, .0885, .0615, 1.012), (.12, .118, .083, .982), (.29, .150, .108, .940), (.55, .193, .137, .876), (.82, .231, .165, .810), (1.0, .252, .182, .768), (1.18, .270, .197, .727)]
def skirt(a, t, off=0.0, pleat=0.0):
    a, t = np.broadcast_arrays(np.asarray(a, float), np.asarray(t, float)); r = table(SK, t.ravel()); w = pleat * smooth(t.ravel(), .05, 1.0) * (np.cos(a.ravel() * 14) + .35 * np.cos(a.ravel() * 28)); e = off + w; return np.stack([(r[:, 0] + e) * np.sin(a.ravel()), -.003 * (1 - t.ravel()) + .003 * t.ravel() - (r[:, 1] + e) * np.cos(a.ravel()), r[:, 2] + off * .35], 1).reshape(a.shape + (3,))
def skirt_n(a, t): e = 1e-3; du = skirt(a + e, t) - skirt(a - e, t); dv = skirt(a, t + e) - skirt(a, t - e); n = np.cross(du, dv); n = unit(n); return n * np.sign((n * (skirt(a, t) - [0, .002, 0]) * [1, 1, 0]).sum(-1, keepdims=True))
sa = np.linspace(-math.pi, math.pi, 225)[:-1]; skirt_p = sheet(np.array([skirt(sa, t, 0, .0070) for t in np.linspace(0, 1, 26)]), True)
fa = np.linspace(-math.pi, math.pi, 601)[:-1]; B0 = skirt(fa, 1.0, .001, .0070); hem = ruffle(B0, skirt(fa, 1.18) - skirt(fa, 1.0), skirt_n(fa, np.ones(600)), .042, .0075, 46, close=True, rows=7); hem_top = sheet(np.array([skirt(fa[::3], t, o, .0070) for t, o in ((.965, .001), (.97, .004), (1.0, .0045), (1.01, .002))]), True)
def on_skirt(x, z, off):
    t = np.interp(-np.asarray(z, float), [-r[3] for r in SK], [r[0] for r in SK]); rx = table(SK, np.ravel(t))[:, 0].reshape(np.shape(t)) ; a = np.arcsin(np.clip(x / (rx + off), -.985, .985)); return skirt(a, t, off, .0025), skirt_n(a, t)
ph = np.linspace(0, TAU, 121)[:-1]; se = superellipse(120, 2.7); AZ, AH, AW = .914, .094, .124
def apron(s, k=1.0): z = AZ + se[:, 1] * AH * s; x = se[:, 0] * AW * s * (1 - .46 * smooth(z, .925, 1.012)); return x, z
AP = np.array([on_skirt(*apron(s), .0085)[0] for s in np.linspace(1, .04, 14)]); apron_p = sheet(AP, True, (False, True))
sel = np.where(~((se[:, 1] > .80)))[0]; sel = np.r_[sel[sel >= np.argmax(np.diff(sel) > 1) + 1], sel[sel <= np.argmax(np.diff(sel) > 1)]] if (np.diff(sel) > 1).any() else sel
xr, zr = apron(.985); xo, zo = apron(1.16); zo = AZ + (zo - AZ); b_, n_ = on_skirt(xr[sel], zr[sel], .0095); o_, _ = on_skirt(np.clip(xo[sel], -.21, .21), zo[sel], .0095); BB = np.c_[b_, o_ - b_, n_]; BB = np.stack([np.interp(np.linspace(0, 1, 330), np.linspace(0, 1, len(BB)), BB[:, k]) for k in range(9)], 1); lr = .034 * smooth(np.minimum(np.linspace(0, 1, 330), np.linspace(1, 0, 330)), -.03, .08)
apron_r = ruffle(BB[:, :3], BB[:, 3:6], BB[:, 6:], lr, .0065, 25, rows=7); APS = Surface(apron_p)
FL = (px(380 + 512 / 2), pz(980 + 487 / 2)); fl = [badge(flower2d(5, .20), FL, .029, APS, .004, .001, rings=6)]
fl_d = [badge(ellipse2d(), (FL[0] + x * .029, FL[1] + y * .029), r_, APS, .0065, .001, M=m, hole=h) for x, y, r_, m, h in ((.30, .52, .0105, 1, None), (.48, .0, .0065, 1, None), (-.42, .42, .0085, 0, .55), (-.52, -.08, .0080, 0, .5), (-.20, -.50, .0085, 0, .55))]

belt = loft([(1.0035, 0, -.0065, .0895, .0635), (1.0065, 0, -.0065, .0925, .0665), (1.0425, 0, -.0085, .0925, .0665), (1.0455, 0, -.0085, .0895, .0635)], 48, 2.1); BS = Surface(belt)
belt_tip = badge(rect2d(.026, .0135, .012), (.036, 1.0245), 1, BS, .003, .0005, dome=0); buckle = badge(heart2d(), (0, 1.0225), .0265, BS, .008, .001, hole=.66)

# peto del delantal
bs = superellipse(96, 2.5); BZ, BHU, BHD, BW = 1.166, .040, .056, .076
def bib(s): z = BZ + np.where(bs[:, 1] > 0, bs[:, 1] * BHU, bs[:, 1] * BHD) * s; return bs[:, 0] * BW * s, z
F_ = lambda x, z, o: np.array([TS.front(a, b, o)[0] for a, b in zip(x, z)]); bib_p = sheet(np.array([F_(*bib(s), .0095) for s in np.linspace(1, .05, 12)]), True, (False, True)); BIB = Surface(bib_p)
b0, b1 = F_(*bib(.98), .0105), F_(*bib(1.32), .0105); bn = np.array([TS.front(a, b)[1] for a, b in zip(*bib(1.0))]); idx = np.linspace(0, 96, 289)[:-1]; ci = lambda A: np.stack([np.interp(idx, np.arange(97), np.r_[A[:, k], A[0, k]]) for k in range(3)], 1)
bib_r = ruffle(ci(b0), ci(b1 - b0), ci(bn), .0235, .0050, 26, close=True, rows=6)
panel = sheet(np.array([[TS.front(x * w, z, .0050)[0] for x in np.linspace(-1, 1, 24)] for z, w in zip(np.linspace(1.19, 1.040, 18), np.linspace(.064, .066, 18))]))
tag = badge(rect2d(.041, .0098, .0025), (-.002, 1.1835), 1, BIB, .0030, .0010, dome=0); TG = Surface(tag); tag_h = badge(heart2d(), (-.030, 1.1835), .0072, TG, .0015, .0005); tag_t = [badge(rect2d(w, h, .0004), (x, 1.1835 + y), 1, TG, .0010, .0002, dome=0, rings=2) for x, w, h, y in ((-.014, .0030, .0022, 0), (-.0065, .0030, .0014, -.0008), (.0005, .0028, .0024, .0004), (.0070, .0028, .0014, -.0008), (.0130, .0022, .0020, 0))]
hb = TS.front(.055, 1.190, .0205); nb = unit(hb[1] + [0, -1.2, .1]); brooch = [put(medal(turn2d(heart2d(), 8), .0225, .007, .6, 8), hb[0], nb)]; brooch_rim = put(medal(turn2d(heart2d(), 8), .0268, .006, hole=.80), hb[0], nb)
SP = [(.081, -.060, 1.188), (.086, -.056, 1.225), (.087, -.040, 1.262), (.084, -.008, 1.281), (.082, .030, 1.278), (.074, .058, 1.245), (.045, .072, 1.195), (.006, .072, 1.150), (-.034, .068, 1.100), (-.066, .056, 1.046)]
so = lambda p: unit(np.array([p[0] * .35, (p[1] - .008) * 14, max(0, p[2] - 1.20) * 12]) + [0, 0, .05]); strap_p = strap(SP, .0235, TS, .0055, .003, so, 60)
SB = curve([(.0955, -.050, 1.168), (.099, -.050, 1.215), (.100, -.032, 1.256), (.099, .000, 1.272), (.098, .026, 1.268), (.096, .046, 1.250)], 150)
SBn = np.array([TS.near(p, .006, so(p)) for p in SB]); SB = SBn[:, 0]; v = np.linspace(0, 1, 150); Ts = unit(np.gradient(SB, axis=0)); so_ = unit(np.array([1, 0, .42]) - (Ts @ np.array([1, 0, .42]))[:, None] * Ts); sho_r = ruffle(SB, so_, np.cross(Ts, so_), .046 * np.sin(np.clip(v, .03, .97) * math.pi) ** .55, .0085, 9, rows=8, gather=.7)

# lazo trasero
def loop():
    P = [(.006, .0, .0), (.030, .010, .006), (.060, .018, .010), (.090, .016, .008), (.112, .006, .002), (.119, .000, .000)]; return tube(curve(P, 24), np.interp(np.linspace(0, 1, 24), [0, .25, .6, .85, .95, 1], [.013, .022, .035, .037, .030, .012]), np.interp(np.linspace(0, 1, 24), [0, .3, .7, 1], [.010, .017, .017, .006]), (0, 1, 0), 20, 2.3)
BOW = np.array([0, .066, 1.022]); L_ = loop(); loops = [L_.rot("Y", 6).move(BOW), L_.rot("Y", 6).mirror().move(BOW)]; knot = ellipsoid(BOW + [0, .010, 0], (.0175, .0175, .0210), 18, 12)
def ribbon_path(s): return [(s * .010, .072, 1.010), (s * .022, .100, .975), (s * .040, .138, .900), (s * .056, .176, .810), (s * .068, .203, .735), (s * .076, .214, .672)]
def ribbon(s):
    n = 40; t = np.linspace(0, 1, n); P = curve(ribbon_path(s), n); T_, S_, N_ = frames(P, (0, 1, .25)); S_ = S_ * np.sign(S_[:, :1]) * s; w = np.interp(t, [0, .15, 1], [.012, .022, .037])[:, None]; cut = np.clip((t - .90) / .10, 0, 1)[:, None] * .032
    G = np.stack([P - S_ * w - T_ * cut * 1.0 + N_ * .0013, P - T_ * cut * .5 + N_ * .003, P + S_ * w + N_ * .0013, P + S_ * w - N_ * .0013, P - T_ * cut * .5, P - S_ * w - T_ * cut * 1.0 - N_ * .0013], 1); return sheet(G, True, (True, True))
shorts = join([loft(HIPS, 40, 2.3, steps=20, cap=(True, False))] + [loft([(z, s * x, y, w + .006, h + .005) for z, x, y, w, h in LEG if z > .73] + [(.722, s * .082, -.008, .0765, .0765)], 28, steps=10) for s in (1, -1)])

ap_l = [seam(on_skirt(*apron(.985), .0092)[0][sel], .0002), seam(skirt(fa[::3], .962, .0010, .0070), .0002, closed=True)]; bib_l = seam(F_(*bib(.985), .0110), .0002, closed=True)
folds = [seam([on_skirt(np.array([x * (1 + .22 * u)]), np.array([1.000 - l * u]), .0100 + .0004)[0][0] for u in np.linspace(0, 1, 8)], .0002) for x, l in ((-.060, .045), (-.040, .032), (-.022, .050), (.026, .052), (.044, .034), (.062, .044))]
folds += [seam([skirt(np.array([a_]), np.array([t]), .0007, .0070)[0] for t in np.linspace(.42, .96, 14)], .0002) for a_ in (-.86, .86, -1.75, 1.75, 2.6, -2.6)]
# ------------------------------------------------------------------ objetos
J = lambda x: x if isinstance(x, Part) else join(x)
sym = lambda p: join([J(p), J(p).mirror()])
O = {}
def mk(n, p, mats, c): O[n] = add(n, p, mats, c); return O[n]
mk("Piernas", sym(skin_leg), [m_skin], C_BODY); mk("Cabeza", head, [m_face], C_BODY); mk("Orejas", sym([ear, ear_in.mat(1)]), [m_skin, m_nose], C_BODY); mk("Cuello", neck, [m_skin], C_BODY)
for s in "LR": h_ = HAND if s == "L" else HAND.mirror(); O["Mano." + s] = fuse("Mano." + s, h_, .0017, [m_skin], C_BODY, 5, 6000)
mk("Uñas", sym(NAIL), [m_nail], C_BODY); mk("Medias", sym([sock, FOOTROT(foot).mat(1), sock_rim.mat(1)]), [toon("Medias", WHITE, tex=stripes(), tint=WHITE_S, threshold=.30), m_white], C_CLOTH)
mk("Zapatos", sym([FOOTROT(p) for p in (shoe, sole.mat(1), band, bk.mat(2))]), [m_shoe, m_white, m_hot], C_CLOTH); mk("Short", shorts, [m_white], C_CLOTH)
mk("Torso", torso, [m_dress], C_CLOTH); mk("Mangas", sym([sleeve, cuff, cuff_in]), [m_dress], C_CLOTH); mk("Cuello camisa", [collar, collar_line.mat(1)], [m_dress, m_line], C_CLOTH); mk("Cremallera", [*zipper, *zip_pull], [m_metal], C_ACC)
mk("Falda", [skirt_p, hem.mat(1), hem_top.mat(1), ap_l[1].mat(2), *[f.mat(2) for f in folds[6:]]], [m_dress, m_white, m_line], C_CLOTH); mk("Delantal", [apron_p, apron_r, ap_l[0].mat(1), *[f.mat(2) for f in folds[:6]]], [m_white, m_line, m_fold], C_CLOTH); mk("Parche flor", [*fl, *[p.mat(p.M + 1) for p in fl_d]], [m_hatpink, m_hot, m_sky], C_ACC)
mk("Peto", [panel, bib_p, bib_r, *[J(sym(strap_p))], bib_l.mat(1)], [m_white, m_line], C_CLOTH); mk("Volantes hombro", sym(sho_r), [m_white], C_CLOTH); mk("Cinturón", [belt, belt_tip], [m_white], C_CLOTH); mk("Hebilla", buckle, [m_hot], C_ACC)
mk("Broche", [tag, tag_h.mat(1), *[t.mat(2) for t in tag_t], brooch[0].mat(3), brooch_rim.mat(1)], [m_white, m_hot, m_dark, m_hatpink], C_ACC); mk("Lazo", [*loops, knot], [m_white], C_CLOTH)
for s, k in (("L", 1), ("R", -1)): mk("Cinta." + s, ribbon(k), [m_white], C_CLOTH)
mk("Gorro", [dome, brim, band_h, *[p for p in (e_out, e_out.mirror())], *[p.mat(1) for p in (e_in, e_in.mirror(), *face_hat, *eyes_hat)], nose_hat.mat(2), band_l.mat(3)], [m_hat, m_hatpink, m_nose, m_line], C_ACC)
mk("Flequillo", [scalp, *BANGS], [m_hair, m_pink], C_HAIR)
for s in "LR": mk("Coleta." + s, TAILP if s == "L" else TAILP.mirror(), [m_hair, m_pink], C_HAIR)

BG = Surface(*BANGS)
def clip(part, x, z, off=.003):
    h, n = BG.front(x, z, off); n = unit(n * [1, 1, .3]); z_ = unit(np.array([0, 0, 1.]) - n[2] * n); x_ = np.cross(z_, -n) * -1; x_ = x_ * np.sign(x_[0]); return Part(part.V @ np.stack([x_, -n, z_]) + h, part.F, part.UV, part.M)
PL = Surface(sheet([[(-1, 0, -1), (1, 0, -1)], [(-1, 0, 1), (1, 0, 1)]])); flat_ = lambda o, s, t=.004, **k: badge(o, (0, 0), s, PL, t, 0, **k)
clips = [clip(flat_(turn2d(star2d(4, .42), 40), .0150), px(420 + 477 / 2), pz(150 + 478 / 2)).mat(0), clip(flat_(turn2d(star2d(5, .50), 14), .0165), px(420 + 598 / 2), pz(150 + 458 / 2)).mat(1),
         clip(join([torus((-.0075, 0, 0), .0058, .0016, squash=.72, tseg=7), torus((.0075, 0, 0), .0058, .0016, squash=.72, tseg=7)]).rot("Y", -22), px(420 + 880 / 2), pz(150 + 425 / 2), .005).mat(2),
         clip(join([torus((-.002, 0, 0), .0110, .0019, squash=.36, tseg=7), flat_(ellipse2d(.0045, .0042), 1).move((.0105, 0, 0))]).rot("Y", -28), px(420 + 915 / 2), pz(150 + 503 / 2), .005).mat(0)]
mk("Pasadores", clips, [m_hot, m_yellow, m_white], C_ACC)
LINES = {"Cuello camisa": .0011, "Cabeza": .0016, "Orejas": .0014, "Cuello": .0014, "Mano.L": .0011, "Mano.R": .0011, "Uñas": .0004, "Pasadores": .0010, "Broche": .0009, "Parche flor": .0009, "Cremallera": .0007, "Hebilla": .0012, "Flequillo": .0012, "Coleta.L": .0015, "Coleta.R": .0015, "Gorro": .0015, "Volantes hombro": .0013, "Peto": .0012, "Delantal": .0013, "Falda": .0016}
rig_ = None
if not MESH_ONLY: exec(compile(open(R + "/scripts/rig_fisicas.py").read(), "rig_fisicas.py", "exec"))
for n, o in O.items(): outline(o, LINES.get(n, .0016), "4A2233" if n in ("Cabeza", "Orejas", "Cuello", "Mano.L", "Mano.R", "Piernas") else "1D1C38")
stage(); camera((0, -6.2, .98), (0, 0, .87), 100)
bpy.ops.wm.save_as_mainfile(filepath=R + ("/maid_malla.blend" if MESH_ONLY else "/maid.blend")); print("BUILD OK", sum(len(o.data.polygons) for o in O.values()), "caras")
