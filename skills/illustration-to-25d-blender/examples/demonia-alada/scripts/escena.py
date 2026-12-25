"""Demonia alada: vuelo hacia la cámara en 2.5D.   blender -b --python-exit-code 1 --python scripts/escena.py   -> demonia.blend

Todo lo que es de este personaje está aquí, en tablas: capas, aleteo, tiempos y plumas. Los cuadros de las tablas son los del video de
referencia (0..123); en Blender son uno más. El recorrido de la cabeza sale de analisis/ojos.json (medir_ojos.py) y el movimiento de cada
punto del cuerpo, de analisis/movimiento.npz (flow.py con scripts/poses.json). El sonido, hecho por código, de scripts/sonido.json (sound.py make).
"""
import json, math, os, sys
import numpy as np
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(P)
sys.path[:0] = [os.environ.get("KIT25", ""), P + "/../../skills/illustration-to-25d-blender/tools/blender", P + "/../../tools/blender"]      # desde el proyecto o desde examples/
import bpy, kit25 as k
from mathutils import Vector

N = 124; W, H = 1536, 2752; F = np.arange(N)
S = k.Stage((W, H), json.load(open("capas/fondo_cam.json"))["fov_deg"]["horizontal"], res=(1080, 1936), frames=N)
ACT = S.coll("PERSONAJE"); ESC = S.coll("ESCENARIO"); PLU = S.coll("PLUMAS")


def tabla(filas, suave=1.5):
    """{cuadro: valor o tupla} -> una fila por cuadro, sin esquinas"""
    f = sorted(filas); v = np.array([np.atleast_1d(filas[i]) for i in f], float); Y = np.stack([np.interp(F, f, v[:, j]) for j in range(v.shape[1])], 1)
    if suave: g = np.exp(-.5 * (np.arange(-6, 7) / suave) ** 2); g /= g.sum(); Y = np.stack([np.convolve(np.pad(Y[:, j], 6, mode="edge"), g, "valid") for j in range(Y.shape[1])], 1)
    return Y if Y.shape[1] > 1 else Y[:, 0]


# ================================================================ recorrido de la cabeza, medido en el video
t = json.load(open("analisis/ojos.json")); D0 = 4.04                      # profundidad a la que el pie de la ilustración pisa el suelo
u, v, e, ang = (np.array(t[q]) for q in ("u", "v", "dist", "ang")); REAL = e[0] * D0 / S.f; d = REAL * S.f / e      # distancia entre ojos en metros -> profundidad en cada cuadro
camrig = S.rig; raiz = S.empty("Cuerpo", coll=ACT, parent=camrig, size=.4)
for f in F:
    raiz.location = S.place(u[f], v[f], d[f]); raiz.keyframe_insert("location", frame=f + 1); raiz.rotation_euler = (0, math.radians(ang[f] - ang[0]), 0); raiz.keyframe_insert("rotation_euler", frame=f + 1)
k.set_interp(raiz, "LINEAR")

# ================================================================ dibujos del cuerpo: siete poses que siguen el video y se funden cuando ya coinciden (flow.py)
MO = k.Motion("analisis/movimiento.npz"); PO = {p["name"]: p for p in json.load(open("scripts/poses.json"))["poses"]}; VW, VH = 768, 1376
R = lambda x, a, b: k.ramp(x, a, b)
RAFAGA = {1: .8, 24: 1.0, 36: 1.6, 46: 1.4, 60: 1.1, 90: 1.0, 124: .8}
KY = lambda f: S.asp / e[f]                                              # de fracciones del cuadro a "distancias entre ojos", la misma medida en todas las poses


