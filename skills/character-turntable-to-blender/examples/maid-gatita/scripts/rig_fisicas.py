"""Rig, pesos, proxies de tela, animación de prueba y horneado. Lo ejecuta build.py en su mismo espacio de nombres."""
END = 264
BON = {"root": ((0, 0, 0), (0, .12, 0), None, False, False), "hips": ((0, .004, .925), (0, -.004, 1.020), "root", False, True), "spine": ((0, -.004, 1.020), (0, -.004, 1.125), "hips", True, True), "chest": ((0, -.004, 1.125), (0, .010, 1.262), "spine", True, True),
       "neck": ((0, .010, 1.262), (0, .013, 1.335), "chest", True, True), "head": ((0, .013, 1.335), (0, .013, 1.600), "neck", True, True), "shoulder.L": ((.018, .010, 1.240), tuple(SH), "chest", False, True), "upper_arm.L": (tuple(SH), tuple(EL), "shoulder.L", True, True),
       "forearm.L": (tuple(EL), tuple(WR), "upper_arm.L", True, True), "hand.L": (tuple(WR), tuple(WR + d * .062), "forearm.L", True, True), "fingers.L": (tuple(WR + d * .072), tuple(WR + d * .135), "hand.L", False, True),
       "thigh.L": (tuple(HIP), tuple(KNEE), "hips", False, True), "shin.L": (tuple(KNEE), tuple(ANK), "thigh.L", True, True), "foot.L": (tuple(ANK), (.058, -.045, .045), "shin.L", True, True), "toe.L": ((.058, -.045, .045), (.054, -.112, .040), "foot.L", True, True),
       "ik_foot.L": (tuple(ANK), (.061, .140, .115), "root", False, False), "pole_knee.L": ((.066, -.40, .49), (.066, -.46, .49), "root", False, False)}
rig_ = ck.rig(BON)
for p_ in ("blink", "smile"): rig_[p_] = 0.0; rig_.id_properties_ui(p_).update(min=0, max=1)
for _, p_ in _mix: ck.drive_mix(m_face, p_, rig_)

# ---- pesos
def side(P, names, blend):
    W = {}
    for s, m in (("L", P[:, 0] >= 0), ("R", P[:, 0] < 0)):
        for k, w in chain(P, rig_, [n + "." + s for n in names], blend).items(): W[k] = w * m
    return W
def trunk(P, arms=True):
    W = chain(P, rig_, ["hips", "spine", "chest", "neck"], [.030, .040, .012])
    if arms:
        k = smooth(abs(P[:, 0]), .050, .105) * smooth(P[:, 2], 1.15, 1.21) * .65
        for n in W: W[n] = W[n] * (1 - k)
        for s, m in (("L", P[:, 0] >= 0), ("R", P[:, 0] < 0)): W["shoulder." + s] = k * m
    return W
