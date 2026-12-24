"""charkit: small modelling, rigging and physics kit for stylised characters, for use inside Blender (4.2+).

A character script imports it and describes the character; nothing in here is specific to one design.

    import sys; sys.path.insert(0, "<skill>/tools/blender"); import charkit as ck

Conventions: metres, Z up, floor at z=0, the character faces -Y, her left side is +X (names end in .L).
Everything is built from `Part`s (numpy vertices + faces + UV + material index). Join parts, then `ck.add()` them.
"""
import math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

TAU = 2 * math.pi


# ------------------------------------------------------------------ maths
def smooth(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def curve(points, n, closed=False):
    """Catmull-Rom through `points` (any dimension), resampled to n rows evenly by arc length of the first 3 columns."""
    P = np.asarray(points, float)
    if len(P) == 2:
        return P[0] + (P[1] - P[0]) * np.linspace(0, 1, n)[:, None]
    Q = np.vstack([P[-1], P, P[0], P[1]]) if closed else np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(Q) - 2):
        t = np.linspace(0, 1, 24, endpoint=False)[:, None]
        a, b, c, d = Q[i - 1:i + 3]
        out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    out = np.vstack(out + [Q[-2][None]])
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(out[:, :3], axis=0), axis=1))]
    q = np.linspace(0, s[-1], n)
    return np.stack([np.interp(q, s, out[:, k]) for k in range(out.shape[1])], 1)


def table(rows, x, col=0):
    """Smooth lookup in a table of stations: rows = [(key, a, b, ...)], returns columns 1.. at x (monotone cubic)."""
    R = np.asarray(rows, float); R = R[np.argsort(R[:, col])]; k = R[:, col]; V = np.delete(R, col, 1); x = np.clip(np.atleast_1d(x).astype(float), k[0], k[-1])
    h = np.diff(k)[:, None]; d = np.diff(V, axis=0) / h; m = np.zeros_like(V); m[0], m[-1] = d[0], d[-1]
    if len(k) > 2:
        s = d[:-1] * d[1:] > 0
        m[1:-1] = np.where(s, 2 * d[:-1] * d[1:] / np.where(s, d[:-1] + d[1:], 1), 0)
    i = np.clip(np.searchsorted(k, x, "right") - 1, 0, len(k) - 2); t = ((x - k[i]) / np.diff(k)[i])[:, None]; H = h[i]
    return (2 * t**3 - 3 * t**2 + 1) * V[i] + (t**3 - 2 * t**2 + t) * H * m[i] + (-2 * t**3 + 3 * t**2) * V[i + 1] + (t**3 - t**2) * H * m[i + 1]


def superellipse(n, p=2.0, start=0.0):
    """n points of the unit superellipse; p=2 circle, p>2 boxier, p<2 with sharp sides. Angle 0 = -Y, growing towards +X."""
    a = start + np.arange(n) / n * TAU; s, c = np.sin(a), -np.cos(a)
    return np.stack([np.sign(s) * np.abs(s) ** (2 / p), np.sign(c) * np.abs(c) ** (2 / p)], 1)


def frames(P, up):
    """Tangent / side / normal along a path. `up` (one vector or one per point) fixes the normal direction."""
    T = unit(np.gradient(P, axis=0)); U = np.broadcast_to(np.asarray(up, float), P.shape)
    N = unit(U - (U * T).sum(1, keepdims=True) * T); return T, unit(np.cross(T, N)), N


def transport(P, side, from_end=False):
    """Twist-free frames: `side` is the wanted side axis at the first point (or the last one). Use it when the path turns
    through the direction of `up`, where frames() would flip."""
    P = np.asarray(P, float); T = unit(np.gradient(P, axis=0)); S = np.zeros_like(P); order = range(len(P) - 1, -1, -1) if from_end else range(len(P)); s = np.asarray(side, float)
    for i in order: s = unit(s - (s @ T[i]) * T[i]); S[i] = s
    return T, S, np.cross(S, T)