def pose(nombre, capas):
    """capas: lista de (sufijo, png, distancia hacia atrás, segundo png, relieve, qué ondea, y si es el dibujo entero o una de sus capas). El empuje hacia el fondo se mide desde la cabeza, igual en todas las poses"""
    f = PO[nombre]["frame"]; x, y, w, h = PO[nombre].get("crop", (0, 0, VW, VH)); vacio = S.empty("Pose" + nombre, coll=ACT, parent=raiz, size=.2); inclina = .05 + .27 * float(R(np.array(float(f)), 8, 46)); res = {}      # de pie casi plana; volando, las piernas quedan detrás
    for suf, png, atras, segundo, relieve, ondea, parte in capas:
        b = k.box_of(png.replace(".png", ".json")); caja = ((x + b[0] * w) / VW, (y + b[1] * h) / VH, (x + b[2] * w) / VW, (y + b[3] * h) / VH); mat = k.Mat(f"{nombre}_{suf}", png, second=segundo, glow=1.6 if f < 46 else .5)      # de lejos los ojos son cuatro píxeles: necesitan más luz
        ob = k.layer(f"{nombre}_{suf}", png, caja, d[f], mat, cells=130, relief=relieve * d[f], push=lambda U, V: d[f] * (atras + inclina * R((V - v[f]) * KY(f), 1.5, 9) + .04 * R(np.abs(U - u[f]) / e[f], 2, 6)), head=(u[f], v[f]), coll=ACT, parent=vacio)
        MO.bind(ob, nombre, raiz); MO.fade(mat, ob, nombre, parte); MO.light(mat, nombre); q = k.pic(ob); X, Y = (q[:, 0] - u[f]) / e[f], (q[:, 1] - v[f]) * KY(f); r = np.hypot(X, Y)      # el viento usa las mismas medidas en todas: dos poses que se funden ondean a la vez
        if "pelo" in ondea:
            m = k.wind(ob, R(r, 1.35, 5.5) * (1 - (1 - R(np.abs(X), 1.25, 1.9)) * (Y < .6)) * (1 - R(Y, 4.5, 6.5) * ("falda" in ondea)), np.clip(r / 5.5, 0, 1.3), amp=(.030, .025, .034), freq=.95, waves=1.1, name="Pelo"); k.wind_key(m, "Fuerza", RAFAGA)
        if "falda" in ondea: m = k.wind(ob, R(Y, 5.0, 9.0) * R(np.abs(X + .4), 1.6, 4.5), np.clip(Y / 9, 0, 1.3), amp=(.035, .03, .035), freq=.85, waves=.9, name="Falda"); k.wind_key(m, "Fuerza", RAFAGA)
        res[suf], res[suf + "_mat"] = ob, mat
    return res


for n in MO.names[:-1]: pose(n, [("todo", PO[n]["png"], 0, None, .02, "pelo falda", None)])
B = pose("B", [("todo", "capas/pose_b_sonrisa.png", -.10, "capas/pose_b.png", .02, "pelo falda", "whole"),                                     # primero el dibujo entero, delante; cuando ya es opaco se deshace en sus capas
               ("pelo_atras", "capas/b_pelo.png", .15, None, 0, "pelo", "layers"), ("cuerpo", "capas/b_cuerpo.png", .05, None, .045, "falda", "layers"), ("frente", "capas/b_frente_sonrisa.png", -.03, "capas/b_frente.png", .045, "pelo", "layers")])
for n in ("todo_mat", "frente_mat"): B[n].key("mix", {72: 0, 82: 1})       # la sonrisa se abre
for n in ("todo_mat", "frente_mat"): B[n].key("glow", {1: .5, 84: .6, 100: 1.1, 124: 1.3})      # los ojos se encienden al llegar

