"""Resolve actor-local rigs in one master canvas, then bake synchronized actions."""

from copy import deepcopy
import json
import math
import re

from PIL import Image

from contacts import bake, sample


def name(s):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,47}", s) or "__" in s:
        raise ValueError(f"Use a short ASCII identifier without double underscores: {s}")
    return s


def ref(s):
    actor, bone = s.split(".")
    key = name(actor) + "__" + name(bone)
    if len(key) > 55:
        raise ValueError("Long Blender identifier: " + key)
    return key


def local_path(root, file):
    path = (root / file).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f"Expected a project-local file: {file}")
    return path


def rig_data(scene, root):
    bones, parts, actors = {}, {}, {}
    for actor in scene["characters"]:
        aid = name(actor["id"])
        if aid in actors:
            raise ValueError(f"Duplicate id: {aid}")
        rig = json.loads(local_path(root, actor["rig"]).read_text()) if "rig" in actor else actor
        actors[aid] = rig
        if rig.get("canvas", scene["resolution"]) != scene["resolution"]:
            raise ValueError(f"{aid}: align the rig to the scene canvas first")

        def full(key):
            return ref(f"{aid}.{key}")

        for key, b in rig["bones"].items():
            n = full(key)
            if b.get("parent"):
                b["parent"] = full(b["parent"])
                if b["parent"] not in bones:
                    raise ValueError(f"{n}: define parent before child")
            if len(b["at"]) != 2 or not all(math.isfinite(i) for i in b["at"]):
                raise ValueError(f"Invalid pivot: {n}")
            bones[n] = b
        for part in rig.get("parts", []):
            n = full(part["name"])
            if n in parts:
                raise ValueError(f"Duplicate part: {n}")
            part["name"] = n
            part["bones"] = [full(b) for b in part["bones"]]
            if not part["bones"] or not set(part["bones"]).issubset(bones):
                raise ValueError(f"{n}: missing or unknown bone")
            part["pull"] = {full(b): v for b, v in part.get("pull", {}).items()}
            path = local_path(root, part["image"])
            meta = json.loads(path.with_suffix(".json").read_text())
            if meta["src"] != scene["resolution"]:
                raise ValueError(f"Layer canvas mismatch: {path}")
            with Image.open(path) as im:
                if not im.convert("RGBA").getbbox():
                    raise ValueError(f"Empty layer: {path}")
            part["image"] = str(path)
            parts[n] = part
    if not parts:
        raise ValueError("No layers")
    ordered = sorted(parts.values(), key=lambda p: p.get("z", 0))
    return bones, ordered, actors


def compile_project(path):
    root = path.resolve().parent
    scene = json.loads(path.read_text())
    if scene["version"] != 1:
        raise ValueError("Expected scene version 1")
    fps = scene.get("fps", 30)
    w, h = scene["resolution"]
    if not all(isinstance(x, int) and x > 0 for x in (w, h, fps)):
        raise ValueError("Use positive integer resolution and fps")
    bones, parts, actors = rig_data(scene, root)
    states = scene["states"]
    initial = scene["initial"]
    if initial not in states or not any(s.get("loop") for s in states.values()):
        raise ValueError("Provide an initial state and at least one looping state")
    runtime = scene.get("runtime", {})
    spec = dict(
        name="Interaction",
        canvas=[w, h],
        px_per_m=scene.get("px_per_m", 400),
        ground=[w / 2, h / 2],
        fps=fps,
        bones=bones,
        parts=parts,
        clips={},
        runtime=runtime,
    )
    if spec["px_per_m"] <= 0:
        raise ValueError("px_per_m must be positive")
    game = dict(title=scene.get("title", path.parent.name), initial=initial, fps=fps, states={})
    report = {}
    for key, s in states.items():
        name(key)
        T = s["seconds"]
        if T <= 0 or s.get("fade", 0.25) < 0:
            raise ValueError(f"{key}: invalid duration or fade")
        for target in [c["to"] for c in s.get("choices", [])] + ([s["next"]] if "next" in s else []):
            if target not in states:
                raise ValueError(f"{key}: unknown destination {target}")
        if "next" in s and s.get("loop"):
            raise ValueError(f"{key}: use next only on one-shots")
        for e in s.get("events", []):
            if not 0 <= e["at"] <= T or not e["id"]:
                raise ValueError(f"{key}: invalid event {e}")
        fields = ("seconds", "loop", "fade", "next", "text", "choices", "expression", "events", "label")
        game["states"][key] = {k: s[k] for k in fields if k in s}
        tracks = list(s.get("tracks", []))
        if s.get("motion"):
            tracks += json.loads(local_path(root, s["motion"]).read_text())
        for actor, clip_name in s.get("actions", {}).items():
            clip = actors[actor]["clips"][clip_name]
            if clip["seconds"] != T:
                raise ValueError(f"{actor}: match action length to {T} seconds")
            for tr in clip["tracks"]:
                names = tr["bone"] if isinstance(tr["bone"], list) else [tr["bone"]]
                tracks.append({**tr, "bone": [actor + "." + n for n in names]})
        normalized = []
        for tr in tracks:
            ids = tr["bone"] if isinstance(tr["bone"], list) else [tr["bone"]]
            if set(tr) - {"bone", "x", "y", "z", "roll", "yaw", "pitch", "sx", "sy"}:
                raise ValueError(f"{key}: unknown track channel in {tr}")
            normalized.append({**tr, "bone": [ref(b) for b in ids]})
        for tr in [*normalized, s.get("shapes", {})]:
            for k, value in tr.items():
                if k == "bone":
                    continue
                ends = [sample(value, t, T) for t in (0, T)]
                if s.get("loop") and not math.isclose(*ends, abs_tol=1e-5):
                    raise ValueError(f"{key}: open loop in {k}: {ends}")
        contacts = deepcopy(s.get("contacts", scene.get("contacts", [])))
        for c in contacts:
            for k in ["source", "target"]:
                c[k] = ref(c[k])
                if c[k] not in bones:
                    raise ValueError(f"Unknown contact {c[k]}")
        baked, report[key] = bake(bones, normalized, contacts, T, fps, s.get("loop", False))
        for tr in baked:
            if s.get("loop") and "roll" in tr:
                delta = sample(tr["roll"], T, T) - sample(tr["roll"], 0, T)
                if abs(math.remainder(delta, 360)) > 0.001:
                    raise ValueError(f"{key}: contact breaks loop on {tr['bone']}")
        if not any(
            any(
                abs(sample(v, f / fps, T) - (1 if k in ("sx", "sy") else 0)) > 1e-8
                for f in range(round(T * fps) + 1)
            )
            for tr in baked
            for k, v in tr.items()
            if k != "bone"
        ):
            raise ValueError(f"{key}: provide a nonzero bone track for Blender")
        spec["clips"][key] = dict(
            seconds=T,
            loop=s.get("loop", False),
            tracks=baked,
            shapes=s.get("shapes", {}),
            variants=s.get("variants", {}),
        )
        game["states"][key]["contacts"] = contacts
    return spec, game, report