# ------------------------------------------------------------------ parts
class Part:
    def __init__(s, V, F, UV=None, M=0):
        s.V = np.asarray(V, float).reshape(-1, 3); s.F = [tuple(int(i) for i in f) for f in F]
        s.UV = np.zeros((len(s.V), 2)) if UV is None else np.asarray(UV, float)
        s.M = np.full(len(s.F), M) if np.isscalar(M) else np.asarray(M)

    def move(s, d): return Part(s.V + np.asarray(d, float), s.F, s.UV, s.M)
    def scale(s, k, c=(0, 0, 0)): c = np.asarray(c, float); return Part((s.V - c) * np.asarray(k, float) + c, s.F, s.UV, s.M)
    def mat(s, m): return Part(s.V, s.F, s.UV, m)
    def flip(s): return Part(s.V, [f[::-1] for f in s.F], s.UV, s.M)

    def mirror(s):
        return Part(s.V * [-1, 1, 1], [f[::-1] for f in s.F], s.UV, s.M)

    def rot(s, axis, deg, c=(0, 0, 0)):
        from mathutils import Matrix
        R = np.array(Matrix.Rotation(math.radians(deg), 3, axis)); c = np.asarray(c, float); return Part((s.V - c) @ R.T + c, s.F, s.UV, s.M)

    def __add__(s, o): return join([s, o])


def join(parts):
    V, F, U, M, k = [], [], [], [], 0
    for p in parts:
        V.append(p.V); U.append(p.UV); M.append(p.M); F += [tuple(i + k for i in f) for f in p.F]; k += len(p.V)
    return Part(np.vstack(V), F, np.vstack(U), np.concatenate(M))


def sheet(P, close=False, cap=(False, False), M=0):
    """Surface from a grid P[row, column, xyz]. close=True joins the last column to the first. cap closes the end rows."""
    P = np.asarray(P, float); n, m = P.shape[:2]; F = []
    for i in range(n - 1):
        for j in range(m if close else m - 1):
            k = (j + 1) % m; F.append((i * m + j, i * m + k, (i + 1) * m + k, (i + 1) * m + j))
    u, v = np.meshgrid(np.linspace(0, 1, m, endpoint=not close), np.linspace(0, 1, n)); V = P.reshape(-1, 3); UV = np.stack([u.ravel(), v.ravel()], 1)
    for e, row in ((cap[0], 0), (cap[1], n - 1)):
        if e:
            V = np.vstack([V, P[row].mean(0)]); UV = np.vstack([UV, [.5, row / (n - 1)]]); c = len(V) - 1
            for j in range(m):
                a, b = row * m + j, row * m + (j + 1) % m; F.append((c, b, a) if row == 0 else (c, a, b))
    return Part(V, F, UV, M)


def loft(rows, seg=32, p=2.0, steps=None, cap=(False, False), M=0):
    """Vertical body section. rows = [(z, x_centre, y_centre, half_width, half_depth[, p])] sorted by z."""
    R = np.asarray(sorted(rows), float)
    if steps: z = np.linspace(R[0, 0], R[-1, 0], steps); R = np.c_[z, table(R, z)]
    G = []
    for r in R:
        q = superellipse(seg, r[5] if len(r) > 5 else p); G.append(np.c_[r[1] + q[:, 0] * r[3], r[2] + q[:, 1] * r[4], np.full(seg, r[0])])
    return sheet(np.array(G), True, cap, M)


def tube(path, ra, rb=None, up=(0, -1, 0), seg=16, p=2.0, cap=(True, True), M=0):
    """Tube along a path. ra = radius along the side axis, rb = radius along `up`; scalars or one per point."""
    P = np.asarray(path, float); T, S, N = frames(P, up); ra = np.broadcast_to(ra, len(P)); rb = ra if rb is None else np.broadcast_to(rb, len(P)); q = superellipse(seg, p)
    return sheet(P[:, None] + S[:, None] * (q[:, 0] * ra[:, None])[..., None] - N[:, None] * (q[:, 1] * rb[:, None])[..., None], True, cap, M)


def lock(path, width, thick=.35, up=(0, -1, 0), n=26, seg=10, root=.55, tip=1.6, M=0, belly=.35, blunt=False):
    """Hair lock: flattened tube with sharp sides. width = full width at its widest; `up` = outward side.
    tip = how late it tapers (1 = cone, 2 = leaf). blunt=True ends in a short rounded edge, for straight-cut bangs."""
    t = np.linspace(0, 1, n); t = 1 - (1 - t) ** 1.7 if blunt else t; q = np.linspace(0, 1, 200)
    f = lambda A: (lambda C: np.stack([np.interp(t, q, C[:, k]) for k in range(3)], 1))(curve(A, 200)); P = f(path); u = np.clip((t - belly) / (1 - belly), 0, 1)
    w = width / 2 * np.where(t < belly, root + (1 - root) * smooth(t, 0, belly), (1 - u ** 7) ** (1 / 3) if blunt else 1 - u ** tip); w = np.maximum(w, width * .004)
    U = np.asarray(up, float); U = f(U) if U.ndim == 2 else U
    return tube(P, w, w * thick * 2, U, seg, 1.45, (True, True), M)


