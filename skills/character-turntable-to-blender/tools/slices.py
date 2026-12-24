#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "trimesh", "networkx", "shapely", "rtree"]
# ///
"""Cross sections of the reference mesh, in metres: slices.py ref.glb --height 1.62 [--step 0.05] [--json out.json]

Z up, floor at 0, the character faces -Y. One line per height: every closed contour as centre x,y and half width/depth.
These numbers are the station tables of the clean model (legs, arms, torso, skirt, hair).
"""
import argparse, json
import numpy as np, trimesh
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("glb"); p.add_argument("--height", type=float, required=True); p.add_argument("--step", type=float, default=.05); p.add_argument("--min", type=float, default=.015); p.add_argument("--json")
a = p.parse_args(); m = trimesh.load(a.glb, force="mesh", process=False); v = np.asarray(m.vertices); v = np.c_[v[:, 0], -v[:, 2], v[:, 1]]; k = a.height / np.ptp(v[:, 2]); v = v * k; v[:, 2] -= v[:, 2].min(); m = trimesh.Trimesh(v, m.faces, process=False); out = {}
for z in np.arange(a.step / 2, a.height, a.step):
    s = trimesh.load_path(trimesh.intersections.mesh_plane(m, [0, 0, 1], [0, 0, z])); L = []
    for d in s.discrete:
        d = np.asarray(d)[:, :2]; lo, hi = d.min(0), d.max(0)
        if (hi - lo).max() > a.min: L.append([round(float(q), 3) for q in (*(lo + hi) / 2, *(hi - lo) / 2)])
    L.sort(key=lambda q: q[0]); out[round(float(z), 3)] = L; print(f"z {z:.3f} ", "  ".join("c(%+.3f,%+.3f) r(%.3f,%.3f)" % tuple(q) for q in L))
if a.json: json.dump(out, open(a.json, "w"), indent=0)
