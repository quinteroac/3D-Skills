"""Is the physics really moving, and is it stable?  blender -b scene.blend --python-exit-code 1 --python physcheck.py -- [--rebake "expr"]

For every cloth object: distance between the simulated mesh and the same mesh with the cloth switched off (what the rig
alone would do), per frame group, in cm; the largest jump between two consecutive frames (instability); and the edge
stretch. A swing of ~0 means the pins hold everything; jumps above ~15 cm per frame usually mean an explosion.
--rebake runs a Python expression first with `o`, `s` (cloth settings), `c` (collision settings) and rebakes: a quick way to tune.
"""
import argparse, sys
import bpy, numpy as np
p = argparse.ArgumentParser(); p.add_argument("--rebake"); p.add_argument("--only", default=""); p.add_argument("--save")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []); sc = bpy.context.scene; C = [(o, m) for o in sc.objects for m in o.modifiers if m.type == "CLOTH" and a.only in o.name]
if a.rebake:
    for o, m in C: exec(a.rebake, {"o": o, "s": m.settings, "c": m.collision_settings, "np": np, "bpy": bpy})
    sc.frame_set(sc.frame_start); bpy.ops.ptcache.free_bake_all(); bpy.ops.ptcache.bake_all(bake=True)
def read(o): e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; v = np.empty(len(e.vertices) * 3); e.vertices.foreach_get("co", v); return v.reshape(-1, 3)
E = {o.name: np.array([tuple(e.vertices) for e in o.data.edges]) for o, _ in C}; R = {o.name: ([], [], []) for o, _ in C}; prev = {}; F = range(sc.frame_start, sc.frame_end + 1)
for f in F:
    sc.frame_set(f)
    for o, m in C: v = read(o); R[o.name][0].append(v); e = E[o.name]; R[o.name][2].append(np.linalg.norm(v[e[:, 0]] - v[e[:, 1]], axis=1))
for o, m in C: m.show_viewport = False
for f in F:
    sc.frame_set(f)
    for o, m in C: R[o.name][1].append(read(o))
print(flush=True)
for n, (s, r, l) in R.items():
    s, r, l = map(np.array, (s, r, l)); d = np.linalg.norm(s - r, axis=2) * 100; j = np.linalg.norm(np.diff(s, axis=0), axis=2).max(1) * 100; k = max(1, len(s) // 12)
    print(f"PHYS {n:14s} swing max per {k} frames cm:", " ".join(f"{d[i:i + k].max():.0f}" for i in range(0, len(d), k)), f"| biggest jump {j.max():.1f} cm at frame {sc.frame_start + 1 + int(j.argmax())} | stretch max {((l / l[0]).max() - 1) * 100:.0f}% at frame {sc.frame_start + int((l / l[0]).max(1).argmax())}")
if a.save:
    for o, m in C: m.show_viewport = True
    bpy.ops.wm.save_as_mainfile(filepath=a.save)