def ruffle(base, out, normal, length, amp, waves, rows=6, M=0, phase=0.0, scallop=.12, close=False, gather=.5):
    """Gathered frill. base[n,3] = sewn edge, out/normal = directions per point, waves = number of folds along the edge."""
    B = np.asarray(base, float); n = len(B); O = unit(np.broadcast_to(np.asarray(out, float), B.shape)); N = unit(np.broadcast_to(np.asarray(normal, float), B.shape))
    a = np.arange(n) / (n if close else n - 1) * TAU * waves + phase; L = np.broadcast_to(length, n)[:, None]; A = np.broadcast_to(amp, n)[:, None]
    S = unit(np.gradient(B, axis=0)); G = []
    for t in np.linspace(0, 1, rows):
        w = t ** .7; G.append(B + O * L * t * (1 - scallop * t * (.5 - .5 * np.cos(a))[:, None]) + N * A * w * np.sin(a)[:, None] + S * A * gather * w * np.sin(2 * a)[:, None] + N * A * .35 * t)
    return sheet(np.array(G), close, M=M)


def ellipsoid(c, r, seg=24, rings=14, M=0):
    a = np.linspace(-math.pi / 2, math.pi / 2, rings); q = superellipse(seg)
    G = np.array([np.c_[q[:, 0] * math.cos(t) * r[0], q[:, 1] * math.cos(t) * r[1], np.full(seg, math.sin(t) * r[2])] for t in a[1:-1]]) + np.asarray(c, float)
    return sheet(G, True, (True, True), M)


def torus(c, R, r, axis="Y", seg=28, tseg=8, M=0, squash=1.0):
    a = np.arange(seg) / seg * TAU; b = np.arange(tseg) / tseg * TAU
    G = np.array([[((R + r * math.cos(t)) * math.cos(s), (R + r * math.cos(t)) * math.sin(s) * squash, r * math.sin(t)) for t in b] for s in a + [0]]); G = np.vstack([G, G[:1]])
    p = sheet(G, True, M=M); p = p.rot("X", 90) if axis == "Y" else p.rot("Y", 90) if axis == "X" else p; return p.move(c)


# 2D outlines (x right, y up, about unit size), for badges, patches and buckles
def heart2d(n=48):
    a = np.linspace(0, TAU, n, endpoint=False); x = 16 * np.sin(a) ** 3; y = 13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a); return np.stack([x / 17, (y + 2.5) / 17], 1)[::-1]
def star2d(k=5, inner=.45, n=8, round_=.25):
    P = []
    for i in range(2 * k): r = 1 if i % 2 == 0 else inner; a = math.pi / 2 + i * math.pi / k; P.append((r * math.cos(a), r * math.sin(a)))
    P = np.array(P); return np.vstack([P[i] + (P[(i + 1) % len(P)] - P[i]) * t for i in range(len(P)) for t in np.linspace(0, 1, n, endpoint=False)]) * (1 - round_ * 0)
def ellipse2d(a=1, b=1, n=32): t = np.linspace(0, TAU, n, endpoint=False); return np.stack([a * np.cos(t), b * np.sin(t)], 1)
def rect2d(a, b, r=.2, n=6):
    P = []
    for cx, cy, s in ((a - r, b - r, 0), (r - a, b - r, 1), (r - a, r - b, 2), (a - r, r - b, 3)):
        for t in np.linspace(0, math.pi / 2, n): P.append((cx + r * math.cos(t + s * math.pi / 2), cy + r * math.sin(t + s * math.pi / 2)))
    return np.array(P)
def flower2d(k=5, d=.22, n=60): t = np.linspace(0, TAU, n, endpoint=False); r = 1 - d + d * np.abs(np.cos(k * t / 2)); return np.stack([r * np.cos(t + math.pi / 2), r * np.sin(t + math.pi / 2)], 1)


def medal(outline, size, thick=.004, dome=.35, rings=6, M=0, hole=None):
    """Free-standing badge in the XZ plane, facing -Y, centred at the origin. Place it with put()."""
    return badge(outline, (0, 0), size, Surface(sheet([[(-1, 0, -1), (1, 0, -1)], [(-1, 0, 1), (1, 0, 1)]])), thick, 0, dome=dome, rings=rings, M=M, hole=hole)


