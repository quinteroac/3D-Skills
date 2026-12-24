#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow"]
# ///
"""Scenery for a game: painted background with real depth + cut-out objects standing in front of it -> one small unlit .glb

  scenery.py --mesh capas/garden.glb --card capas/bench.png=2.95 [--card capas/tree.png=1.8] --out export/scenery.glb [--quality 90]

--mesh  from geometry.py --edge 0 (no holes at the depth jumps: with the small camera moves of a dialogue nothing opens)
--card  picture cut out by key.py from a plate of the SAME size and framing as the background, = its distance to the camera in metres. It lands exactly
        where it is in the plate. A character placed nearer than that distance goes in front of it, one placed farther goes behind.
The camera that sees the plate as painted is at the origin, looking along -Z, with the field of view printed here and in <mesh>_cam.json."""
import argparse, io, json, math, os, struct
import numpy as np
from PIL import Image
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("--mesh", required=True); p.add_argument("--card", action="append", default=[]); p.add_argument("--out", required=True); p.add_argument("--quality", type=int, default=90); a = p.parse_args()
D = open(a.mesh, "rb").read(); n = struct.unpack("<I", D[12:16])[0]; J = json.loads(D[20:20 + n]); B = D[28 + n:]; cam = json.load(open(os.path.splitext(a.mesh)[0] + "_cam.json"))["fov_deg"]
G = {"asset": {"version": "2.0", "generator": "scenery.py"}, "scene": 0, "scenes": [{"nodes": []}], "nodes": [], "meshes": [], "materials": [], "textures": [], "images": [], "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 33071, "wrapT": 33071}], "accessors": [], "bufferViews": [], "extensionsUsed": ["KHR_materials_unlit"]}; blob = bytearray()


def view(b, target=None): blob.extend(b"\0" * (-len(blob) % 4)); G["bufferViews"].append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(b), **({"target": target} if target else {})}); blob.extend(b); return len(G["bufferViews"]) - 1


def acc(x, kind, ct, target):
    G["accessors"].append({"bufferView": view(x.tobytes(), target), "componentType": ct, "count": len(x), "type": kind, **({"min": x.min(0).tolist(), "max": x.max(0).tolist()} if kind == "VEC3" else {})}); return len(G["accessors"]) - 1


def add(name, P, U, I, im, alpha):
    f = io.BytesIO(); im.save(f, "WEBP" if alpha else "JPEG", quality=a.quality, **({} if alpha else {"subsampling": 0})); G["images"].append({"name": name, "mimeType": "image/webp" if alpha else "image/jpeg", "bufferView": view(f.getvalue())}); k = len(G["images"]) - 1
    G["textures"].append({"sampler": 0, **({"extensions": {"EXT_texture_webp": {"source": k}}} if alpha else {"source": k})}); G["materials"].append({"name": name, "doubleSided": True, "alphaMode": "BLEND" if alpha else "OPAQUE", "pbrMetallicRoughness": {"baseColorTexture": {"index": k}, "metallicFactor": 0, "roughnessFactor": 1}, "extensions": {"KHR_materials_unlit": {}}})
    if alpha and "EXT_texture_webp" not in G["extensionsUsed"]: G["extensionsUsed"].append("EXT_texture_webp"); G["extensionsRequired"] = ["EXT_texture_webp"]
    G["meshes"].append({"name": name, "primitives": [{"attributes": {"POSITION": acc(P.astype(np.float32), "VEC3", 5126, 34962), "TEXCOORD_0": acc(U.astype(np.float32), "VEC2", 5126, 34962)}, "indices": acc(I.astype(np.uint32).reshape(-1), "SCALAR", 5125, 34963), "material": k}]}); G["nodes"].append({"name": name, "mesh": k}); G["scenes"][0]["nodes"].append(k)


def read(i):
    x = J["accessors"][i]; v = J["bufferViews"][x["bufferView"]]; o = v.get("byteOffset", 0) + x.get("byteOffset", 0); c = {"VEC3": 3, "VEC2": 2, "SCALAR": 1}[x["type"]]; return np.frombuffer(B, {5126: np.float32, 5125: np.uint32, 5123: np.uint16}[x["componentType"]], x["count"] * c, o).reshape(-1, c)


pr = J["meshes"][0]["primitives"][0]; v = J["bufferViews"][J["images"][0]["bufferView"]]; plate = Image.open(io.BytesIO(B[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]])).convert("RGB")
add("background", read(pr["attributes"]["POSITION"]), read(pr["attributes"]["TEXCOORD_0"]), read(pr["indices"]), plate, False); f = .5 / math.tan(math.radians(cam["horizontal"]) / 2)
for c in sorted(a.card, key=lambda q: -float(q.rsplit("=", 1)[1])):
    png, d = c.rsplit("=", 1); d = float(d); q = json.load(open(os.path.splitext(png)[0] + ".json")); W, H = q["src"]; x0, y0, x1, y1 = q["box"]; at = lambda x, y: [(x / W - .5) * d / f, -(y / H - .5) * H / W * d / f, -d]
    add(os.path.splitext(os.path.basename(png))[0], np.array([at(x0, y0), at(x0, y1), at(x1, y1), at(x1, y0)]), np.array([[0, 0], [0, 1], [1, 1], [1, 0]]), np.array([0, 1, 2, 0, 2, 3]), Image.open(png), True)
blob.extend(b"\0" * (-len(blob) % 4)); G["buffers"] = [{"byteLength": len(blob)}]; s = json.dumps(G, separators=(",", ":")).encode(); s += b" " * (-len(s) % 4); os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
open(a.out, "wb").write(struct.pack("<4sII", b"glTF", 2, 28 + len(s) + len(blob)) + struct.pack("<I4s", len(s), b"JSON") + s + struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob)); print(a.out, f"{os.path.getsize(a.out) / 2**20:.1f} MB   {len(G['meshes'])} pieces   vertical fov {cam['vertical']:.2f}, horizontal {cam['horizontal']:.2f}")
