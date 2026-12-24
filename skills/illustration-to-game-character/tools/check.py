#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow"]
# ///
"""Checks an exported puppet before it goes into a game:  check.py export/name [--budget-mb 8]      (reads name.glb and name.json)

Loops must close, one-shot clips must start and end in the rest pose (so any clip can follow any other), every name used by the runtime must exist, the
layers must be unlit and transparent, and the skin must be valid. Prints the sizes that matter to a game. Ends with code 1 if something fails."""
import argparse, io, json, struct, sys
import numpy as np
from PIL import Image
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("puppet"); p.add_argument("--budget-mb", type=float, default=8); a = p.parse_args(); a.puppet = a.puppet.removesuffix(".glb")
D = open(a.puppet + ".glb", "rb").read(); n = struct.unpack("<I", D[12:16])[0]; J = json.loads(D[20:20 + n]); B = D[28 + n:]; R = json.load(open(a.puppet + ".json", encoding="utf-8")); bad = []


def ok(cond, text): print(("ok    " if cond else "FAIL  ") + text); cond or bad.append(text)


def acc(i):
    x = J["accessors"][i]; v = J["bufferViews"][x["bufferView"]]; c = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[x["type"]]; t = np.dtype({5120: "i1", 5121: "u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}[x["componentType"]]); o = v.get("byteOffset", 0) + x.get("byteOffset", 0); st = v.get("byteStride", t.itemsize * c)
    q = np.stack([np.frombuffer(B, t, c, o + k * st) for k in range(x["count"])]) if st != t.itemsize * c else np.frombuffer(B, t, x["count"] * c, o).reshape(-1, c); return q / np.iinfo(t).max if x.get("normalized") else q


N = J["nodes"]; name = [q.get("name", "") for q in N]; joints = {name[i] for s in J["skins"] for i in s["joints"]}; meshes = {name[i] for i, q in enumerate(N) if "mesh" in q}; shapes = {t for m in J["meshes"] for t in m.get("extras", {}).get("targetNames", [])}
clips = {c["name"]: c for c in J.get("animations", [])}; group = {b: g for g, v in R.get("variants", {}).items() for b in v.values()}
ok(set(R["order"]) == meshes, f"{len(meshes)} layers, all of them in the drawing order" if set(R["order"]) == meshes else f"layers and drawing order differ: {sorted(set(R['order']) ^ meshes)}"); ok(not joints & meshes and len(set(name)) == len(name), "no two nodes share a name")
want = {t["bone"] for k in ("turn", "move") for t in R.get("look", {}).get(k, [])} | {t["bone"] for t in R.get("faceBones", [])} | {b for s in R.get("springs", []) for b in s["bones"]} | set(group); ok(want <= joints, f"the {len(want)} bones used by the runtime exist" if want <= joints else f"bones missing: {sorted(want - joints)}")
sh = {b["shape"] for b in R.get("blinks", []) if "shape" in b} | {R.get("talk", {})[k] for k in ("open", "wide", "round") if k in R.get("talk", {})}; ok(sh <= shapes, f"blend shapes: {', '.join(sorted(shapes)) or 'none'}" + (f"; missing {sorted(sh - shapes)}" if sh - shapes else ""))
up = [m["name"] for m in J["meshes"] if any(m.get("weights", []))]; ok(not up, "blend shapes are at 0 at rest" if not up else f"blend shapes not at 0 at rest: {up}")
V = R.get("variants", {}); wrong = [f"{e}: {g}={v}" for e, d in R.get("expressions", {}).items() for g, v in d.get("variants", {}).items() if v not in V.get(g, {})] + [f"talk {k}={v}" for k, v in R.get("talk", {}).get("map", {}).items() if v not in V.get(R["talk"]["variant"], {})]; ok(not wrong, "expressions and mouths point to existing variants" if not wrong else f"unknown variants: {wrong}")
known = {t["value"] for t in R.get("faceBones", [])} | shapes; loose = sorted({k for d in R.get("expressions", {}).values() for k in d.get("values", {})} - known); ok(not loose, "every expression value moves something" if not loose else f"expression values that move nothing: {loose}"); ok(set(R["clips"]) == set(clips), f"clips: {', '.join(sorted(clips))}")
REST = {"translation": [0, 0, 0], "rotation": [0, 0, 0, 1], "scale": [1, 1, 1]}
for c, q in clips.items():
    loop = R["clips"].get(c, {}).get("loop"); worst = (0, ""); end = 0
    for ch in q["channels"]:
        s = q["samplers"][ch["sampler"]]; i = ch["target"]["node"]; k = ch["target"]["path"]; t = acc(s["input"]).ravel(); v = acc(s["output"]); end = max(end, t[-1]); v = v.reshape(len(t), -1) if s.get("interpolation") != "CUBICSPLINE" else v.reshape(len(t), 3, -1)[:, 1]
        if name[i] in group: continue
        rest = v[0] if loop else np.array(N[i].get(k, REST[k])) if k in REST else np.array(N[i].get("weights", J["meshes"][N[i]["mesh"]].get("weights", np.zeros(v.shape[1]))))
        for x in ([v[-1]] if loop else [v[0], v[-1]]):
            d = min(np.abs(x - rest).max(), np.abs(x + rest).max()) if k == "rotation" else np.abs(x - rest).max()
            if d > worst[0]: worst = (float(d), f"{name[i]}.{k}")
    ok(worst[0] < 2e-3, f"{c}: {end:.2f} s, " + ("the loop closes" if loop else "starts and ends in the rest pose") + f" (largest difference {worst[0]:.5f}{' in ' + worst[1] if worst[0] > 2e-3 else ''})"); ok(abs(end - R["clips"][c]["seconds"]) < .05, f"{c}: length agrees with the json") if "seconds" in R["clips"].get(c, {}) else None
flat = [m["name"] for m in J["materials"] if "KHR_materials_unlit" not in m.get("extensions", {}) or m.get("alphaMode") != "BLEND"]; ok(not flat, "every layer is unlit and transparent" if not flat else f"lit or opaque layers: {flat}")
tri = 0; err = 0.
for m in J["meshes"]:
    for pr in m["primitives"]:
        tri += J["accessors"][pr["indices"]]["count"] // 3; w = acc(pr["attributes"]["WEIGHTS_0"]); err = max(err, float(np.abs(w.sum(1) - 1).max())); err = max(err, float("JOINTS_1" in pr["attributes"]))
ok(err < .01, "skin: up to 4 bones per vertex, weights add up to 1"); mem = 0; big = 0
for im in J["images"]:
    v = J["bufferViews"][im["bufferView"]]; w, h = Image.open(io.BytesIO(B[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])).size; mem += w * h * 4 * 4 / 3 / 2**20; big = max(big, w, h)
mb = len(D) / 2**20; ok(mb <= a.budget_mb, f"{mb:.1f} MB on disk (budget {a.budget_mb:g})"); print(f"      {len(joints)} bones   {tri} triangles   {len(J['images'])} pictures, the largest {big} px   {mem:.0f} MB of video memory without compression, {mem / 4:.0f} MB with BC7 or ASTC 4x4")
print("PASS" if not bad else f"{len(bad)} problems"); sys.exit(bool(bad))