def put(part, p, n, up=(0, 0, 1)):
    """Move a part modelled facing -Y at the origin to point p, facing direction n."""
    n = unit(n); z = unit(np.asarray(up, float) - (np.asarray(up, float) @ n) * n); x = np.cross(z, n); return Part(part.V @ np.stack([x, -n, z]) + p, part.F, part.UV, part.M)


def seam(path, r=.0007, M=0, closed=False):
    """Drawn line on a surface: a hair-thin tube, for stitching, folds and edges the outline cannot reach."""
    P = np.asarray(path, float); P = np.vstack([P, P[:1]]) if closed else P; return tube(P, r, None, (.3, -1, .2), 5, cap=(True, True), M=M)


def turn2d(P, deg): a = math.radians(deg); return P @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])


class Surface:
    """Ray-castable copy of parts: lets flat designs, straps and patches sit on the body."""

    def __init__(s, *parts):
        p = join(parts); s.t = BVHTree.FromPolygons([Vector(v) for v in p.V], p.F)

    def front(s, x, z, off=0.0, side=-1):
        """Point of the surface seen from the front (side=-1) or from behind (side=1) at x, z, lifted by `off`."""
        h, n, *_ = s.t.ray_cast(Vector((x, side * 5, z)), Vector((0, -side, 0)))
        if h is None:
            h, n, *_ = s.t.find_nearest(Vector((x, side * .2, z)))
        n = np.array(n); n = n if n[1] * side > 0 else -n; return np.array(h) + n * off, n

    def near(s, p, off=0.0, out=None):
        h, n, *_ = s.t.find_nearest(Vector(p)); n = np.array(n)
        if out is not None and np.dot(n, out) < 0: n = -n
        return np.array(h) + n * off, n


def badge(outline, centre, size, surf, thick=.004, off=.001, side=-1, dome=.35, rings=5, M=0, hole=None):
    """Raised patch in the shape of a 2D outline, laid on a Surface as seen from the front (side=-1) or back (1).
    hole=(scale) leaves an opening of that relative size: a buckle or ring."""
    O = np.asarray(outline, float) * size; G = []; k = 1 if side < 0 else -1; c = np.asarray(centre, float)
    def row(s, h): return [(lambda q: q[0] + q[1] * h)(surf.front(c[0] + k * x * s, c[1] + y * s, off, side)) for x, y in O]
    if hole:
        for s, h in ((1, -.5), (1, .6), (.5 + hole / 2, 1), (hole, .6), (hole, -.5)): G.append(row(s, thick * h))
        return sheet(np.array(G), True, M=M)
    G.append(row(1, -thick * .5)); G.append(row(1, thick * .7))
    for s in np.linspace(.93, .06, rings): G.append(row(s, thick * (1 + dome * (1 - s ** 2))))
    return sheet(np.array(G), True, (False, True), M)


def strap(path, width, surf=None, off=.004, thick=.003, out=None, n=40, M=0, normals=None):
    """Flat band following a path, optionally snapped on a Surface. out(p) gives the outward side for each point."""
    P = curve(path, n); N = np.zeros_like(P)
    for i, p in enumerate(P):
        o = np.asarray(out(p) if callable(out) else out if out is not None else (0, -1, 0), float)
        if surf: P[i], N[i] = surf.near(p, off, o)
        else: N[i] = o
    for _ in range(3): N[1:-1] = (N[:-2] + N[1:-1] * 2 + N[2:]) / 4; P[1:-1] = (P[:-2] + P[1:-1] * 2 + P[2:]) / 4
    if normals is not None: N = np.asarray(normals, float)
    T, S, N = frames(P, unit(N)); w = np.broadcast_to(width, n)[:, None] / 2
    return sheet(np.stack([P - S * w - N * thick / 2, P + S * w - N * thick / 2, P + S * w + N * thick / 2, P - S * w + N * thick / 2], 1), True, (True, True), M)


# ------------------------------------------------------------------ Blender objects
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.context.scene.unit_settings.system = "METRIC"; return bpy.context.scene


def coll(name, parent=None, hide=False):
    c = bpy.data.collections.get(name)
    if not c: c = bpy.data.collections.new(name); (parent or bpy.context.scene.collection).children.link(c); c.hide_render = hide
    return c