def legs(P): return side(P, ["thigh", "shin", "foot", "toe"], [.045, .020, .012])
W_ARM = lambda P: side(P, ["shoulder", "upper_arm", "forearm"], [.030, .045])
P = co(O["Torso"]); WT = trunk(P); NT = list(WT); MT = weights(O["Torso"], WT, rig_)
for n in ("Piernas", "Medias"): weights(O[n], legs(co(O[n])), rig_)
P = co(O["Zapatos"]); weights(O["Zapatos"], side(P, ["foot", "toe"], [.012]), rig_); weights(O["Mangas"], W_ARM(co(O["Mangas"])), rig_)
P = co(O["Short"]); k = smooth(-P[:, 2], -.880, -.770) * smooth(abs(P[:, 0]), .0, .035) * .9; weights(O["Short"], {"hips": 1 - k, "thigh.L": k * (P[:, 0] > 0), "thigh.R": k * (P[:, 0] <= 0)}, rig_)
for s in "LR": weights(O["Mano." + s], chain(co(O["Mano." + s]), rig_, ["hand." + s, "fingers." + s], [.012]), rig_)
P = co(O["Uñas"]); tip = np.linalg.norm(P * [np.sign(1), 1, 1] - np.where(P[:, :1] > 0, WR, WR * [-1, 1, 1]), axis=1) > .085; weights(O["Uñas"], {b + s: (tip == (b == "fingers.")) * ((P[:, 0] > 0) == (s == "L")) for b in ("hand.", "fingers.") for s in "LR"}, rig_)
P = co(O["Cuello"]); weights(O["Cuello"], chain(P, rig_, ["chest", "neck", "head"], [.015, .018]), rig_)
for n in ("Cabeza", "Orejas", "Gorro", "Flequillo", "Pasadores"): rigid(O[n], "head", rig_)
for n in ("Peto", "Cremallera", "Cinturón"): transfer(O[n], O["Torso"], MT, NT, rig_)
P = co(O["Cuello camisa"]); weights(O["Cuello camisa"], trunk(P, False) if True else None, rig_)
rigid(O["Broche"], "chest", rig_); P = co(O["Hebilla"]); rigid(O["Hebilla"], "hips", rig_); rigid(O["Lazo"], "hips", rig_)
P = co(O["Volantes hombro"]); k = .55 * smooth(P[:, 2], 1.17, 1.24); weights(O["Volantes hombro"], {"chest": 1 - k, "shoulder.L": k * (P[:, 0] > 0), "shoulder.R": k * (P[:, 0] <= 0)}, rig_)
print("IK mm", [round(ik_leg(rig_, s), 3) for s in "LR"])

# ---- colisionadores invisibles (baja resolución)
def body_proxy():
    a = add("COL_torso", loft([(z, x, y, w + .002, h_ + .002) for z, x, y, w, h_ in HIPS[:-1] + TORSO], 20, 2.2, steps=22, cap=(True, True)), (), C_PHYS); weights(a, trunk(co(a)), rig_)
    b = add("COL_piernas", sym(loft([(z, x, y, w + .003, h_ + .003) for z, x, y, w, h_ in LEG], 14, steps=22, cap=(True, True))), (), C_PHYS); weights(b, legs(co(b)), rig_)
    c = add("COL_brazos", sym(tube(AX[::3], sr[::3] + .002, None, (0, -1, 0), 12)), (), C_PHYS); weights(c, W_ARM(co(c)), rig_)
    e = add("COL_manos", sym(tube([WR, WR + d * .05, WR + d * .11], [.022, .026, .014], None, (0, -1, 0), 10)), (), C_PHYS); weights(e, side(co(e), ["hand", "fingers"], [.012]), rig_)
    f = add("COL_cabeza", ellipsoid((0, .018, 1.47), (.112, .125, .150), 20, 14), (), C_PHYS); rigid(f, "head", rig_); return [a, b, c, e, f]
COLS = body_proxy(); C_A, C_B, C_S = coll("Colision cuerpo", C_PHYS), coll("Colision coletas", C_PHYS), coll("Colision cintas", C_PHYS)
for o in COLS: collider(o, .004)
cone = add("COL_falda", sheet(np.array([skirt(np.linspace(-math.pi, math.pi, 25)[:-1], t, .006) for t in np.linspace(.0, 1.1, 8)]), True), (), C_PHYS); rigid(cone, "hips", rig_); collider(cone, .004)
for o in COLS: C_A.objects.link(o); C_B.objects.link(o)
C_B.objects.link(cone)