# ================================================================ alas: un dibujo por lado, tres huesos
DW, ESC_ALA = 4.35, 1.0                                                  # profundidad de referencia y píxeles de ilustración por píxel del dibujo
PTS = {"I": [(1290, 900), (930, 540), (480, 240), (60, 110)], "D": [(1455, 905), (1822, 540), (2272, 240), (2692, 110)]}      # hombro, muñeca, media punta, punta (píxeles del dibujo)
# cuadro: ángulo del brazo y de la mano (grados sobre la horizontal, hacia afuera), brazo y mano hacia la cámara, torsión de brazo y mano
# (0 = plumas de cara a la cámara, 90 = de canto: así se estrecha el ala en el golpe hacia abajo)
ALETEO = {"I": {0: (60, 70, 0, 0, 0, 0), 10: (58, 68, 0, 0, 0, 0), 16: (58, 72, 0, 0, 0, 0), 24: (76, 82, -5, -8, 20, 20), 28: (74, 80, -5, -5, 35, 35), 32: (40, 60, 5, 5, 48, 50), 36: (2, 6, 6, 6, 56, 60), 40: (-48, -48, 15, 14, 62, 60), 43: (-58, -60, 22, 15, 60, 58), 47: (-52, -84, 30, 8, 54, 62),
                50: (-26, -86, 36, 5, 36, 60), 53: (12, -66, 16, 5, 18, 48), 56: (34, 0, -5, 0, 8, 10), 60: (46, 38, -8, -8, 0, 0), 64: (48, 56, -4, -6, 0, 0), 72: (55, 70, 0, 0, 0, 0), 84: (58, 74, 0, 0, 0, 0), 100: (52, 66, 0, 0, 0, 0), 112: (56, 70, 0, 0, 0, 0), 123: (50, 64, 0, 0, 0, 0)},
          "D": {0: (52, 57, 0, 0, 0, 0), 10: (50, 55, 0, 0, 0, 0), 16: (52, 50, 0, 0, 0, 0), 24: (72, 76, -5, -8, 20, 20), 28: (62, 68, -5, -5, 35, 35), 32: (22, 24, 5, 5, 48, 50), 36: (-14, -16, 6, 6, 56, 60), 40: (-52, -56, 15, 14, 62, 60), 43: (-60, -68, 22, 15, 60, 58), 47: (-56, -87, 30, 8, 54, 62),
                50: (-40, -89, 36, 5, 36, 60), 53: (-12, -76, 16, 5, 18, 48), 56: (10, -10, -5, 0, 8, 10), 60: (32, 32, -8, -8, 0, 0), 64: (42, 46, -4, -6, 0, 0), 72: (50, 55, 0, 0, 0, 0), 84: (53, 58, 0, 0, 0, 0), 100: (48, 53, 0, 0, 0, 0), 112: (52, 57, 0, 0, 0, 0), 123: (46, 52, 0, 0, 0, 0)}}
# cuadro: hombro (u, v) en pantalla y tamaño respecto al primer cuadro
HOMBRO = {"I": {0: (.50, .375, 1), 12: (.50, .385, 1), 20: (.50, .41, 1.03), 28: (.50, .42, 1.06), 34: (.485, .385, 1.12), 40: (.475, .365, 1.22), 48: (.46, .365, 1.18), 56: (.44, .375, 1.28), 64: (.44, .39, 1.32), 74: (.43, .40, 1.42), 84: (.42, .415, 1.56), 96: (.38, .43, 1.8), 110: (.34, .44, 2.1), 123: (.31, .44, 2.4)},
          "D": {0: (.68, .385, 1), 12: (.67, .39, 1), 20: (.65, .42, 1.03), 28: (.64, .425, 1.06), 34: (.64, .39, 1.12), 40: (.645, .37, 1.22), 48: (.65, .375, 1.18), 56: (.66, .385, 1.28), 64: (.655, .40, 1.32), 74: (.66, .405, 1.42), 84: (.67, .415, 1.56), 96: (.69, .43, 1.8), 110: (.72, .44, 2.1), 123: (.74, .44, 2.4)}}