def add(name, part, mats=(), collection=None, weld=0.0, normals=True):
    part = join(part) if isinstance(part, (list, tuple)) else part
    me = bpy.data.meshes.new(name); me.from_pydata(part.V.tolist(), [], part.F); me.validate()
    if len(me.polygons) == len(part.F):
        me.polygons.foreach_set("material_index", part.M.astype(int)); uv = me.uv_layers.new(name="UVMap"); li = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", li); uv.data.foreach_set("uv", part.UV[li].ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool)); o = bpy.data.objects.new(name, me); (collection or bpy.context.scene.collection).objects.link(o)
    for m in mats: me.materials.append(m)
    if weld or normals:
        import bmesh
        b = bmesh.new(); b.from_mesh(me)
        if weld: bmesh.ops.remove_doubles(b, verts=b.verts, dist=weld)
        if normals: bmesh.ops.recalc_face_normals(b, faces=b.faces)
        b.to_mesh(me); b.free()
    return o


def fuse(name, part, voxel, mats=(), collection=None, relax=6, faces=None):
    """Union of overlapping parts into one skin (voxel remesh + smoothing): hands, ears, anything organic."""
    o = add(name, part, mats, collection); select(o)
    m = o.modifiers.new("r", "REMESH"); m.mode = "VOXEL"; m.voxel_size = voxel; m.use_smooth_shade = True
    s = o.modifiers.new("s", "SMOOTH"); s.iterations = relax; s.factor = .5
    if faces: d = o.modifiers.new("d", "DECIMATE"); d.ratio = 1.0
    bpy.ops.object.modifier_apply(modifier="r"); bpy.ops.object.modifier_apply(modifier="s")
    if faces: d.ratio = min(1, faces / max(1, len(o.data.polygons))); bpy.ops.object.modifier_apply(modifier="d")
    return o


