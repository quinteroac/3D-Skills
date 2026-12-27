#!/usr/bin/env python3
"""film.json, the script of the film -> the pages that OpenFilm plays. Picture and sound read the same plan, so a step is heard in the frame in which it is seen.

  film.py new  myfilm [--seconds 30] [--bpm 96] [--size 1080x1920]     a folder with everything in place and a script to fill in
  film.py build myfilm                                                  checks film.json, says what is wrong, and writes plan.json, page.html, engine/ and film.html
  film.py tempo --frames 30 [--fps 24] [--steps 2]                      the tempo at which a walk of so many frames steps on the beat, and the ones nearby

build only writes film.html the first time: from then on it is yours, to edit in OpenFilm Studio (--html writes it again). After build, score.py makes the sound.
Everything that film.json can say is in references/film.md. Standard library only."""
import argparse, json, math, os, re, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TIMES = {"at", "from", "to", "for", "pop", "show", "comet", "x", "stop"}
#       kind of layer: what it accepts besides show, sound
LAYERS = {"image": "x y scale fit depth blend alpha move bop repeat sky", "clip": "x y scale fit from start end rate hold alpha blend move", "strip": "x y scale depth pop bop", "thing": "x y scale flip turn depth bop move pin alpha blend", "fly": "from to path scale flap tilt wobble flip ease", "marks": "y every color width seed depth fill size scatter",
          "weather": "count size fall vary sway spin shape fill line glow depth seed speed slant color width", "stars": "to depth colors clear", "comet": "length path color fill", "twinkles": "y depth size colors", "rays": "r count full disc line depth color width", "birds": "x y scale color", "shore": "foam wet sand line line2 line3", "crowd": "y size color line along", "footprints": "line size", "shadow": "size", "draw": "*", "fill": "y to wave line width"}
PICTURED = ("image", "strip", "thing", "fly"); LONG = {"wave": 1.25, "pencil": .95, "jump": 1.05, "circle": .85, "wipe": .8, "fade": .6, "glitch": .35, "cut": 0}
#          surface: colour, fill, style, how high the dust flies
SURFACES = {"stone": ("#a7a2b6", None, "lines", 1), "wood": ("#b39a86", None, "lines", 1), "metal": ("#a9b4c4", None, "lines", 1), "wet": ("#8fb4dc", "#d5e8fa", "dots", 1), "snow": ("#a9bbe2", "#ffffff", "dots", 1), "sand": ("#e0b49a", None, "dots", 1), "gravel": ("#b8aa9c", None, "dots", 1), "grass": ("#9dbf8a", None, "dots", 1), "moon": ("#b3aabf", None, "dots", 1.7), "none": None}
SHAPES = "heart sparkle petal leaf star bubble confetti drop spark puff note".split(); MARKS = "line cracks covers pebbles dashes strokes tufts flowers mounds craters puddles".split(); WEATHER = "snow petals leaves confetti bubbles hearts fireflies dust embers rain".split()
notes = []


def say(x): notes.append(x)
def stop(x): raise SystemExit("film.json: " + x)


def beats(d, P, key=None):
    """"b12" where a time goes means beat 12"""
    if isinstance(d, dict): return {k: beats(v, P, k) for k, v in d.items()}
    if isinstance(d, list): return [beats(v, P, key) for v in d]
    if isinstance(d, str) and key in TIMES and re.fullmatch(r"b\d+(\.\d+)?", d): return round(float(d[1:]) * P, 6)
    return d


class Art:
    """finds the drawings by their name"""
    def __init__(s, root, folder): s.root, s.folder, s.index, s.pictures, s.art, s.clips = root, folder, {}, {}, {}, {}; J = os.path.join(root, folder, "capas.json"); s.index = json.load(open(J)) if os.path.exists(J) else {}

    def path(s, name):
        for f in ([name] if "." in os.path.basename(name) else [f"{s.folder}/{name}.{e}" for e in ("webp", "png", "jpg", "svg")]):
            if os.path.exists(os.path.join(s.root, f)): return f
        stop(f"there is no drawing \"{name}\" in {s.folder}/" + (f"; there are {', '.join(sorted(s.index))}" if s.index else ""))

    def use(s, name, where):
        s.pictures[name] = s.path(name); d = s.index.get(name)
        if not d:
            w, h = measure(os.path.join(s.root, s.pictures[name])) or stop(f"{where}: the size of {s.pictures[name]} cannot be read; make it with cutouts.py")
            d = dict(w=w, h=h, base=h)
        s.art[name] = d

    def loop(s, name, where):
        f = name if "/" in name else f"{s.folder}/{name}"; J = os.path.join(s.root, f, "loop.json")
        if not os.path.exists(J): stop(f"{where}: {f}/loop.json is missing; make it with loop.py")
        return f, json.load(open(J))