for lado, png in (("I", "ala_71_00"), ("D", "ala_71_01")):
    s = 1 if lado == "D" else -1; hx, hy = PTS[lado][0]; (hu, hv) = HOMBRO[lado][0][:2]; q = ESC_ALA
    a_ref = lambda x, y: (hu + (x - hx) * q / W, hv + (y - hy) * q / H); j = json.load(open(f"capas/{png}.json"))["box"]; cj = (*a_ref(j[0], j[1]), *a_ref(j[2], j[3])); hombro = S.empty("Hombro" + lado, coll=ACT, parent=camrig)
    mat = k.Mat("Ala" + lado, f"capas/{png}.png", glow=.25); mat.key("gain", {1: .92, 36: 1.0, 42: 1.35, 50: 1.15, 60: 1.0, 80: .95, 124: .8})   # la cara de arriba recibe la luz de la cúpula en el golpe
    ala = k.layer("Ala" + lado, f"capas/{png}.png", cj, DW, mat, cells=120, relief=.10, push=lambda U, V: .5 * R(np.abs(U - hu), .05, .6), head=(hu, hv), coll=ACT, parent=hombro, puff=.03)
    puntos = [a_ref(x, y) for x, y in PTS[lado]]; hueso = k.chain(ala, "Hueso" + lado, puntos, blend=.45, coll=ACT, depth_push=lambda U, V: .5 * float(R(np.abs(np.array(U - hu)), .05, .6)))
    k.key(k.fold_key(ala, "plegada", puntos[1:], .62), "value", {1: 0, 38: 0, 44: .55, 48: 1, 51: 1, 56: .25, 61: 0})      # las plumas de la mano se cierran al final del golpe
    T = tabla(ALETEO[lado], 1.3); H_ = tabla(HOMBRO[lado], 2.0); flex = np.sin(F * 2 * math.pi / 26) * 1.5      # las puntas nunca están quietas
    for f in F:
        a0, a1, b0, b1, t0, t1 = T[f]; k.aim(hueso, int(f) + 1, [(a0, b0, t0), (a1 + 8 + flex[f], (b0 + 2 * b1) / 3, (t0 + t1) / 2), (a1 - 9 + 2.5 * flex[f - 3], b1, t1)], s)
        hombro.location = S.place(H_[f, 0], H_[f, 1], max(DW / H_[f, 2], d[f] + .45)); hombro.scale = (hombro.location.y * H_[f, 2] / DW,) * 3
        hombro.keyframe_insert("location", frame=int(f) + 1); hombro.keyframe_insert("scale", frame=int(f) + 1)
    k.set_interp(hombro, "LINEAR"); k.set_interp(hueso, "LINEAR"); q_ = k.pic(ala); r = np.abs(q_[:, 0] - hu); m = k.wind(ala, R(r, .1, .7) * R(q_[:, 1] - np.interp(r, [abs(a - hu) for a, b in puntos], [b for a, b in puntos]), .0, .12), r * 1.5, amp=(.03, .05, .05), freq=2.2, waves=1.2, name="Plumaje"); k.wind_key(m, "Fuerza", RAFAGA)

# ================================================================ catedral, suelo con reflejo
fondo, mfondo = k.background("capas/fondo.glb", "ref/fondo.png", ESC); X = k.co(fondo); q = k.picture_uv(X)
pt, nor = k.plane_fit(X[(q[:, 1] > .83) & (q[:, 0] < .6) & (q[:, 1] > .8 + .1 * q[:, 0])]); suelo_v = np.abs((X - pt) @ nor) < .05
suelo_v &= q[:, 1] > .735 + .16 * np.clip(q[:, 0] - .38, 0, 1); k.mirror_floor(fondo, suelo_v, "ref/fondo.png", pt, nor, ACT, strength=.6)
mfondo.key("glow", {1: .30, 30: .38, 40: .60, 56: .35, 124: .45})        # las vidrieras laten con el golpe de alas