def select(*obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def co(o):
    a = np.empty(len(o.data.vertices) * 3); o.data.vertices.foreach_get("co", a); return a.reshape(-1, 3)


# ------------------------------------------------------------------ materials (cel shading, EEVEE)
def rgb(h, a=1.0):
    return tuple((lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4)(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)) + (a,)


def _cel_group():
    g = bpy.data.node_groups.get("Cel")
    if g: return g
    g = bpy.data.node_groups.new("Cel", "ShaderNodeTree"); I = g.interface
    for n, t, d in (("Color", "Color", (1, 1, 1, 1)), ("Shade", "Color", (.5, .5, .6, 1)), ("Threshold", "Float", .35), ("Gloss", "Float", 0.), ("Gloss color", "Color", (1, 1, 1, 1))):
        I.new_socket(n, in_out="INPUT", socket_type="NodeSocket" + t).default_value = d
    I.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader"); N, L = g.nodes, g.links
    i, o = N.new("NodeGroupInput"), N.new("NodeGroupOutput"); d = N.new("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value = (1, 1, 1, 1)
    def tone(b): s = N.new("ShaderNodeShaderToRGB"); w = N.new("ShaderNodeRGBToBW"); L.new(b.outputs[0], s.inputs[0]); L.new(s.outputs[0], w.inputs[0]); return w.outputs[0]
    def math_(op, a, b, c=None):
        m = N.new("ShaderNodeMath"); m.operation = op
        for k, v in enumerate((a, b)):
            if isinstance(v, (int, float)): m.inputs[k].default_value = v
            else: L.new(v, m.inputs[k])
        return m.outputs[0]
    def step(v, th, soft): r = N.new("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"; L.new(v, r.inputs[0]); L.new(math_("SUBTRACT", th, soft), r.inputs[1]); L.new(math_("ADD", th, soft), r.inputs[2]); return r.outputs[0]
    def mix(f, a, b): m = N.new("ShaderNodeMix"); m.data_type = "RGBA"; L.new(f, m.inputs[0]); L.new(a, m.inputs[6]); L.new(b, m.inputs[7]); return m.outputs[2]
    lit = step(tone(d), i.outputs["Threshold"], .015); c = mix(lit, i.outputs["Shade"], i.outputs["Color"])
    gl = N.new("ShaderNodeBsdfAnisotropic") if "ShaderNodeBsdfAnisotropic" in dir(bpy.types) else N.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = .3
    one = N.new("ShaderNodeValue"); one.outputs[0].default_value = .8; c = mix(math_("MULTIPLY", math_("MULTIPLY", step(tone(gl), one.outputs[0], .04), i.outputs["Gloss"]), lit), c, i.outputs["Gloss color"])
    e = N.new("ShaderNodeEmission"); L.new(c, e.inputs[0]); L.new(e.outputs[0], o.inputs[0]); return g


def toon(name, color="FFFFFF", shade=None, tex=None, tint="C9C4E6", threshold=.35, gloss=0.0, gloss_color="FFFFFF", mixes=()):
    """Two-tone material. tex = image path or bpy image (shade = texture x tint).
    mixes = [(image, 'property')]: extra textures blended in by a custom property of the object `Rig` (expressions)."""
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); N, L = t.nodes, t.links
    o = N.new("ShaderNodeOutputMaterial"); c = N.new("ShaderNodeGroup"); c.node_tree = _cel_group(); L.new(c.outputs[0], o.inputs[0])
    c.inputs["Threshold"].default_value = threshold; c.inputs["Gloss"].default_value = gloss; c.inputs["Gloss color"].default_value = rgb(gloss_color)
    if tex is None: c.inputs["Color"].default_value = rgb(color); c.inputs["Shade"].default_value = rgb(shade or color)
    else:
        def image(x): n = N.new("ShaderNodeTexImage"); n.image = x if not isinstance(x, str) else bpy.data.images.load(x, check_existing=True); n.image.pack(); n.extension = "EXTEND"; return n.outputs[0]
        s = image(tex)
        for x, prop in mixes:
            q = N.new("ShaderNodeMix"); q.data_type = "RGBA"; q.name = "mix_" + prop; q.inputs[0].default_value = 0; L.new(s, q.inputs[6]); L.new(image(x), q.inputs[7]); s = q.outputs[2]
        q = N.new("ShaderNodeMix"); q.data_type = "RGBA"; q.blend_type = "MULTIPLY"; q.inputs[0].default_value = 1; L.new(s, q.inputs[6]); q.inputs[7].default_value = rgb(tint); L.new(s, c.inputs["Color"]); L.new(q.outputs[2], c.inputs["Shade"])
    m.diffuse_color = rgb(color); return m


def drive_mix(mat, prop, rig):
    d = mat.node_tree.nodes["mix_" + prop].inputs[0].driver_add("default_value").driver; d.type = "AVERAGE"; v = d.variables.new(); v.targets[0].id = rig; v.targets[0].data_path = f'["{prop}"]'


def flat(name, color):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); o = t.nodes.new("ShaderNodeOutputMaterial"); e = t.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = rgb(color); t.links.new(e.outputs[0], o.inputs[0]); m.diffuse_color = rgb(color); return m


def outline(o, width=.0022, color="1B1A33"):
    """Inverted hull line art. Call it last: the modifier has to stay at the end of the stack."""
    m = bpy.data.materials.get("Line_" + color) or flat("Line_" + color, color); m.use_backface_culling = True; m.use_backface_culling_shadow = True
    if m.name not in o.data.materials: o.data.materials.append(m)
    s = o.modifiers.new("Outline", "SOLIDIFY"); s.thickness = width; s.offset = 1; s.use_flip_normals = True; s.use_rim = False; s.material_offset = 99; s.use_quality_normals = True; return s


def line_ends(o, name="Line width"):  # optional: thinner lines where a vertex group is low
    o.modifiers["Outline"].vertex_group = name


# ------------------------------------------------------------------ rig
def rig(bones, name="Rig", collection=None):
    """bones = {name: (head, tail, parent or None, connected, deform)}; .L bones are mirrored to .R automatically."""
    B = dict(bones)
    for k, (h, t, p, c, d) in list(bones.items()):
        if k.endswith(".L"): f = lambda v: (-v[0], v[1], v[2]); B[k[:-2] + ".R"] = (f(h), f(t), p[:-2] + ".R" if p and p.endswith(".L") else p, c, d)
    a = bpy.data.armatures.new(name); o = bpy.data.objects.new(name, a); (collection or bpy.context.scene.collection).objects.link(o); select(o); bpy.ops.object.mode_set(mode="EDIT")
    for k, (h, t, *_rest) in B.items(): e = a.edit_bones.new(k); e.head, e.tail = h, t; e.use_deform = _rest[2]
    for k, (_, _, p, c, _) in B.items():
        if p: a.edit_bones[k].parent = a.edit_bones[p]; a.edit_bones[k].use_connect = c
    for e in a.edit_bones: e.roll = 0
    bpy.ops.object.mode_set(mode="OBJECT"); o.show_in_front = True; a.display_type = "STICK"
    for b in o.pose.bones: b.rotation_mode = "XYZ"
    return o


def weights(o, W, rig_, keep=True):
    """W = {bone: array of weights per vertex}. Normalises, writes vertex groups, adds the Armature modifier."""
    K = list(W); M = np.stack([np.broadcast_to(W[k], len(o.data.vertices)) for k in K], 1).astype(float); M[M < .003] = 0; M /= np.maximum(M.sum(1, keepdims=True), 1e-9)
    for j, k in enumerate(K):
        g = o.vertex_groups.get(k) or o.vertex_groups.new(name=k); q = np.round(M[:, j], 3)
        for v in np.unique(q[q > 0]): g.add(np.where(q == v)[0].tolist(), float(v), "REPLACE")
    if not any(m.type == "ARMATURE" for m in o.modifiers):
        m = o.modifiers.new("Rig", "ARMATURE"); m.object = rig_; m.use_deform_preserve_volume = True
    o.parent = rig_; return M


def chain(P, rig_, names, blend):
    """Weights along a chain of bones (arm, leg, spine): each joint blends over +-blend metres around the bisector plane."""
    b = [rig_.data.bones[n] for n in names]; n = len(b); W = np.zeros((len(P), n)); blend = np.broadcast_to(blend, max(1, n - 1)); left = np.ones(len(P))
    for i in range(n - 1):
        j = np.array(b[i + 1].head_local); d = unit(unit(np.array(b[i].tail_local) - np.array(b[i].head_local)) + unit(np.array(b[i + 1].tail_local) - np.array(b[i + 1].head_local)))
        s = smooth((P - j) @ d, -blend[i], blend[i]); W[:, i] = left * (1 - s); left = left * s
    W[:, -1] = left; return {k: W[:, i] for i, k in enumerate(names)}


def rigid(o, bone, rig_): return weights(o, {bone: np.ones(len(o.data.vertices))}, rig_)


def transfer(o, src, M, names, rig_):
    """Copy weights from the closest point of another object: straps, belts and buttons follow the cloth below."""
    P = co(src); T = [tuple(p.vertices) for p in src.data.polygons]; t = BVHTree.FromPolygons([Vector(p) for p in P], T); W = np.zeros((len(o.data.vertices), len(names)))
    for i, p in enumerate(co(o)):
        h, _, f, _ = t.find_nearest(Vector(p)); q = np.array(T[f]); d = 1 / np.maximum(np.linalg.norm(P[q] - np.array(h), axis=1), 1e-5); W[i] = (M[q] * d[:, None]).sum(0) / d.sum()
    return weights(o, {k: W[:, j] for j, k in enumerate(names)}, rig_)


def ik_leg(rig_, s, foot="foot", shin="shin", thigh="thigh", ctrl="ik_foot", pole="pole_knee"):
    """Two-bone IK with the pole angle solved numerically so that the rest pose does not move."""
    pb = rig_.pose.bones; c = pb[f"{shin}.{s}"].constraints.new("IK"); c.target = c.pole_target = rig_; c.subtarget = f"{ctrl}.{s}"; c.pole_subtarget = f"{pole}.{s}"; c.chain_count = 2; rest = rig_.data.bones[f"{shin}.{s}"].head_local.copy()
    def err(a): c.pole_angle = a; bpy.context.view_layer.update(); return (pb[f"{shin}.{s}"].head - rest).length
    best = min(np.linspace(-math.pi, math.pi, 25), key=err)
    for w in (.13, .03, .007, .0015): best = min(best + np.linspace(-w, w, 9), key=err)
    e = err(best); r = pb[f"{foot}.{s}"].constraints.new("COPY_ROTATION"); r.target = rig_; r.subtarget = f"{ctrl}.{s}"; r.target_space = "LOCAL_OWNER_ORIENT"; r.owner_space = "LOCAL"; return e * 1000


# ------------------------------------------------------------------ physics
def pin(o, w, name="pin"):
    g = o.vertex_groups.new(name=name); q = np.round(np.clip(w, 0, 1), 3)
    for v in np.unique(q[q > 0]): g.add(np.where(q == v)[0].tolist(), float(v), "REPLACE")
    return g


def cloth(o, colliders, mass=.15, tension=25, shear=15, bend=1.0, damp=5.0, air=1.0, gravity=1.0, quality=8, gap=.006, self_gap=0.0, goal=1.0, springs=False, start=1, end=250):
    """Cloth on a light proxy. The 'pin' group holds it: 1 = follows the rig, small values = pulled softly to the styled shape."""
    m = o.modifiers.new("Cloth", "CLOTH"); s, c = m.settings, m.collision_settings
    s.quality = quality; s.mass = mass; s.air_damping = air; s.tension_stiffness = s.compression_stiffness = tension; s.shear_stiffness = shear; s.bending_stiffness = bend
    s.tension_damping = s.compression_damping = s.shear_damping = damp; s.bending_damping = min(damp * .1, 1); s.vertex_group_mass = "pin"; s.pin_stiffness = goal; s.effector_weights.gravity = gravity
    if springs: s.use_internal_springs = True; s.internal_spring_max_length = 0; s.internal_tension_stiffness = s.internal_compression_stiffness = tension * .5
    c.use_collision = colliders is not None; c.collection = colliders; c.collision_quality = 3; c.distance_min = gap
    if self_gap: c.use_self_collision = True; c.self_distance_min = self_gap
    m.point_cache.frame_start, m.point_cache.frame_end = start, end; return m


def collider(o, outer=.006, friction=5.0):
    m = o.modifiers.new("Collision", "COLLISION"); o.collision.thickness_outer = outer; o.collision.thickness_inner = .02; o.collision.cloth_friction = friction; o.collision.damping = .5; return m


def bind(o, proxy, falloff=4.0):
    """Make a detailed mesh follow a simulated proxy. Call it at the first frame, with the rig in rest pose."""
    m = o.modifiers.new("Follow", "SURFACE_DEFORM"); m.target = proxy; m.falloff = falloff; select(o); bpy.context.view_layer.update(); bpy.ops.object.surfacedeform_bind(modifier="Follow")
    if not m.is_bound: raise RuntimeError(f"{o.name} could not be bound to {proxy.name}: the proxy needs clean, non-overlapping faces")
    return m


def bake(start, end):
    sc = bpy.context.scene; sc.frame_start, sc.frame_end = start, end
    for o in sc.objects:
        for m in o.modifiers:
            if m.type == "CLOTH": m.point_cache.frame_start, m.point_cache.frame_end = start, end
    sc.frame_set(start); bpy.ops.ptcache.free_bake_all(); bpy.ops.ptcache.bake_all(bake=True)


def key(rig_, bone, frame, rot=None, loc=None, degrees=True):
    b = rig_.pose.bones[bone]
    if rot is not None: b.rotation_euler = [math.radians(r) if degrees else r for r in rot]; b.keyframe_insert("rotation_euler", frame=frame)
    if loc is not None: b.location = loc; b.keyframe_insert("location", frame=frame)


def aim(rig_, bone, direction, frame=None):
    """Point a bone along a world direction (rest-pose axes), keeping its twist. Returns the euler used."""
    b = rig_.pose.bones[bone]; bpy.context.view_layer.update(); q = b.vector.rotation_difference(Vector(direction)); M = q.to_matrix().to_4x4() @ b.matrix.to_3x3().to_4x4(); M.translation = b.head
    b.matrix = M; bpy.context.view_layer.update(); b.location = (0, 0, 0) if b.bone.use_connect else b.location
    if frame is not None: b.keyframe_insert("rotation_euler", frame=frame)
    return tuple(b.rotation_euler)


# ------------------------------------------------------------------ scene
def stage(background="E9EEF8", sun=(66, 0, -24), energy=3.2, ambient=.0):
    sc = bpy.context.scene; sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items} else "BLENDER_EEVEE_NEXT"
    sc.view_settings.view_transform = "Standard"; sc.render.fps = 24
    l = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); l.data.energy = energy; l.data.angle = math.radians(1); l.rotation_euler = [math.radians(a) for a in sun]; sc.collection.objects.link(l)
    w = bpy.data.worlds.new("World"); sc.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links; b = N["Background"]; b.inputs[0].default_value = (ambient,) * 3 + (1,)
    lp = N.new("ShaderNodeLightPath"); c = N.new("ShaderNodeBackground"); c.inputs[0].default_value = rgb(background); x = N.new("ShaderNodeMixShader"); L.new(lp.outputs["Is Camera Ray"], x.inputs[0]); L.new(b.outputs[0], x.inputs[1]); L.new(c.outputs[0], x.inputs[2]); L.new(x.outputs[0], N["World Output"].inputs[0]); return l


def camera(loc, target, lens=70, res=(1080, 1920)):
    sc = bpy.context.scene; c = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera")); sc.collection.objects.link(c); c.data.lens = lens; c.location = loc; c.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); sc.camera = c; sc.render.resolution_x, sc.render.resolution_y = res; return c