# ---- proxies de tela.  Peso del grupo 'pin' (medido con physcheck.py): 1 = pegado al rig, .30 casi rígido, .20 suave, .10 suelto, 0 = sin guía
fade = lambda t, top, a, b: np.where(t < top, 1.0, a + (b - a) * np.clip((t - top) / (1 - top), 0, 1) ** .6)
NA, NTT = 56, 15; tt = np.linspace(0, 1.17, NTT); px_f = add("PX_falda", sheet(np.array([skirt(np.linspace(-math.pi, math.pi, NA + 1)[:-1], t) for t in tt]), True), (), C_PHYS); rigid(px_f, "hips", rig_)
t_v = np.repeat(tt, NA); pin(px_f, fade(t_v, .10, .19, .105)); cloth(px_f, C_A, mass=.12, tension=18, shear=12, bend=1.5, damp=4, air=1.2, gravity=.55, quality=8, gap=.006, end=END)
S = curve(TAIL, 160); _, SX, NY = transport(S[:, :3], (1, 0, .2), from_end=True); ix = np.r_[np.arange(0, 24, 4), np.linspace(24, 156, 26).astype(int)]; NS = 8; a_ = np.arange(NS) / NS * TAU; PXC = {}
G = S[ix, None, :3] + SX[ix, None] * (np.cos(a_)[None, :, None] * np.maximum(S[ix, 3], .016)[:, None, None] * .85) + NY[ix, None] * (np.sin(a_)[None, :, None] * np.maximum(S[ix, 4], .016)[:, None, None] * .85); tq = np.repeat(ix / 159, NS)
for s in "LR":
    part = sheet(G, True, (True, True)); o = add("PX_coleta." + s, part if s == "L" else part.mirror(), (), C_PHYS); rigid(o, "head", rig_); pin(o, np.r_[fade(tq, .13, .26, .135), 1.0, .135]); PXC[s] = o
    cloth(o, C_B, mass=.18, tension=30, shear=25, bend=4.0, damp=6, air=1.0, gravity=.8, quality=9, gap=.005, springs=True, end=END)
PXR = {}
for s, k in (("L", 1), ("R", -1)):
    Q = curve(ribbon_path(k), 16); T_, S_, N_ = frames(Q, (0, 1, .25)); w = np.interp(np.linspace(0, 1, 16), [0, .15, 1], [.013, .023, .038])[:, None]; o = add("PX_cinta." + s, sheet(np.stack([Q + S_ * w * f for f in (-1, -.33, .33, 1)], 1)), (), C_PHYS); rigid(o, "hips", rig_); t_ = np.repeat(np.linspace(0, 1, 16), 4)
    pin(o, fade(t_, .10, .20, .105)); cloth(o, C_S, mass=.10, tension=20, shear=15, bend=.8, damp=4, air=1.5, gravity=.7, quality=8, gap=.006, end=END); PXR[s] = o
collider(px_f, .006); C_S.objects.link(px_f)
sc.frame_set(1); bpy.context.view_layer.update()
for n in ("Falda", "Delantal", "Parche flor"): bind(O[n], px_f)
for s in "LR": bind(O["Coleta." + s], PXC[s]); bind(O["Cinta." + s], PXR[s])
for o in C_PHYS.all_objects: o.display_type = "WIRE"; o.hide_render = True

# ---- animación de prueba: pose A > reposo > giro > salto > pose de la ilustración
ARM = ("upper_arm", "forearm", "hand"); L1, L2 = np.linalg.norm(EL - SH), np.linalg.norm(WR - EL)
def clear():
    for b in rig_.pose.bones: b.rotation_euler = (0, 0, 0); b.location = (0, 0, 0)
    bpy.context.view_layer.update()
def snap(): return {b.name: tuple(b.rotation_euler) for b in rig_.pose.bones if b.name[:-2] in ARM or b.name in ("spine", "chest", "neck", "head")}
def arms(u, f, h_):
    for s, k in (("L", 1), ("R", -1)):
        for n, v in zip(ARM, (u, f, h_)): aim(rig_, f"{n}.{s}", (v[0] * k, v[1], v[2]))