# ================================================================ plumas: simulación sencilla, con el soplo de cada aleteo
rng = np.random.default_rng(7); TEX = [f"capas/pluma_{i:02d}.png" for i in range(8)]; OSC, CLA = [0, 1, 2, 5, 7, 2, 5], [3, 4, 6]
mats = [k.Mat(f"Pluma{i}", p, gain=.42 if i in OSC else .85, glow=.3) for i, p in enumerate(TEX)]; mallas = []
for i, p in enumerate(TEX):
    b = json.load(open(p.replace("png", "json")))["box"]; w_, h_ = b[2] - b[0], b[3] - b[1]; nx = 6; s_, t_ = np.meshgrid(np.linspace(-.5, .5, nx), np.linspace(-.5, .5, nx)); L_ = max(w_, h_); X_, Z_ = s_ * w_ / L_, t_ * h_ / L_
    Y_ = .22 * (X_ + Z_) ** 2 + .10 * (X_ - Z_) ** 2 * 2; me = bpy.data.meshes.new(f"Pluma{i}"); I = np.arange(nx * nx).reshape(nx, nx); Fc = np.stack([I[:-1, :-1], I[:-1, 1:], I[1:, 1:], I[1:, :-1]], -1).reshape(-1, 4)
    me.from_pydata(np.stack([X_, Y_, Z_], -1).reshape(-1, 3).tolist(), [], Fc.tolist()); uv = me.uv_layers.new(name="uv"); vi = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", vi); uv.data.foreach_set("uv", np.stack([s_ + .5, t_ + .5], -1).reshape(-1, 2)[vi].astype(np.float32).ravel()); me.materials.append(mats[i].m); mallas.append(me)
# grandes, como en la ilustración: (pluma, u, v, profundidad, tamaño en pantalla, giro)
GRANDES = [(2, .95, .71, 1.5, .30, 10), (5, .10, .80, 1.7, .24, 95), (7, .53, .045, 2.0, .17, 0), (0, .93, .03, 1.9, .17, 40), (2, .06, .97, 1.2, .20, 0), (5, .66, .985, 1.6, .15, 100)]
semillas = [(i, uu, vv, dd, tt * dd / S.f, g) for i, uu, vv, dd, tt, g in GRANDES]
for _ in range(64):
    i = int(rng.choice(CLA if rng.random() < .33 else OSC)); dd = rng.uniform(2.2, 6.5); semillas.append((i, rng.uniform(-.05, 1.05), rng.uniform(-.05, .95), dd, rng.uniform(.10, .24), rng.uniform(0, 360)))
for _ in range(34):                                                     # se sueltan de las alas en el golpe
    semillas.append((int(rng.choice(OSC)), rng.uniform(.2, .95), rng.uniform(.25, .55), None, rng.uniform(.12, .26), rng.uniform(0, 360)))
for n, (i, uu, vv, dd, tam, giro) in enumerate(semillas):
    suelta = dd is None; f0 = int(rng.integers(33, 48)) if suelta else 0; o = bpy.data.objects.new(f"Pluma.{n:03d}", mallas[i]); PLU.objects.link(o); o.rotation_mode = "XYZ"; grande = n < len(GRANDES)
    p = np.array(S.place(uu, vv, dd if dd else d[f0] + .3)); fase, fr = rng.uniform(0, 6.28, 3), rng.uniform(.25, .6, 3); vel = np.array([rng.normal(0, .10), rng.normal(-.05, .06), rng.uniform(-.16, -.05)]) * (.25 if grande else 1)
    if suelta: vel = np.array([(uu - .55) * 5 + rng.normal(0, .5), rng.uniform(-1.9, -.3), rng.normal(.3, .7)])
    rot = np.array([rng.normal(0, .25), 0, rng.normal(0, .5)]) + np.array([0, math.radians(giro), 0]); w = rng.normal(0, .35, 3) * (.3 if grande else 1) * (4 if suelta else 1)
    for f in range(0, N):
        if f >= f0:
            tt = f / 24; col = np.array(S.place(u[f], v[f], d[f])); r = p - col; dist = np.linalg.norm(r) + .25; golpe = math.exp(-((f - 40) / 4.5) ** 2) * 2.2 + math.exp(-((f - 14) / 6) ** 2) * .15
            ac = r / dist * golpe / dist * (.5 if grande else 1); empuje = max(0, (d[f - 1] - d[f]) * 24 if f else 0) * math.exp(-(np.hypot(r[0], r[2]) / .8) ** 2) * (abs(r[1]) < .9) * 2.5; ac = ac + np.array([np.sign(r[0]) * empuje, -empuje * .3, r[2] * .5 * empuje])
            vel = vel + (ac + np.array([0, 0, -.12])) / 24 * (1 if not suelta else 1.2); vel *= .972 if suelta or np.linalg.norm(vel) > .35 else 1.0; ondul = np.array([math.sin(fase[0] + tt * 6.28 * fr[0]), 0, .4 * math.sin(fase[1] + tt * 6.28 * fr[1])]) * (.06 if grande else .16)
            p = p + (vel + ondul) / 24; rot = rot + (w * (1 + 2.2 * golpe) + .5 * np.sin(fase + tt * 6.28 * fr)) / 24 * (1 if not grande else .5)
        if f % 2 == 0 or f == N - 1:
            o.location = p; o.rotation_euler = rot; vis = f >= f0; o.scale = (tam * (min(1, (f - f0 + 2) / 5) if suelta and vis else 1 if vis else .0001),) * 3
            for c_ in ("location", "rotation_euler", "scale"): o.keyframe_insert(c_, frame=f + 1)

