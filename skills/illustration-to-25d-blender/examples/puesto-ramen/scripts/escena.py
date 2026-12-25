"""Puesto de ramen: el plano entero sin personaje, con las cosas del decorado hechas por código.   blender -b --python-exit-code 1 --python scripts/escena.py   -> puesto.blend

El fondo es el dibujo, sobre su geometría. El farol, la borla, el vapor y la lluvia son código (set25). El balanceo, el neón, el vapor y la cámara
salen del vídeo de H3: analisis/senales.json, medido con signals.py y scripts/medir.json. El sonido, de scripts/sonido.json. Todo junto: scripts/hacer.sh
"""
import json, os, sys
import numpy as np
P = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(P)
sys.path[:0] = [os.environ.get("KIT25", ""), P + "/../../skills/illustration-to-25d-blender/tools/blender", P + "/../../tools/blender"]      # desde el proyecto o desde examples/
import kit25 as k, set25 as t
OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "puesto.blend"
S = k.Stage((576, 1024), json.load(open("capas/fondo_cam.json"))["fov_deg"]["horizontal"], res=(1080, 1920), frames=124); sg = k.Signals("analisis/senales.json")
bg, mbg = k.background("capas/fondo.glb", "capas/fondo.png", S.coll("CALLE"), glow=.25, behind="capas/detras.png")
V = k.co(bg); uv = k.picture_uv(V); hondo = lambda u, v, r=.012: float(np.median(V[np.hypot(uv[:, 0] - u, (uv[:, 1] - v) * S.asp) < r][:, 1]))

# ---------------------------------------------------------------- farol: medido en el dibujo con grid.py, en anchos de imagen; w y z lo pasan a metros
D = hondo(.30, .070); eje, gancho = .271, (.262, .062); w = lambda x: x * D / S.f; o = S.place(*gancho, D); z = lambda v: -(v - gancho[1]) * w(S.asp); dx = w(eje - gancho[0]); FAROL = S.coll("FAROL");
colgar = S.empty("Gancho", o, coll=FAROL)
papel = t.glowing("Papel", (.97, .205, .085), edge=(.80, .055, .025), lines=t.stripes(across=17, around=6, width=.075, color=(.10, .008, .012), top=z(.163), bottom=z(.364), phase=.0, strength=.85)); negro = t.cel("Madera", (.055, .020, .012), shade=.10, high=.0); tinta = (.010, .004, .006)
cuerpo = [(.078, .1600), (.105, .1645), (.135, .1745), (.158, .1880), (.171, .2050), (.1765, .2350), (.1765, .2700), (.174, .3000), (.168, .3190), (.155, .3350), (.133, .3490), (.105, .3600), (.080, .3665)]
t.Shape().at((dx, 0, 0)).turn([(w(r), z(v)) for r, v in cuerpo], seg=72).make("Cuerpo", [papel], parent=colgar, ink=w(.0035), ink_color=tinta)
aro = lambda r, a, b: [(0, z(a)), (w(r * .96), z(a)), (w(r), z(a + .0015)), (w(r), z(b - .0015)), (w(r * .96), z(b)), (0, z(b))]
t.Shape().at((dx, 0, 0)).turn(aro(.0785, .1395, .1625), seg=48).turn(aro(.0755, .3655, .3880), seg=48).make("Tapas", [negro], parent=colgar, ink=w(.003), ink_color=tinta)
lazo = [(dx + w(a), 0, z(v)) for a, v in ((-.004, .108), (-.013, .092), (-.017, .070), (-.012, .058), (-.004, .060), (-.004, .070), (.006, .082), (.004, .098), (-.001, .108))]; t.Shape().tube(lazo, w(.0042)).tube([(dx, 0, z(.106)), (dx, 0, z(.142))], w(.0032)).make("Cuerda", [t.cel("Hierro", (.02, .012, .015), shade=.5)], parent=colgar)
borla = S.empty("Borla", (dx, 0, z(.389)), parent=colgar, coll=FAROL); zb = lambda v: -(v - .389) * w(S.asp); hilo = t.cel("Hilo", (.20, .045, .022), shade=.45, lines=t.stripes(around=16, width=.42, color=(.06, .012, .008)))
t.Shape().turn([(0, zb(.4155)), (w(.006), zb(.4155)), (w(.010), zb(.430)), (w(.0135), zb(.455)), (w(.0150), zb(.487)), (0, zb(.489))], seg=24).at((0, 0, zb(.410))).ball(w(.0085)).at().tube([(0, 0, 0), (0, 0, zb(.404))], w(.0026)).make("Flecos", [hilo], parent=borla, ink=w(.0022), ink_color=tinta)

# ---------------------------------------------------------------- movimiento y luz: los del vídeo
sg.swing(colgar, "farol"); t.spin(borla, t.hanging(sg.angles("farol"), arm=abs(z(.389)), length=abs(zb(.46)), damping=.10))
farol = t.Lamp("LuzFarol", (1, .36, .16), power=6 * D * D * .1, radius=w(.30), loc=(dx, w(-.02), z(.265)), parent=colgar, on=[mbg], wash=.55); t.halo("Halo", (dx, w(.19), z(.265)), w(.34), (1, .30, .16), .20, parent=colgar); sg.light(farol, "farol")
sg.light(mbg, "neon", box=(.757, .290, .872, .372), soft=.02); sg.light(mbg, "neon", box=(.875, .285, .94, .38), soft=.02, amount=.8); sg.light(mbg, "neon", box=(.76, .575, .85, .635), soft=.02, amount=.6)
d = hondo(.735, .72); obs, vapor = t.steam("Vapor", S.place(.728, .705, d), width=.19 * d / S.f, height=.46 * d / S.f, color=(.60, .73, .78), density=.42, rise=max(.10, sg.rise("vapor", d)) * 2.2, flat=.8, spread=1.3, curl=1.15, seed=3); sg.air(vapor, "vapor")
t.rain(count=170, near=D * .8, far=D * 3, speed=7, length=.16, width=.0016, slant=.03, color=(.55, .75, .85), opacity=.20)
sg.camera(focus=1.42)
k.finish(glow=.12, threshold=.8, vignette=.0, dispersion=.0, grain=.012, halation=.10, samples=32, motion_blur=.3); k.save(OUT)