def reach(target, elbow=(1, .6, 0)):
    """Brazo de dos huesos hacia un punto (lado izquierdo; el derecho es simétrico)."""
    for s, k in (("L", 1), ("R", -1)):
        bpy.context.view_layer.update(); h0 = np.array(rig_.pose.bones["upper_arm." + s].head); t = np.array(target, float) * [k, 1, 1]; v = t - h0; D = min(np.linalg.norm(v), (L1 + L2) * .998); v = unit(v); c = (L1 ** 2 + D ** 2 - L2 ** 2) / (2 * L1 * D); e = np.array(elbow, float) * [k, 1, 1]; e = unit(e - (e @ v) * v)
        el = h0 + v * L1 * c + e * L1 * math.sqrt(max(0, 1 - c * c)); aim(rig_, "upper_arm." + s, el - h0); aim(rig_, "forearm." + s, h0 + v * D - el)
POSE = {}; clear(); POSE["A"] = snap(); arms((.46, .03, -.89), (.40, -.10, -.91), (.42, -.12, -.88)); POSE["idle"] = snap(); clear(); arms((.86, .02, -.50), (.86, -.10, -.42), (.90, -.10, -.20)); POSE["spin"] = snap(); clear(); arms((.62, .10, -.78), (.66, -.12, -.70), (.80, -.10, -.35)); POSE["jump"] = snap()
clear(); PB = rig_.pose.bones; PB["spine"].rotation_euler = (math.radians(7), 0, 0); PB["chest"].rotation_euler = (math.radians(5), 0, 0); PB["neck"].rotation_euler = (math.radians(-3), 0, 0); PB["head"].rotation_euler = (math.radians(-4), 0, math.radians(5)); reach((.030, -.232, .872))
for s, k in (("L", 1), ("R", -1)): aim(rig_, "hand." + s, (-.42 * k, -.10, -.90))
POSE["front"] = snap(); clear(); PB["chest"].rotation_euler = (math.radians(3), 0, 0); reach((.235, -.300, .900)); [aim(rig_, "hand." + s, (.10 * k, -.75, -.65)) for s, k in (("L", 1), ("R", -1))]; POSE["via"] = snap(); clear()
def pose(n, f):
    for b, r in POSE[n].items(): PB[b].rotation_euler = r; PB[b].keyframe_insert("rotation_euler", frame=f)
for n, f in (("A", 1), ("A", 14), ("idle", 32), ("idle", 50), ("spin", 62), ("spin", 90), ("idle", 108), ("idle", 128), ("jump", 141), ("jump", 146), ("idle", 160), ("idle", 172), ("via", 186), ("front", 202), ("front", END)): pose(n, f)
for f, a in ((52, 0), (92, 360), (END, 360)): key(rig_, "root", f, rot=(0, 0, a))
for f, z in ((1, 0), (56, 0), (72, .025), (90, 0), (134, 0), (142, .20), (149, 0), (END, 0)): key(rig_, "root", f, loc=(0, 0, z))
for f, y, x in ((1, 0, 0), (122, 0, 0), (131, -.075, .01), (136, .0, 0), (149, -.005, 0), (154, -.070, .01), (166, 0, 0), (176, 0, 0), (200, -.012, 0), (END, -.012, 0)): key(rig_, "hips", f, loc=(x * 0, y, 0))
for f, a in ((14, 0), (48, -10), (62, 8), (92, 0)): PB["chest"].rotation_euler = (0, math.radians(a), 0); PB["chest"].keyframe_insert("rotation_euler", index=1, frame=f)
for s in "LR":
    for f, x in ((1, 0), (134, 0), (141, 28), (147, 6), (150, 0)): key(rig_, "ik_foot." + s, f, rot=(-x, 0, 0))
def prop(n, keys):
    for f, v in keys: rig_[n] = float(v); rig_.keyframe_insert(f'["{n}"]', frame=f)
prop("blink", [k_ for c in (40, 117, 206, 243) for k_ in ((c - 3, 0), (c, 1), (c + 2, 1), (c + 5, 0))]); prop("smile", ((56, 0), (62, 1), (166, 1), (174, 0)))
import time; t0 = time.time(); bake(1, END); print("HORNEADO", round(time.time() - t0), "s")