# ================================================================ polvo en el aire
me = bpy.data.meshes.new("Mota"); me.from_pydata([(math.cos(a), 0, math.sin(a)) for a in np.linspace(0, 2 * math.pi, 9)[:-1]], [], [tuple(range(8))])
mt, tr, out = k._new_mat("Polvo"); em = tr.nodes.new("ShaderNodeEmission"); em.inputs[0].default_value = (.9, .55, .55, 1); em.inputs[1].default_value = .8; tr.links.new(em.outputs[0], out.inputs[0]); me.materials.append(mt)
for n in range(150):
    dd = rng.uniform(.9, 6.5); p = S.place(rng.uniform(-.05, 1.05), rng.uniform(-.05, 1), dd); o = bpy.data.objects.new(f"Polvo.{n:03d}", me); PLU.objects.link(o); o.scale = (rng.uniform(.0016, .005),) * 3; a = Vector(rng.normal(0, .25, 3)); a.z += .15
    k.key(o, "location", {1: p, N: p + a * 1.6}, interp="LINEAR")

# ================================================================ cámara: deriva suave que enseña el volumen, y el golpe de aire
der = tabla({0: (0, 0, 0), 24: (-.02, .02, -.015), 40: (-.04, .08, .02), 70: (.03, .16, .02), 100: (.08, .24, .0), 123: (.10, .28, -.01)}, 4)
for f in F:
    sac = .012 * math.exp(-((f - 41) / 5) ** 2) + .010 * k.ramp(np.array(float(f)), 84, 122); camrig.location = (der[f, 0] + sac * math.sin(f * 1.9), der[f, 1], der[f, 2] + sac * math.cos(f * 2.3)); camrig.rotation_euler = (0, 0, der[f, 0] * .11); camrig.keyframe_insert("location", frame=int(f) + 1); camrig.keyframe_insert("rotation_euler", frame=int(f) + 1)
cam = S.cam.data; cam.dof.use_dof = True
for f in F: cam.dof.focus_distance = float(d[f]); cam.dof.keyframe_insert("focus_distance", frame=int(f) + 1)
for f, n in {0: 22, 40: 20, 60: 11, 80: 6.5, 100: 4.5, 123: 3.2}.items(): cam.dof.aperture_fstop = n; cam.dof.keyframe_insert("aperture_fstop", frame=f + 1)
k.finish(glow=.30, threshold=.8, vignette=.30, dispersion=.006, samples=48, motion_blur=.28)
bpy.context.scene.frame_set(1); k.save("demonia.blend")
print(f"profundidad: {d[0]:.2f} m -> {d[-1]:.2f} m   suelo {pt.round(2)} normal {nor.round(2)}   plumas {len(semillas)}")