def measure(f):
    b = open(f, "rb").read(40)
    if b[:8] == b"\x89PNG\r\n\x1a\n": return int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")
    if b[12:16] == b"VP8X": return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
    if b[12:16] == b"VP8 ": return int.from_bytes(b[26:28], "little") & 0x3fff, int.from_bytes(b[28:30], "little") & 0x3fff
    if b[12:16] == b"VP8L": n = int.from_bytes(b[21:25], "little"); return (n & 0x3fff) + 1, (n >> 14 & 0x3fff) + 1
    if b[:2] == b"\xff\xd8":
        d = open(f, "rb").read(); i = 2
        while i < len(d) - 9:
            if d[i] != 255: i += 1; continue
            if 0xC0 <= d[i + 1] <= 0xCF and d[i + 1] not in (0xC4, 0xC8, 0xCC): return int.from_bytes(d[i + 7:i + 9], "big"), int.from_bytes(d[i + 5:i + 7], "big")
            i += 2 + int.from_bytes(d[i + 2:i + 4], "big")


def line(points, t):
    """a number, or [[t, value], ...] with a soft start and end"""
    if not isinstance(points, list): return points
    if t <= points[0][0]: return points[0][1]
    for (a, u), (b, v) in zip(points, points[1:]):
        if t < b: q = (t - a) / (b - a); return u + (v - u) * q * q * (3 - 2 * q)
    return points[-1][1]


