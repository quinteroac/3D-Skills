#!/usr/bin/env python3
"""Escribe puppet.json (huesos, capas, expresiones y clips) de la oficinista con su gato:  python3 scripts/crear_puppet.py
Todo está en píxeles del dibujo maestro (1792 x 2688). El formato se explica en references/puppet.md de la skill."""
import json, os
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
E = json.load(open("capas/ojos/eyes.json"))
CABEZA = {"at": [915, 600], "size": [360, 500], "height": 230}; TORSO = {"at": [960, 1750], "size": [520, 900], "height": 110}; GATO = {"at": [735, 1910], "size": [260, 280], "height": 90}

huesos = {
    "raiz": {"at": [950, 2600]}, "cadera": {"parent": "raiz", "at": [950, 2400], "to": [950, 2150]}, "pecho": {"parent": "cadera", "at": [960, 1950], "to": [960, 1330]},
    "cuello": {"parent": "pecho", "at": [1000, 1190], "to": [1010, 980]}, "cabeza": {"parent": "cuello", "at": [1005, 1060], "to": [915, 400], "z": 30},
    # cara
    "iris_i": {"parent": "cabeza", "at": [778, 773]}, "iris_d": {"parent": "cabeza", "at": [1046, 718]}, "ceja_i": {"parent": "cabeza", "at": [710, 705]}, "ceja_d": {"parent": "cabeza", "at": [1015, 640]},
    "boca": {"parent": "cabeza", "at": [944, 965]}, "ojos_abiertos": {"parent": "cabeza", "at": [915, 745]}, "ojos_felices": {"parent": "cabeza", "at": [915, 745]},
    # pelo
    "craneo": {"parent": "cabeza", "at": [905, 330], "to": [905, 200]}, "flequillo_1": {"parent": "cabeza", "at": [880, 430]}, "flequillo_2": {"parent": "flequillo_1", "at": [885, 600], "to": [885, 770]},
    "mechon_i1": {"parent": "cabeza", "at": [655, 720]}, "mechon_i2": {"parent": "mechon_i1", "at": [700, 1010]}, "mechon_i3": {"parent": "mechon_i2", "at": [660, 1290], "to": [600, 1570]},
    "mechon_d1": {"parent": "cabeza", "at": [1145, 720]}, "mechon_d2": {"parent": "mechon_d1", "at": [1140, 1040]}, "mechon_d3": {"parent": "mechon_d2", "at": [1190, 1290], "to": [1360, 1420]},
    "lado_i": {"parent": "cabeza", "at": [555, 700], "to": [535, 1060]}, "lado_d1": {"parent": "cabeza", "at": [1290, 720]}, "lado_d2": {"parent": "lado_d1", "at": [1360, 990], "to": [1480, 1200]},
    "atras_i1": {"parent": "cabeza", "at": [540, 850]}, "atras_i2": {"parent": "atras_i1", "at": [430, 1250]}, "atras_i3": {"parent": "atras_i2", "at": [330, 1600], "to": [300, 1950]},
    "atras_c1": {"parent": "cabeza", "at": [900, 1100]}, "atras_c2": {"parent": "atras_c1", "at": [900, 1600], "to": [900, 2150]},
    "atras_d1": {"parent": "cabeza", "at": [1290, 850]}, "atras_d2": {"parent": "atras_d1", "at": [1390, 1300]}, "atras_d3": {"parent": "atras_d2", "at": [1440, 1650], "to": [1450, 1950]},
    # brazos
    "hombro_t": {"parent": "pecho", "at": [480, 1130], "to": [330, 1950]}, "codo_t": {"parent": "hombro_t", "at": [310, 1990], "to": [400, 1560]}, "mano_t": {"parent": "codo_t", "at": [410, 1500], "to": [650, 1240]},
    "hombro_g": {"parent": "pecho", "at": [1540, 1250], "to": [1500, 1980]}, "codo_g": {"parent": "hombro_g", "at": [1470, 2080], "to": [1090, 2230]}, "mano_g": {"parent": "codo_g", "at": [1000, 2180], "to": [640, 2200]},
    # gato
    "gato": {"parent": "raiz", "at": [860, 2420], "to": [820, 2200], "z": 60}, "gato_lomo": {"parent": "gato", "at": [1100, 2300], "to": [1350, 2350]}, "gato_cabeza": {"parent": "gato", "at": [745, 2090], "to": [735, 1900], "z": 90},
    "oreja_i": {"parent": "gato_cabeza", "at": [615, 1815], "to": [575, 1665]}, "oreja_d": {"parent": "gato_cabeza", "at": [935, 1835], "to": [1000, 1755]},
    "gato_ojos_abiertos": {"parent": "gato_cabeza", "at": [735, 1910]}, "gato_ojos_cerrados": {"parent": "gato_cabeza", "at": [735, 1910]},
    "cola_1": {"parent": "gato", "at": [1440, 2430]}, "cola_2": {"parent": "cola_1", "at": [1390, 2560]}, "cola_3": {"parent": "cola_2", "at": [1200, 2570], "to": [980, 2490]},
}
cara = lambda n, img, huesos=("cabeza",), **k: {"name": n, "image": img, "bones": list(huesos), "relief": [CABEZA], "cell": 24, **k}
capas = [
    {"name": "pelo_atras", "image": "capas/pelo_atras.png", "z": -90, "relief": [{**CABEZA, "size": [420, 560], "height": -120}], "cell": 60, "sharp": 3, "bones": ["craneo", "atras_i1", "atras_i2", "atras_i3", "atras_c1", "atras_c2", "atras_d1", "atras_d2", "atras_d3"], "pull": {"craneo": 2}},
    {"name": "cuerpo", "image": "capas/cuerpo.png", "relief": [TORSO], "cell": 60, "sharp": 5, "bones": ["cadera", "pecho", "cuello"]},
    *[cara(f"blanco_{l}", f"capas/ojos/white_{l}.png", z=-12) for l in "id"], *[cara(f"iris_{l}", f"capas/ojos/iris_{l}.png", [f"iris_{l}"], z=-6) for l in "id"],
    cara("cara", "capas/cara.png", cell=40), *[cara(f"parpado_{l}", f"capas/ojos/lid_{l}.png", ["ojos_abiertos"], cell=8, shapes=E[l]["lid"]) for l in "id"], *[cara(f"pestana_{l}", f"capas/ojos/lash_{l}.png", ["ojos_abiertos"], cell=8, shapes=E[l]["lash"]) for l in "id"],
    cara("ojos_felices", "capas/ojos_felices.png", ["ojos_felices"]), *[cara(f"ceja_{l}", f"capas/ceja_{l}.png", [f"ceja_{l}"]) for l in "id"], cara("boca", "capas/boca.png", ["boca"]),
    {"name": "pelo_frente", "image": "capas/pelo_frente.png", "z": 25, "relief": [{**CABEZA, "size": [420, 560], "height": 265}], "cell": 36, "sharp": 3.5, "bones": ["craneo", "flequillo_1", "flequillo_2", "mechon_i1", "mechon_i2", "mechon_i3", "mechon_d1", "mechon_d2", "mechon_d3", "lado_i", "lado_d1", "lado_d2"], "pull": {"craneo": 1.8}},
    {"name": "brazo_arriba", "image": "capas/brazo_arriba.png", "z": 70, "cell": 60, "bones": ["hombro_t"]},
    {"name": "antebrazo", "image": "capas/antebrazo.png", "z": 150, "cell": 50, "sharp": 5, "bones": ["codo_t", "mano_t"]},
    {"name": "gato_cuerpo", "image": "capas/gato_cuerpo.png", "z": 60, "relief": [{"at": [1000, 2300], "size": [520, 330], "height": 60}], "cell": 60, "bones": ["gato", "gato_lomo"]}, {"name": "gato_cola", "image": "capas/gato_cola.png", "z": 90, "cell": 36, "sharp": 3, "bones": ["cola_1", "cola_2", "cola_3"]},
    {"name": "brazo_gato", "image": "capas/brazo_gato.png", "z": 100, "cell": 50, "bones": ["hombro_g", "codo_g", "mano_g"]},
    {"name": "gato_cabeza", "image": "capas/gato_cabeza.png", "z": 90, "relief": [GATO], "cell": 36, "sharp": 5, "bones": ["gato_cabeza", "oreja_i", "oreja_d"], "pull": {"gato_cabeza": 1.4}}, {"name": "gato_ojos_cerrados", "image": "capas/gato_ojos_cerrados.png", "z": 90, "relief": [GATO], "cell": 24, "bones": ["gato_ojos_cerrados"]},
]
o = lambda b, **k: {"bone": b, **k}; onda = lambda *w: {"wave": [list(q) for q in w]}; claves = lambda *q: {"keys": [list(x) for x in q]}
pelo = [o(b, roll=onda((g, 1, f), (g * .5, 2, f + .3))) for b, g, f in (("flequillo_2", .5, .1), ("mechon_i2", .5, .2), ("mechon_i3", 1., .3), ("mechon_d2", .5, .25), ("mechon_d3", 1., .35), ("lado_i", .4, .15), ("lado_d2", .6, .2), ("atras_i2", .5, .2), ("atras_i3", .8, .3), ("atras_c2", .5, .25), ("atras_d2", .5, .2), ("atras_d3", .8, .3))]
clips = {
    "reposo": {"seconds": 6, "loop": True, "tracks": [
        o("pecho", y=onda((-4, 2, 0)), sy={"base": 1, "wave": [[.004, 2, 0]]}, roll=onda((.25, 1, .1))), o("cuello", y=onda((-1.5, 2, .95))), o("cabeza", roll=onda((.7, 1, .05)), pitch=onda((.6, 2, .15)), yaw=onda((.8, 1, .4))),
        o("hombro_t", roll=onda((.35, 2, .05))), o("codo_t", roll=onda((-.5, 2, .1))), o("mano_t", roll=onda((.5, 1, .2))), o("hombro_g", roll=onda((-.2, 2, .05))), o("mano_g", x=onda((2, 1, .3))), *pelo,
        o("gato", sy={"base": 1, "wave": [[.008, 3, 0]]}), o("gato_lomo", y=onda((-3, 3, .05))), o("gato_cabeza", roll=onda((.9, 1, .3)), y=onda((-1.5, 3, .1)), pitch=onda((1, 1, .7))),
        o("oreja_i", roll=claves((0, 0), (2.5, 0), (2.58, -13), (2.68, 3), (2.76, -9), (2.9, 0), (6, 0))), o("oreja_d", roll=claves((0, 0), (4.6, 0), (4.7, 10), (4.85, 0), (6, 0))),
        o("cola_1", roll=onda((.8, 1, .1))), o("cola_2", roll=onda((1.6, 1, .0), (.6, 2, .2))), o("cola_3", roll=onda((5, 1, .9), (2.5, 2, .1)))]},
    "sorbo": {"seconds": 4.6, "quiet": True, "tracks": [
        o("hombro_t", roll=claves((0, 0), (1.3, -9), (2.9, -9), (4.3, 0), (4.6, 0)), y=claves((0, 0), (1.3, -28), (2.9, -28), (4.3, 0), (4.6, 0))), o("codo_t", roll=claves((0, 0), (1.3, 10), (2.9, 10), (4.3, 0), (4.6, 0))),
        o("mano_t", roll=claves((0, 0), (1.2, -2), (1.8, -7), (2.6, -7), (3.2, -1), (4.3, 0), (4.6, 0)), sy=claves((0, 1), (1.3, 1), (1.8, .94), (2.6, .94), (3.1, 1), (4.6, 1)), x=claves((0, 0), (1.3, 40), (2.9, 40), (4.2, 0), (4.6, 0)), y=claves((0, 0), (1.3, -135), (1.8, -172), (2.6, -172), (4.2, 0), (4.6, 0))),
        o("cabeza", pitch=claves((0, 0), (1.2, 7), (1.9, -1), (2.6, -1), (3.4, 3), (4.4, 0), (4.6, 0)), roll=claves((0, 0), (1.2, -2), (2.8, -2), (4.2, 0), (4.6, 0)), x=claves((0, 0), (1.3, -22), (2.8, -22), (4.2, 0), (4.6, 0)), y=claves((0, 0), (1.3, 16), (1.9, 6), (2.6, 6), (4.2, 0), (4.6, 0))),
        o("pecho", y=claves((0, 0), (1.6, -6), (3, 3), (4.6, 0)))], "shapes": {"blink": claves((0, 0), (1.1, 0), (1.45, 1), (2.8, 1), (3.15, 0), (4.6, 0)), "mouth_round": claves((0, 0), (.9, 0), (1.3, .7), (2.7, .7), (3.2, 0), (4.6, 0)), "mouth_open": claves((0, 0), (.9, 0), (1.3, .2), (2.7, .2), (3.1, 0), (4.6, 0))}},
    "acariciar": {"seconds": 5, "quiet": True, "tracks": [
        o("mano_g", x=claves((0, 0), (.7, -34), (1.4, 26), (2.1, -34), (2.8, 26), (3.5, -34), (4.3, 0), (5, 0)), y=claves((0, 0), (.7, -10), (1.4, 4), (2.1, -10), (2.8, 4), (3.5, -10), (4.3, 0), (5, 0))), o("codo_g", roll=claves((0, 0), (.7, 1.5), (1.4, -1), (2.1, 1.5), (2.8, -1), (3.5, 1.5), (4.3, 0), (5, 0))),
        o("cabeza", pitch=claves((0, 0), (.9, 8), (4, 8), (5, 0)), roll=claves((0, 0), (.9, -3), (4, -3), (5, 0))), o("iris_i", y=claves((0, 0), (.6, 9), (4.2, 9), (4.8, 0), (5, 0)), x=claves((0, 0), (.6, -5), (4.2, -5), (4.8, 0), (5, 0))), o("iris_d", y=claves((0, 0), (.6, 9), (4.2, 9), (4.8, 0), (5, 0)), x=claves((0, 0), (.6, -5), (4.2, -5), (4.8, 0), (5, 0))),
        o("gato_cabeza", roll=claves((0, 0), (.8, 7), (1.5, 3), (2.2, 8), (2.9, 4), (3.6, 7), (4.6, 0), (5, 0)), y=claves((0, 0), (.8, 6), (3.6, 6), (4.6, 0), (5, 0))), o("oreja_i", roll=claves((0, 0), (.6, -12), (3.8, -12), (4.6, 0), (5, 0))), o("oreja_d", roll=claves((0, 0), (.6, 12), (3.8, 12), (4.6, 0), (5, 0))),
        o("cola_3", roll=claves((0, 0), (.8, 14), (1.8, -8), (2.8, 14), (3.8, -4), (5, 0)))], "shapes": {"blink": claves((0, 0), (.6, .3), (4.2, .3), (5, 0))}, "variants": {"gato_ojos": [[0, "abiertos"], [.7, "cerrados"], [4.2, "abiertos"]]}},
}
juego = {
    "look": {"turn": [{"bone": "cabeza", "yaw": 11, "pitch": 7, "roll": 2.5}, {"bone": "cuello", "yaw": 2}, {"bone": "pecho", "yaw": 3, "pitch": 1}, {"bone": "gato_cabeza", "yaw": 9, "pitch": 6}], "move": [{"bone": "iris_i", "x": 15, "y": 9}, {"bone": "iris_d", "x": 15, "y": 9}]},
    "blinks": [{"shape": "blink", "every": [2.2, 5.5], "close": .07, "hold": .04, "open": .14}, {"variant": "gato_ojos", "to": "cerrados", "every": [3, 8], "hold": .12}],
    "variants": {"ojos": {"abiertos": "ojos_abiertos", "felices": "ojos_felices"}, "gato_ojos": {"abiertos": "gato_ojos_abiertos", "cerrados": "gato_ojos_cerrados"}},
    "talk": {"open": "mouth_open", "wide": "mouth_wide", "round": "mouth_round", "amount": .55, "syllable": .22},
    "expressions": {"neutra": {"variants": {"ojos": "abiertos"}}, "sonrisa": {"values": {"cejas": .4, "mouth_smile": .75}, "variants": {"ojos": "abiertos"}}, "alegre": {"values": {"cejas": .8, "mouth_smile": 1, "mouth_open": .6}, "variants": {"ojos": "felices"}},
                    "sorpresa": {"values": {"cejas": 1.6, "mouth_open": .5, "mouth_round": .8}, "variants": {"ojos": "abiertos"}}, "molesta": {"values": {"enfado": 1, "blink": .28, "mouth_sad": .5}, "variants": {"ojos": "abiertos"}}, "triste": {"values": {"pena": 1, "blink": .34, "mouth_sad": 1}, "variants": {"ojos": "abiertos"}}},
    "faceBones": [{"value": "cejas", "bone": "ceja_i", "y": -11}, {"value": "cejas", "bone": "ceja_d", "y": -11}, {"value": "enfado", "bone": "ceja_i", "x": 6, "y": 9, "roll": 10}, {"value": "enfado", "bone": "ceja_d", "x": -6, "y": 11, "roll": -9}, {"value": "pena", "bone": "ceja_i", "y": -16, "roll": -20}, {"value": "pena", "bone": "ceja_d", "y": -12, "roll": 18}, {"value": "pena", "bone": "cabeza", "y": 14, "roll": -5}, {"value": "pena", "bone": "iris_i", "y": 8}, {"value": "pena", "bone": "iris_d", "y": 8}, {"value": "cejas", "bone": "cabeza", "y": -2}],
    "springs": [{"bones": ["flequillo_1", "flequillo_2"], "tip": [0, -170], "stiffness": 140, "drag": 7, "limit": 7, "wind": .8}, {"bones": ["mechon_i1", "mechon_i2", "mechon_i3"], "tip": [-60, -280], "stiffness": 60, "drag": 5, "limit": 12, "wind": 1.6}, {"bones": ["mechon_d1", "mechon_d2", "mechon_d3"], "tip": [170, -130], "stiffness": 60, "drag": 5, "limit": 12, "wind": 1.6},
                {"bones": ["lado_i"], "tip": [-20, -360], "stiffness": 80, "drag": 6, "limit": 8, "wind": 1.2}, {"bones": ["lado_d1", "lado_d2"], "tip": [120, -210], "stiffness": 80, "drag": 6, "limit": 8, "wind": 1.2}, *[{"bones": [f"atras_{l}1", f"atras_{l}2"] + ([f"atras_{l}3"] if l != "c" else []), "tip": t, "stiffness": 45, "drag": 5, "limit": 12, "wind": 1.4} for l, t in (("i", [-30, -350]), ("c", [0, -550]), ("d", [10, -300]))]],
}
json.dump({"name": "oficinista", "canvas": [1792, 2688], "px_per_m": 3125, "ground": [950, 2688], "fps": 30, "bones": huesos, "parts": capas, "clips": clips, "runtime": juego}, open("puppet.json", "w"), indent=1, ensure_ascii=False); print("puppet.json", len(huesos), "huesos", len(capas), "capas")