def plan(root):
    F = json.load(open(os.path.join(root, "film.json"), encoding="utf-8")); bpm = F.get("bpm", 96); P = 60 / bpm; F = beats(F, P); W, H = F.setdefault("size", [1080, 1920]); fps = F.setdefault("fps", 24); D = F.get("seconds") or stop("\"seconds\" is missing: how long the film lasts"); art = Art(root, F.get("art", "capas"))
    known = "title size fps seconds bpm art palette fonts look looks horizon actor scenes bursts notes text texts ending start camera glitches music tune sounds loudness space levels seed scenes_js".split(); [say(f"\"{k}\" is not a word that film.json knows, and does nothing") for k in F if k not in known and not k.startswith("_")]
    out = dict(title=F.get("title", os.path.basename(os.path.abspath(root))), size=[W, H], fps=fps, seconds=D, bpm=bpm, palette={"ink": "#4a4654", "pencil": "rgba(96,92,110,.62)", "paper": "#fcfafb", **F.get("palette", {})}, fonts=F.get("fonts", {}), look=F.get("look", "paper"), looks=F.get("looks", []), start=F.get("start", {}), glitches=[], sprites={})
    S = F.get("scenes") or stop("\"scenes\" is missing"); a = F.get("actor"); ground = (a or {}).get("ground", round(H * .885)); out["ground"], out["horizon"] = ground, F.get("horizon", round(ground - H * .266))
    if S[0].get("from", 0): say("the first scene starts later than 0: before it there is only paper")
    # ---------------------------------------------------------------- scenes
    scenes, sounds, sprites = [], {"steps": [], "effects": [], "ambience": []}, out["sprites"]; put = lambda group, s: sounds[group].append(s); auto = lambda q, group, *d: [put(group, {**x}) for x in ([q] if isinstance(q, dict) else d if q is not False else [])]
    for i, s in enumerate(S):
        n = s.get("id") or stop(f"scene {i + 1} has no \"id\""); t0 = s.get("from", None if i else 0); t0 = stop(f"{n}: \"from\" is missing") if t0 is None else t0; end = S[i + 1].get("from", D) if i + 1 < len(S) else D
        if end <= t0: stop(f"{n}: it ends at {end:g} and starts at {t0:g}")
        [say(f"{n}: \"{k}\" is not a word of a scene, and does nothing") for k in s if k not in "id from enter step dust layers ambience play look sounds actor".split() and not k.startswith("_")]
        e = s.get("enter", "cut"); e = {"how": e} if isinstance(e, str) else dict(e); how = e.setdefault("how", "cut"); custom = how not in LONG
        if custom and not F.get("scenes_js", os.path.exists(os.path.join(root, "scenes.js"))): stop(f"{n}: there is no way to enter called \"{how}\"; there are {', '.join(LONG)}, or your own in scenes.js")
        long = e.pop("for", LONG.get(how, 1.0)); e.setdefault("from", max(0, t0 - .56 * long)); e.setdefault("to", e["from"] + long)
        if how == "glitch": out["glitches"].append({"at": e["from"], "for": max(.05, e["to"] - e["from"]), "amount": e.get("amount", 1)}); e["how"] = "cut"; e["said"] = "glitch"; e["from"] = e["to"] = t0
        if how == "cut": e["from"] = e["to"] = t0
        if i == 0: e = {"how": "cut", "from": t0, "to": t0}
        elif S[i - 1].get("from", 0) + 1e-6 > e["from"]: stop(f"{n}: its transition starts at {e['from']:g}, before the previous scene does")
        ly = []
        for l in s.get("layers") or stop(f"{n}: \"layers\" is missing"):
            if l == "actor" or (isinstance(l, dict) and l.get("actor")): ly.append({"actor": True}); continue
            if isinstance(l, str): l = {l: True}
            l = dict(l); k = next((k for k in LAYERS if k in l), None)
            if not k: stop(f"{n}: a layer of no known kind: {json.dumps(l, ensure_ascii=False)}. There are {', '.join(LAYERS)}, and \"actor\"")
            l["kind"] = k; bad = [q for q in l if q not in (k, "kind", "show", "sound") and q not in LAYERS[k].split() and LAYERS[k] != "*" and not q.startswith("_")]
            if bad: say(f"{n}, {k} {l[k] if isinstance(l[k], str) else ''}: \"{bad[0]}\" does nothing there; it takes {LAYERS[k]}")
            if k in PICTURED: art.use(l[k], n)
            if k == "clip": f, c = art.loop(l[k], n); art.clips[l[k]] = dict(folder=f, frames=c["frames"], fps=c["fps"])
            if k == "marks" and l[k] not in MARKS: stop(f"{n}: marks are {', '.join(MARKS)}")
            if k == "weather" and l[k] not in WEATHER: stop(f"{n}: weather is {', '.join(WEATHER)}")
            if k in ("thing", "strip", "marks", "birds", "crowd") and "y" not in l: stop(f"{n}: {k} {l[k]} needs \"y\", where it touches the ground")
            if k == "thing": l.setdefault("x", 0)
            if k == "fly":
                if not {"from", "to", "path"} <= set(l): stop(f"{n}: fly {l[k]} needs \"from\", \"to\" and \"path\"")
                auto(l.get("sound"), "effects")
            if k == "comet": auto(l.get("sound"), "effects", {"sound": "slide", "at": [l["comet"]], "pitch": 3, "up": -1.5, "size": .75, "level": -13})
            if k == "strip" and l.get("pop"): auto(l.get("sound"), "effects", {"sound": "pop", "at": l["pop"], "size": 1.3, "level": -13})
            for m in [l["move"]] if isinstance(l.get("move"), dict) and k == "thing" else l.get("move", []) if k == "thing" and isinstance(l.get("move"), list) else []:
                if isinstance(m, dict) and m.get("do") == "launch": auto(l.get("sound"), "effects", {"sound": "rocket", "at": [m["at"] - .1], "level": -5, "pan": .3})
                if isinstance(m, dict) and m.get("do") == "appear": auto(l.get("sound"), "effects", {"sound": "pop", "at": [m["at"]], "level": -9})
            ly.append(l)
        if a and s.get("actor", True) and not any(l.get("actor") for l in ly) and not any(l["kind"] == "clip" for l in ly): ly.append({"actor": True})
        mid = (e["from"] + e["to"]) / 2; surf = s.get("step", "stone")
        if surf not in SURFACES: stop(f"{n}: step is {', '.join(SURFACES)}")
        scenes.append({"id": n, "from": t0, "length": end - t0, "enter": e, "layers": ly, "step": surf, "mid": mid, "play": s.get("play", []), **({"look": s["look"]} if "look" in s else {})})
        if i: auto(e.get("sound"), "effects", *{"wave": [{"sound": "surf", "at": [e["from"] - .05], "size": 1.36 * (e["to"] - e["from"]), "level": -3}], "pencil": [{"sound": "scribble", "at": [e["from"]], "size": e["to"] - e["from"], "level": -4}], "jump": [{"sound": "boing", "at": [e["from"] - .08], "level": -9}, {"sound": "slide", "at": [e["from"]], "size": e["to"] - e["from"], "up": 1.25, "level": -9}], "circle": [{"sound": "whoosh", "at": [e["from"]], "size": 1.2, "level": -8}],
                   "wipe": [{"sound": "whoosh", "at": [e["from"]], "size": 1.3, "level": -5}], "glitch": [{"sound": "zap", "at": [out["glitches"][-1]["at"] if out["glitches"] else 0], "level": -6}]}.get(how, []))
        for q in s.get("ambience", []): q = {"sound": q} if isinstance(q, str) else dict(q); q.setdefault("from", max(0, e["from"])); q.setdefault("to", D if i + 1 == len(S) else None); q.setdefault("fade", [.5, .8]); put("ambience", q); q["_scene"] = i
        for q in s.get("sounds", []): put("effects", dict(q))
    for q in sounds["ambience"]:
        i = q.pop("_scene")
        if q["to"] is None: q["to"] = scenes[i + 1]["enter"]["to"]
    # ---------------------------------------------------------------- the character
    out.update(actor=None, steps=[], offset=[0, 0], x=[W / 2, W / 2], speed=0, scenes=scenes); n = math.ceil(D * fps) + 1
    if a:
        acts = a.get("acts") or [{"sprite": a.get("sprite") or stop("the actor needs \"sprite\": the folder that loop.py wrote"), "from": 0}]; acts = sorted((dict(q) for q in acts), key=lambda q: q.setdefault("from", 0)); scale = a.get("scale")
        for q in acts:
            k = q["sprite"]
            if k in sprites: continue
            f, c = art.loop(k, "actor"); walks = abs(c["speed"]) > 1; c["beats"] = q.get("beats", a.get("beats", c.get("steps", 2) if walks else 0)); sprites[k] = c; [art.pictures.__setitem__(f"{k}/{j}", f"{f}/{j:03d}.webp") for j in range(c["frames"])]; c["fps"] = q.get("fps", c["fps"])
            if c["beats"]:
                want = c["beats"] * P * fps
                if abs(want - c["frames"]) > .02 * c["frames"]: ok = 60 * fps * c["beats"] / c["frames"]; say(f"{k}: its cycle has {c['frames']} frames, and {c['beats']} beats at {bpm:g} bpm are {want:.1f}: some frames will be repeated or skipped. Without that: {ok:g} bpm" + (f", or {ok * 2:g} with \"beats\": {c['beats'] * 2}" if ok < 70 else ""))
        if not scale: scale = round(.424 * H / sprites[acts[0]["sprite"]]["tall"], 3); say(f"actor: \"scale\" was not given; {scale:g} makes it {round(sprites[acts[0]['sprite']]['tall'] * scale)} px tall")
        moves = [dict(m) for m in a.get("moves", [])]
        for s in scenes:
            e = s["enter"]
            if e["how"] == "jump" and not any(m.get("do") == "jump" and m["from"] < e["to"] and m["to"] > e["from"] for m in moves): moves.append({"do": "jump", "from": math.floor((e["from"] + .02) / P) * P, "to": math.ceil((e["to"] - .02) / P) * P, "height": round(.172 * H)})
        for m in moves:
            if m.get("do") not in ("jump", "float"): stop("the moves of the actor are jump and float; for another gesture, another sprite in \"acts\"")
            if m["do"] == "jump": m.setdefault("to", m["from"] + 2 * P)
            m.setdefault("height", round(.172 * H) if m["do"] == "jump" else 46)
        x0 = a.get("x", W / 2); act = lambda t: next((q for q in reversed(acts) if t >= q["from"] - 1e-6), acts[0]); own = a.get("speed")

        def speed(t):
            q = act(t); s = sprites[q["sprite"]]
            if "speed" in q or own is not None: return q.get("speed", own)
            return -s["speed"] * s["frames"] / (s["beats"] * P) * scale * s.get("scale", 1) if s["beats"] and abs(s["speed"]) > 1 else 0.0

        gone, xs, off = 0.0, [], []
        for i in range(n):                                               # what the feet walk is shared between the figure, if it moves on the screen, and the ground
            t = i / fps; x = line(x0, t) if a.get("follow", True) else line(x0, 0) + gone; xs.append(round(x, 3)); off.append(round(gone - (x - xs[0]), 3)); gone += speed(t) / fps
        out["x"], out["offset"], out["speed"] = xs, off, speed(0); out["actor"] = {"scale": scale, "high": round(sprites[acts[0]["sprite"]]["tall"] * scale), "acts": [{"sprite": q["sprite"], "from": q["from"]} for q in acts], "moves": moves}
        scene = lambda t: next((s for s in reversed(scenes) if t >= (s["mid"] - .05 if s is not scenes[0] else -1)), scenes[0]); air = lambda t: any(m["do"] == "jump" and m["from"] + .1 < t < m["to"] - .1 for m in moves); lands = [m["to"] for m in moves if m["do"] == "jump"]; shown = lambda s: any(l.get("actor") for l in s["layers"])
        looks = {s["id"]: next((x.get("dust") for x in S if x["id"] == s["id"]), None) for s in scenes}; j = 0
        for q, r in zip(acts, acts[1:] + [{"from": D}]):
            s = sprites[q["sprite"]]
            if not s["beats"] or not s["speed"]: ts = [t for t in lands if q["from"] <= t < r["from"]]
            else: d = P * s["beats"] / s.get("steps", 2); ts = [k * d for k in range(math.ceil(q["from"] / d - 1e-6), math.ceil(r["from"] / d - 1e-6))]; ts = sorted(ts + [t for t in lands if q["from"] <= t < r["from"] and all(abs(t - u) > .06 for u in ts)])
            for t in ts:
                c = scene(t)
                if air(t) or t >= D or not shown(c): continue
                m = next((m for m in moves if m["do"] == "float" and m["from"] + .3 < t < m.get("to", D)), None); z = SURFACES[c["step"]]; u = looks[c["id"]]; dust = False if u is False or not z else {"color": z[0], "fill": z[1], "style": z[2], **(u if isinstance(u, dict) else {"color": u, "style": "dots", "fill": None} if u else {})}; k = min(int(t * fps), n - 1)
                out["steps"].append({"n": j, "t": round(t, 5), "scene": c["id"], "on": c["step"], "strong": any(abs(t - q_) < .01 for q_ in lands), "y": ground + (6 if j % 2 else -8), "foot": round(xs[k] + (s.get("foot", s["center"]) - s["center"]) * scale, 1), "dust": dust, "high": z[3] if z else 1}); j += 1
    # ---------------------------------------------------------------- on top of everything
    out["bursts"] = []
    for b in F.get("bursts", []):
        b = {"shape": "sparkle", "x": W / 2, "y": H * .35, **b}; b.setdefault("count", {"petal": 22, "confetti": 30, "leaf": 14}.get(b["shape"], 6))
        if b["shape"] not in SHAPES: stop(f"the shapes of a burst are {', '.join(SHAPES)}")
        out["bursts"].append(b); auto(b.get("sound"), "effects", {"sound": {"heart": "pop", "bubble": "pop", "drop": "drop", "note": "pop", "puff": "pop"}.get(b["shape"], "gleam"), "at": [b["at"]], "pitch": 1.2, "size": .8, "level": -11, "pan": round((b["x"] / W - .5) * .8, 2)})
    N = F.get("notes", []); N = {"at": N} if isinstance(N, list) else dict(N); N["at"] = beats(N.get("at", []), P, "at"); N.setdefault("x", W * .59); N.setdefault("y", H * .48); out["notes"] = N; out["camera"] = [{"at": 0, "zoom": 1, "x": W / 2, "y": H / 2, "turn": 0, "shake": 0, **c} for c in F.get("camera", [])]; out["glitches"] += [{"for": .3, "amount": 1, **g} for g in F.get("glitches", [])]
    for g in F.get("glitches", []): auto(g.get("sound"), "effects", {"sound": "zap", "at": [g["at"]], "size": 1.2, "level": -7})
    out["text"] = []
    for l in F.get("text", F.get("texts", [])):
        l = {"at": 0, "to": D, **l}; l.get("say") or stop("a text has no \"say\""); out["text"].append(l)
        if l.get("how") == "type": v = l.get("speed", 18); auto(l.get("sound"), "effects", {"sound": "key", "at": [round(l["at"] + (i + 1) / v, 3) for i, c in enumerate(l["say"]) if c not in " \n"], "level": -12, "vary": .12})
    z = F.get("ending")
    if z:
        z = {"how": z} if isinstance(z, str) else dict(z); z.setdefault("how", "circle"); z.setdefault("from", D - 1.25); z.setdefault("radius", round(.37 * W)); z.setdefault("pop", z["from"] + P)
        if z["how"] not in ("circle", "fade", "none"): stop("the ending is circle, fade or none")
        if z["how"] == "circle": auto(z.get("sound"), "effects", {"sound": "whoosh", "at": [z["from"] - .05], "size": .8, "level": -12}, *([{"sound": "pop", "at": [z["pop"]], "level": -6}] if z.get("shape") else []))
    out["ending"] = z; out["looks"] = [{"from": 0, "to": D + 1, **l} for l in out["looks"]]
    if os.path.exists(os.path.join(root, "scenes.js")): out["custom"] = "scenes.js"
    elif any(l.get("kind") == "draw" for s in scenes for l in s["layers"]): stop("a layer \"draw\" needs scenes.js in the folder of the film")
    # ---------------------------------------------------------------- sound
    by = {}
    for s in out["steps"]: by.setdefault((s["on"], s["strong"]), []).append(s["t"])
    for (on, strong), ts in by.items():
        if on != "none": put("steps", {"sound": "step", "on": on, "at": ts, "level": 4 if strong else 0})
    for q in F.get("sounds", []): put("ambience" if "at" not in q else "effects", dict(q))
    m = F.get("music"); m = {"file": m} if isinstance(m, str) else m; out.update(sound=sounds, music=m, tune=F.get("tune"), loudness=F.get("loudness", -16), space=F.get("space", "room"), levels=F.get("levels", {}), seed=F.get("seed", 1)); out["pictures"], out["art"], out["clips"] = art.pictures, art.art, art.clips
    if m and not os.path.exists(os.path.join(root, m["file"])): say(f"the music {m['file']} does not exist yet")
    if any(s["play"] for s in scenes) and not out["tune"]: stop("\"play\" needs \"tune\": {\"chords\": [\"C\", \"G\"], \"beats\": 2}, to know which notes to play")
    for s in scenes: s["layers"] = s["layers"] or stop(f"{s['id']}: no layers")
    late = [f"{k} at {q.get('at', q.get('from', 0)):g}" for k in ("bursts", "text", "glitches") for q in out[k] if q.get("at", 0) >= D]
    if late: say(f"after the end of the film: {', '.join(late)}")
    return out


PAGE = """<!doctype html>
<html>
<head><meta charset="utf-8"><title>{title}</title></head>
<body>
<script type="module">
import {{ film }} from './engine/engine.js';
let draw; window.film = {{ duration: {seconds:g}, ready: film().then(f => {{ draw = f.frame; return draw(0); }}), frame: t => draw(t) }};
</script>
</body>
</html>
"""
TRACKS = ("music", "steps", "effects", "ambience")


def write(root, P, html):
    json.dump(P, open(os.path.join(root, "plan.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); os.makedirs(os.path.join(root, "engine"), exist_ok=True); [shutil.copy(os.path.join(HERE, "engine", f), os.path.join(root, "engine", f)) for f in ("engine.js", "kit.js", "looks.js")]; open(os.path.join(root, "page.html"), "w", encoding="utf-8").write(PAGE.format(**P)); f = os.path.join(root, "film.html")
    if html or not os.path.exists(f):
        o = ["<!doctype html>", "<html>", "<head>", '<meta charset="utf-8">', f"<title>{P['title']}</title>", f'<meta name="viewport" content="width={P["size"][0]}, height={P["size"][1]}">', "</head>", "<body>", "<section>", '  <iframe id="film" src="page.html"></iframe>', "</section>"]
        for t in TRACKS: o += ["<section>", f'  <audio id="{t}" src="assets/{t}.wav"></audio>', "</section>"]
        open(f, "w", encoding="utf-8").write("\n".join(o + ["</body>", "</html>", ""]))


def report(P):
    d = 60 / P["bpm"]; print(f"{P['title']}: {P['seconds']:g} s, {P['size'][0]}x{P['size'][1]} at {P['fps']:g} fps, {P['bpm']:g} beats per minute, {round(P['seconds'] * P['fps'])} frames, look {json.dumps(P['look'])}")
    for s in P["scenes"]: print(f"  {s['from']:6.2f}  beat {s['from'] / d:5.1f}  {s['id']:12} {s['enter'].get('said', s['enter']['how']):7} {len(s['layers'])} layers" + (f", steps on {s['step']}, ground moves {P['offset'][min(len(P['offset']) - 1, int((s['from'] + s['length']) * P['fps']))] - P['offset'][int(s['from'] * P['fps'])]:.0f} px" if P["actor"] and any(l.get("actor") for l in s["layers"]) else ""))
    if P["actor"]: print(f"  the character: {P['actor']['high']} px tall, the ground passes at {abs(P['speed']) / P['fps']:.1f} px per frame, {len(P['steps'])} steps")
    off = [s["id"] for s in P["scenes"][1:] if abs(s["from"] / d - round(s["from"] / d)) > .02]
    if off: print(f"  not on a beat: {', '.join(off)} (\"from\": \"b12\" is beat 12)")
    for q in notes: print("  - " + q)


def new(a):
    if os.path.exists(os.path.join(a.folder, "film.json")): raise SystemExit(f"{a.folder}/film.json already exists")
    W, H = map(int, a.size.lower().split("x")); P = 60 / a.bpm; bars = max(1, round(a.seconds / P / 2 / 4)) * 4; [os.makedirs(os.path.join(a.folder, d), exist_ok=True) for d in ("ref", "prompts", "video", "capas", "musica", "assets", "analisis", "renders")]
    s = {"title": os.path.basename(os.path.abspath(a.folder)), "size": [W, H], "fps": 24, "seconds": a.seconds, "bpm": a.bpm, "look": "paper", "actor": {"sprite": "personaje", "x": W // 2, "ground": round(.885 * H)}, "music": {"file": "musica/cancion.flac"},
         "scenes": [{"id": "uno", "from": 0, "step": "stone", "layers": [{"image": "uno_lejos", "depth": .1, "blend": "multiply"}, {"marks": "cracks", "y": [round(H * .76), round(H * .84), round(H * .94)]}, {"shadow": "rgba(240,214,222,.9)"}, "actor"]}, {"id": "dos", "from": f"b{bars}", "enter": "wipe", "step": "grass", "layers": [{"image": "dos_lejos", "depth": .1, "blend": "multiply"}, {"marks": "tufts", "y": [round(H * .76), round(H * .94)]}, {"shadow": "rgba(206,226,200,.9)"}, "actor"]}], "ending": {"how": "circle", "shape": "heart"}}
    json.dump(s, open(os.path.join(a.folder, "film.json"), "w"), indent=1, ensure_ascii=False); print(f"{a.folder}/film.json. Put the drawings in capas/ (loop.py, cutouts.py), complete the script, and film.py build {a.folder}")


def tempo(a):
    for k in range(-4, 5): f = a.frames + k; b = 60 * a.fps * a.steps / f; print(f"{'->' if not k else '  '} {f} frames per cycle, {f / a.steps:g} per step: {b:6.2f} bpm" + ("   whole frames in every step" if f % a.steps == 0 else ""))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="do", required=True)
    c = s.add_parser("new"); c.add_argument("folder"); c.add_argument("--seconds", type=float, default=30); c.add_argument("--bpm", type=float, default=96); c.add_argument("--size", default="1080x1920"); c = s.add_parser("build"); c.add_argument("folder", nargs="?", default="."); c.add_argument("--html", action="store_true"); c = s.add_parser("tempo"); c.add_argument("--frames", type=int, required=True); c.add_argument("--fps", type=float, default=24); c.add_argument("--steps", type=int, default=2); a = p.parse_args()
    if a.do == "build": root = os.path.dirname(a.folder) or "." if a.folder.endswith(".json") else a.folder; Q = plan(root); write(root, Q, a.html); report(Q)
    else: {"new": new, "tempo": tempo}[a.do](a)
