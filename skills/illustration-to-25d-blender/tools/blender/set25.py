"""Things of the set made by code: lanterns, signs, bowls, machines, steam, rain, dust, lamps. For Blender 5, on top of kit25.

    import kit25 as k, set25 as t
    body = t.Shape().turn([(.0, .2), (.15, .2), (.2, 0), (.15, -.2)]).make("Lantern", [t.glowing("Paper", (1, .25, .12))], parent=hook)
    sg = k.Signals("analisis/senales.json"); sg.swing(hook, "farol")          it moves as the one in the H3 video

Why: a cut-out turns like cardboard. What is built from numbers has a volume, takes light, casts it on the painting and can be seen from another side.
Everything is in metres, in the space of kit25: camera at the origin, +Y away from it, Z up. A shape is built around its own origin; put that origin where it turns.
"""
import bpy, math
import numpy as np
from mathutils import Euler, Matrix, Vector
import kit25 as k

rad = math.radians


# ---------------------------------------------------------------- shapes from numbers
class Shape:
    """Collects pieces and makes one object of them. Every piece takes `mat`, the number of its material in the list given to make().
    at(loc, rot, scale) moves the pieces that come after it; rot in degrees."""

    def __init__(self): self.v, self.f, self.m, self.s, self.M = [], [], [], [], Matrix()

    def at(self, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0):
        sc = scale if isinstance(scale, (tuple, list)) else (scale,) * 3; self.M = Matrix.Translation(loc) @ Euler([rad(q) for q in rot]).to_matrix().to_4x4() @ Matrix.Diagonal((*sc, 1)); return self

    def add(self, P, F, mat=0, smooth=True):
        """points and faces of your own"""
        b = len(self.v); self.v += [tuple(self.M @ Vector(p)) for p in P]; self.f += [[b + i for i in q] for q in F]; self.m += [mat] * len(F); self.s += [smooth] * len(F); return self

    def _skin(self, rings, mat, smooth, close=True, caps=False):
        n = len(rings[0]); F = [[r * n + i, r * n + (i + 1) % n, (r + 1) * n + (i + 1) % n, (r + 1) * n + i] for r in range(len(rings) - 1) for i in range(n if close else n - 1)]; self.add([p for q in rings for p in q], F, mat, smooth)
        if caps: self.add(rings[0], [list(range(n))[::-1]], mat, False); self.add(rings[-1], [list(range(n))], mat, False)
        return self

    def turn(self, profile, mat=0, seg=48, smooth=True, squash=1.0):
        """a lathe: profile = [(radius, z), ...] from top to bottom. Lamps, bowls, bottles, bells, columns. squash flattens it in depth."""
        return self._skin([[(r * math.cos(math.tau * i / seg), r * squash * math.sin(math.tau * i / seg), z) for i in range(seg)] for r, z in reversed(profile)], mat, smooth)

    def ball(self, r, mat=0, seg=32): return self.turn([(r * math.sin(math.pi * i / (seg // 2)), r * math.cos(math.pi * i / (seg // 2))) for i in range(seg // 2 + 1)], mat, seg)

    def block(self, size, mat=0):
        x, y, z = (q / 2 for q in size); return self.add([(a * x, b * y, c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)], [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]], mat, False)

    def plate(self, outline, thick, mat=0, hole=None):
        """a board cut to a shape: outline = [(x, z), ...]. hole = another outline with as many points as the first"""
        a, b = -thick / 2, thick / 2; f, g = [(x, a, z) for x, z in outline], [(x, b, z) for x, z in outline]; n = len(f)
        if hole is None: self.add(f, [list(range(n))], mat, False).add(g, [list(range(n))[::-1]], mat, False); return self._skin([f, g], mat, False)
        h, i = [(x, a, z) for x, z in hole], [(x, b, z) for x, z in hole]
        for p, q in ((f, g), (g, i), (i, h), (h, f)): self._skin([p, q], mat, False)
        return self

    def gear(self, teeth, r, depth, thick, mat=0, hole=.35):
        """a cogwheel in the plane of the picture; it turns around its own Y axis"""
        o = [((r + (depth if j in (1, 2) else 0)) * math.sin(math.tau * (i + q) / teeth), (r + (depth if j in (1, 2) else 0)) * math.cos(math.tau * (i + q) / teeth)) for i in range(teeth) for j, q in enumerate((.0, .12, .38, .5, .62, .75, .88))]; return self.plate(o, thick, mat, [(x / math.hypot(x, z) * r * hole, z / math.hypot(x, z) * r * hole) for x, z in o])

    def tube(self, path, radius, mat=0, seg=12, closed=False):
        """a wire, a pipe, a cord, a handle: radius is one number or one for each point"""
        P = [Vector(p) for p in path]; n = len(P); R = radius if isinstance(radius, (list, tuple)) else [radius] * n; T = [((P[(i + 1) % n] if closed or i < n - 1 else P[i]) - (P[i - 1] if closed or i else P[i])).normalized() for i in range(n)]; u = T[0].orthogonal().normalized(); rings = []
        for i in range(n): u = (u - T[i] * u.dot(T[i])).normalized(); w = T[i].cross(u); rings.append([tuple(P[i] + (u * math.cos(math.tau * j / seg) + w * math.sin(math.tau * j / seg)) * R[i]) for j in range(seg)])
        return self._skin(rings + rings[:1] if closed else rings, mat, True, caps=not closed)

    def make(self, name, mats=(), loc=(0, 0, 0), parent=None, coll=None, bevel=0.0, ink=0.0, ink_color=(.012, .012, .02)):
        """bevel = metres of rounded edge. ink = metres of drawn line around it"""
        import bmesh
        me = bpy.data.meshes.new(name); me.from_pydata(self.v, [], self.f); me.polygons.foreach_set("material_index", self.m); me.polygons.foreach_set("use_smooth", self.s); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=1e-7); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new(name, me); (coll or (parent.users_collection[0] if parent and parent.users_collection else k.S.sc.collection)).objects.link(ob); ob.parent = parent; ob.location = loc
        for m in mats: me.materials.append(getattr(m, "m", m))
        if bevel: b = ob.modifiers.new("Canto", "BEVEL"); b.width = bevel; b.segments = 2; b.limit_method = "ANGLE"; b.angle_limit = rad(35)
        if ink: outline(ob, ink, ink_color)
        return ob


def silhouette(png, rows=40, box=None):
    """Profile for turn() taken from a cut-out: [(radius, z), ...] in picture widths, with z = 0 in the middle of its height. Multiply by depth / S.f for metres.
    The axis of the drawing has to be vertical."""
    im = k.image(png); a = k.pixels(im)[..., 3] > .5; h, w = a.shape; b = box or k.box_of(png.rsplit(".", 1)[0] + ".json"); W = b[2] - b[0]; H = (b[3] - b[1]) * k.S.asp; r = [y for y in range(h) if a[y].any()]; o = []
    for i in range(rows + 1): y = r[round(i / rows * (len(r) - 1))]; x = np.flatnonzero(a[y]); o.append(((x[-1] - x[0] + 1) / w * W / 2, (.5 - (y + .5) / h) * H))
    return [(0, o[0][1])] + o + [(0, o[-1][1])]


# ---------------------------------------------------------------- materials
class _Nodes:
    def __init__(self, tree): self.t, self.n = tree, tree.nodes
    def link(self, a, b): self.t.links.new(a, b)
    def add(self, kind, **kw):
        x = self.n.new(kind)
        for a, v in kw.items(): setattr(x, a, v)
        return x
    def put(self, sock, v): self.link(v, sock) if hasattr(v, "is_output") else setattr(sock, "default_value", v)
    def m(self, op, a, b=0.0, c=0.0, clamp=False):
        x = self.add("ShaderNodeMath", operation=op, use_clamp=clamp); [self.put(x.inputs[i], q) for i, q in enumerate((a, b, c)[:len(x.inputs)])]; return x.outputs[0]
    def step(self, x, a, b): q = self.add("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP"); self.put(q.inputs[0], x); q.inputs[1].default_value, q.inputs[2].default_value = min(a, b), max(a, b); q.inputs[3].default_value, q.inputs[4].default_value = (0, 1) if a <= b else (1, 0); return q.outputs[0]
    def xyz(self, x=0.0, y=0.0, z=0.0): q = self.add("ShaderNodeCombineXYZ"); [self.put(q.inputs[i], v) for i, v in enumerate((x, y, z))]; return q.outputs[0]
    def split(self, v): q = self.add("ShaderNodeSeparateXYZ"); self.link(v, q.inputs[0]); return q.outputs
    def noise(self, v, scale=1.0, detail=2.0, rough=.5): q = self.add("ShaderNodeTexNoise"); self.link(v, q.inputs["Vector"]); q.inputs["Scale"].default_value = scale; q.inputs["Detail"].default_value = detail; q.inputs["Roughness"].default_value = rough; return q.outputs[0]
    def mix(self, f, a, b, blend="MIX"): q = self.add("ShaderNodeMix", data_type="RGBA", blend_type=blend); self.put(q.inputs[0], f); [self.put(q.inputs[i], v if hasattr(v, "is_output") else (*v[:3], 1)) for i, v in ((6, a), (7, b))]; return q.outputs[2]
    def value(self, name, v): q = self.add("ShaderNodeValue", name=name, label=name); q.outputs[0].default_value = v; return q.outputs[0]


class Look:
    """Material of something made by code. key("gain", {1: 1, 20: .2}) like kit25.Mat; what can be keyed is in .val"""

    def __init__(self, name, blend=False): self.m, self.t, self.out = k._new_mat(name); self.N = _Nodes(self.t); self.val = {}; self.m.surface_render_method = "BLENDED" if blend else "DITHERED"
    def value(self, n, v): s = self.N.value(n, v); self.val[n] = s.node; return s
    def key(self, name, frames):
        s = self.val[name].outputs[0]
        for f, v in frames.items(): s.default_value = v; s.keyframe_insert("default_value", frame=f)
    def emit(self, color, strength=None, alpha=None):
        N = self.N; e = N.add("ShaderNodeEmission"); N.put(e.inputs[0], color if hasattr(color, "is_output") else (*color[:3], 1)); N.put(e.inputs[1], strength if strength is not None else self.value("gain", 1.0)); o = e.outputs[0]
        if alpha is not None: t = N.add("ShaderNodeBsdfTransparent"); x = N.add("ShaderNodeMixShader"); N.put(x.inputs[0], alpha); N.link(t.outputs[0], x.inputs[1]); N.link(o, x.inputs[2]); o = x.outputs[0]
        N.link(o, self.out.inputs[0]); return self


def cel(name, color, shade=.45, tint=(.75, .8, 1.0), cut=.18, soft=.03, high=0.0, high_at=.75, lines=None):
    """Drawn colour in two flat tones that depend on the lamps of the scene (lamp()): lit, and in shade = color x shade x tint.
    high = how much white the third tone has, for metal and glaze. cut and high_at = how much light each tone needs. lines = what stripes() returns."""
    L = Look(name); N = L.N; d = N.add("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value = (1, 1, 1, 1); s = N.add("ShaderNodeShaderToRGB"); N.link(d.outputs[0], s.inputs[0]); c = N.split(s.outputs[0]); top = N.m("MAXIMUM", N.m("MAXIMUM", c[0], c[1]), c[2])
    hue = N.add("ShaderNodeVectorMath", operation="DIVIDE"); N.link(s.outputs[0], hue.inputs[0]); N.link(N.xyz(*[N.m("MAXIMUM", top, 1e-4)] * 3), hue.inputs[1]); dark = tuple(a * shade * b for a, b in zip(color, tint)); lit = N.mix(.6, color, N.mix(1.0, color, hue.outputs[0], "MULTIPLY")); o = N.mix(N.step(top, cut - soft, cut + soft), dark, lit)
    if high: o = N.mix(N.m("MULTIPLY", N.step(top, high_at - soft, high_at + soft), high), o, (1, 1, 1))
    return L.emit(lines(N, o) if lines else o)


def glowing(name, color, edge=None, lines=None):
    """Paper with a light inside, a bulb, a neon tube: `color` where it faces the camera, `edge` where it turns away (darker and deeper if left out)."""
    L = Look(name); N = L.N; f = N.add("ShaderNodeLayerWeight").outputs["Facing"]; o = N.mix(N.m("POWER", f, 1.15, clamp=True), color, edge or tuple(c * q for c, q in zip(color, (.8, .4, .4)))); return L.emit(lines(N, o) if lines else o)


def stripes(across=0, around=0, width=.06, color=(.05, .015, .02), top=1.0, bottom=-1.0, strength=1.0, phase=0.0):
    """Lines drawn on a turned shape: `across` of them between z = top and z = bottom, `around` of them from top to bottom. For lines= in the materials."""
    def paint(N, c):
        x, y, z = N.split(N.add("ShaderNodeTexCoord").outputs["Object"]); m = None
        near = lambda q, w: N.step(N.m("ABSOLUTE", N.m("SUBTRACT", N.m("FRACT", N.m("ADD", q, .5)), .5)), w * .75, w * .35)
        if across: m = near(N.m("MULTIPLY", N.m("DIVIDE", N.m("SUBTRACT", z, bottom), top - bottom), across), width)
        if around: a = near(N.m("ADD", N.m("MULTIPLY", N.m("DIVIDE", N.m("ARCTAN2", y, x), math.tau), around), phase), width * .5); m = N.m("MAXIMUM", m, a) if m is not None else a
        return N.mix(N.m("MULTIPLY", m, strength), c, color) if m is not None else c
    return paint


def drawn(ob, name, png, gain=1.0):
    """Projects the drawing from the camera on something made by code, where it is now: at rest it looks exactly like the drawing, and it moves in 3D.
    Returns a kit25.Mat. The shape should end just inside the drawn edge."""
    bpy.context.view_layer.update(); M = ob.matrix_world; P = np.array([M @ v.co for v in ob.data.vertices]); uv = k.picture_uv(P); me = ob.data; lay = me.uv_layers.get("uv") or me.uv_layers.new(name="uv"); vi = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", vi)
    lay.data.foreach_set("uv", np.stack([uv[:, 0], 1 - uv[:, 1]], 1)[vi].astype(np.float32).ravel()); m = k.Mat(name, png, gain=gain); k.opaque(m); me.materials.clear(); me.materials.append(m.m); me.polygons.foreach_set("material_index", [0] * len(me.polygons)); return m


def outline(ob, width, color=(.012, .012, .02)):
    """The drawn line around a shape: a copy a little larger, seen only from the inside"""
    m = bpy.data.materials.get("Tinta%02x%02x%02x" % tuple(int(255 * min(1, c)) for c in color))
    if not m: m, t, out = k._new_mat("Tinta%02x%02x%02x" % tuple(int(255 * min(1, c)) for c in color)); e = t.nodes.new("ShaderNodeEmission"); e.inputs[0].default_value = (*color, 1); t.links.new(e.outputs[0], out.inputs[0]); m.use_backface_culling = True
    ob.data.materials.append(m); s = ob.modifiers.new("Linea", "SOLIDIFY"); s.thickness = width; s.offset = 1; s.use_flip_normals = True; s.use_rim = False; s.material_offset = len(ob.data.materials); return s


# ---------------------------------------------------------------- lamps: they light what is made by code, and the painting too
class Lamp:
    """Point of light. on = kit25.Mat materials (the plate, the character) that it also brightens around it, as a real lamp would.
    key({frame: how much}) turns it up and down everywhere at once: 1 = as created."""

    def __init__(self, name, color, power=20.0, radius=.8, loc=(0, 0, 0), parent=None, on=(), wash=.8, size=.05, coll=None):
        d = bpy.data.lights.new(name, "POINT"); d.color = color[:3]; d.energy = power; d.shadow_soft_size = size; self.ob = bpy.data.objects.new(name, d); (coll or (parent.users_collection[0] if parent and parent.users_collection else k.S.sc.collection)).objects.link(self.ob); self.ob.parent = parent; self.ob.location = loc; self.power = power; self.color = color; self.wash = wash; self.sock = [m.light(ob=self.ob, radius=radius, rgb=[wash * c for c in color[:3]]) for m in [*on, *[q.behind for q in on if getattr(q, 'behind', None)]]]

    def key(self, frames):
        for f, v in frames.items():
            self.ob.data.energy = self.power * v; self.ob.data.keyframe_insert("energy", frame=f)
            for s in self.sock: s.default_value = [self.wash * c * v for c in self.color[:3]]; s.keyframe_insert("default_value", frame=f)


def halo(name, loc=(0, 0, 0), radius=.5, color=(1, .4, .2), strength=.5, parent=None, soft=2.2):
    """Soft glow in the air around a lamp: a card that always faces the camera. Returns (object, material); "gain" can be keyed."""
    L = Look(name, blend=True); N = L.N; r = N.m("MULTIPLY", N.add("ShaderNodeVectorMath", operation="LENGTH").outputs["Value"], 1.0); v = r.node.inputs[0].links[0].from_node; N.link(N.add("ShaderNodeTexCoord").outputs["Object"], v.inputs[0]); fall = N.m("POWER", N.m("SUBTRACT", 1.0, N.m("DIVIDE", r, radius), clamp=True), soft); e = N.add("ShaderNodeEmission"); e.inputs[0].default_value = (*color[:3], 1); N.link(N.m("MULTIPLY", fall, L.value("gain", strength)), e.inputs[1]); t = N.add("ShaderNodeBsdfTransparent"); a = N.add("ShaderNodeAddShader"); N.link(e.outputs[0], a.inputs[0]); N.link(t.outputs[0], a.inputs[1]); N.link(a.outputs[0], L.out.inputs[0])
    ob = Shape().add([(-radius, 0, -radius), (radius, 0, -radius), (radius, 0, radius), (-radius, 0, radius)], [[0, 1, 2, 3]], 0, False).make(name, [L], loc, parent); return ob, L


# ---------------------------------------------------------------- air: steam, rain, dust and falling things
def clock(N, name="Reloj"):
    """seconds since the first frame, inside a material"""
    s = N.value(name, 0.0); sc = k.S.sc; a, b = sc.frame_start, max(sc.frame_end, sc.frame_start + 1)
    for f in (a, b): s.default_value = (f - a) / sc.render.fps; s.keyframe_insert("default_value", frame=f)
    for c in k.curves(N.t): c.extrapolation = "LINEAR"; [setattr(q, "interpolation", "LINEAR") for q in c.keyframe_points if s.node.name in c.data_path]
    return s


def steam(name, base, width, height, color=(.80, .87, .92), density=.5, rise=.3, curl=1.0, flat=.7, spread=1.6, sheets=1, seed=0.0, coll=None, parent=None):
    """Steam, smoke, incense over a point: base = its place in space (S.place), width at the bottom and height in metres, spread = how much wider at the top,
    curl = how much it snakes, sheets = 2 for a thicker cloud.
    rise = metres per second; "flow" in signals.py measures it. flat: 0 = soft vapour, 1 = drawn with a clear edge. "density" can be keyed. Returns (objects, materials)."""
    obs, looks = [], []; W = width * (spread * 1.3 + .6 + curl)
    for i in range(sheets):
        L = Look(f"{name}{i}", blend=True); N = L.N; x, _, z = N.split(N.add("ShaderNodeTexCoord").outputs["Object"]); t = clock(N); y = N.m("DIVIDE", z, height); q = seed * 7.3 + i * 3.7; up = N.m("SUBTRACT", N.m("DIVIDE", z, width), N.m("MULTIPLY", t, rise / width))
        way = N.m("ADD", N.m("MULTIPLY", N.m("SINE", N.m("ADD", N.m("MULTIPLY", up, 3.3), q)), .34), N.m("SUBTRACT", N.noise(N.xyz(q, N.m("MULTIPLY", up, .8), N.m("MULTIPLY", t, .25)), 1.0, 1.0), .5)); xx = N.m("SUBTRACT", N.m("DIVIDE", x, width), N.m("MULTIPLY", way, N.m("MULTIPLY", N.m("ADD", N.m("MULTIPLY", y, .75), .25), curl)))      # the column snakes, more the higher it is
        lobe = N.m("ADD", .74, N.m("MULTIPLY", N.m("ABSOLUTE", N.m("SINE", N.m("ADD", N.m("MULTIPLY", up, 2.6), N.m("ADD", N.m("MULTIPLY", N.m("SIGN", xx), .8), q)))), .42)); half = N.m("MULTIPLY", N.m("ADD", .40, N.m("MULTIPLY", N.m("POWER", N.m("MAXIMUM", y, 0.0), .75), (spread - 1) * .42)), lobe); puff = N.noise(N.xyz(N.m("MULTIPLY", xx, 1.2), N.m("MULTIPLY", up, 1.1), N.m("ADD", N.m("MULTIPLY", t, .3), q)), 1.3, 2.0, .5)      # and swells in round puffs, not the same on both sides
        body = N.m("SUBTRACT", 1.0, N.m("DIVIDE", N.m("ABSOLUTE", xx), half)); d = N.m("ADD", body, N.m("MULTIPLY", N.m("SUBTRACT", puff, .5), .55)); soft = N.m("MULTIPLY", N.step(d, .0, .85), N.step(body, .0, .25)); hard = N.m("MULTIPLY", N.step(body, .0, .05), N.m("ADD", .66, N.m("MULTIPLY", N.step(d, .34, .42), .34))); al = N.m("ADD", N.m("MULTIPLY", soft, 1 - flat), N.m("MULTIPLY", hard, flat))
        al = N.m("MULTIPLY", N.m("MULTIPLY", al, N.m("MULTIPLY", N.step(y, .0, .10), N.step(y, .98, .45))), N.m("MULTIPLY", L.value("density", density), 1.0 if i == 0 else .45), clamp=True); L.emit(color, alpha=al); s = .5 * W
        ob = Shape().add([(-s, 0, 0), (s, 0, 0), (s, 0, height), (-s, 0, height)], [[0, 1, 2, 3]], 0, False).make(f"{name}{i}", [L], Vector(base) + Vector((0, i * width * .12, 0)), parent, coll); obs.append(ob); looks.append(L)
    return obs, looks


def rain(name="Lluvia", count=260, near=1.2, far=9.0, speed=8.0, length=.30, width=.0035, slant=.05, color=(.75, .85, .95), opacity=.30, seed=1, coll=None):
    """Streaks that fall through the whole view between two distances, in one object. slant = metres to the right for each metre down."""
    S, r = k.S, np.random.default_rng(seed); T = (S.sc.frame_end - S.sc.frame_start + 2) / S.sc.render.fps; P, F, A = [], [], []
    for _ in range(count):
        d = math.sqrt(r.uniform(near ** 2, far ** 2)); h = S.asp * d / S.f; col = h * 1.4 + length; x0 = r.uniform(-.65, .65) * d / S.f; z0 = r.uniform(0, col); a = r.uniform(.4, 1); w = width * r.uniform(.7, 1.2)
        for j in range(int(speed * T / col) + 2): z = -h * .7 + z0 + j * col; b = len(P); x = x0 - slant * z; P += [(x - w / 2, d, z), (x + w / 2, d, z), (x + w / 2 - slant * length, d, z + length), (x - w / 2 - slant * length, d, z + length)]; F.append([b, b + 1, b + 2, b + 3]); A += [a, a, 0, 0]
    L = Look(name, blend=True); at = L.N.add("ShaderNodeAttribute", attribute_name="fuerza"); L.emit(color, alpha=L.N.m("MULTIPLY", at.outputs["Fac"], L.value("opacity", opacity))); s = Shape().add(P, F, 0, False); me = bpy.data.meshes.new(name); me.from_pydata(s.v, [], s.f); me.materials.append(L.m); ob = bpy.data.objects.new(name, me); (coll or S.sc.collection).objects.link(ob); k.attr(ob, "fuerza", A); a, b = S.sc.frame_start, S.sc.frame_end + 1; t = (b - a) / S.sc.render.fps; k.key(ob, "location", {a: (0, 0, 0), b: (slant * speed * t, 0, -speed * t)}, interp="LINEAR"); return ob, L


def flakes(name, count=40, png=None, size=.05, near=1.0, far=6.0, fall=.35, sway=.25, spin=120.0, color=(1, 1, 1), gain=1.0, opacity=.8, box=(-.05, -.1, 1.05, 1.1), seed=1, coll=None):
    """Snow, petals, feathers, leaves, ash, dust: each one drifts and turns by itself. png = a cut-out, or nothing for soft dots. fall < 0 rises, like embers."""
    S, r = k.S, np.random.default_rng(seed); a, b = S.sc.frame_start, S.sc.frame_end; T = (b - a) / S.sc.render.fps; obs = []
    if png: m = k.Mat(name, png, gain=gain); im = k.image(png); asp = im.size[1] / im.size[0]
    else: m = Look(name, blend=True); N = m.N; v = N.add("ShaderNodeVectorMath", operation="LENGTH"); N.link(N.add("ShaderNodeTexCoord").outputs["Object"], v.inputs[0]); m.emit(color, m.value("gain", gain), N.m("MULTIPLY", N.step(v.outputs["Value"], .5, .1), m.value("fade", opacity))); asp = 1.0
    n = 1 if not png else 5; g = np.linspace(-.5, .5, n + 1); P = [(x, .12 * (x * x * 4 - .5) * (png is not None), z * asp) for z in g for x in g]; F = [[j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i] for j in range(n) for i in range(n)]; me = bpy.data.meshes.new(name); me.from_pydata(P, [], F); uv = me.uv_layers.new(name="uv"); vi = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", vi); uv.data.foreach_set("uv", np.array([(x + .5, z / asp + .5) for x, _, z in P], np.float32)[vi].ravel()); me.materials.append(m.m)
    for i in range(count):
        d = r.uniform(near, far); u, v = r.uniform(box[0], box[2]), r.uniform(box[1], box[3]); o = S.place(u, v, d); ob = bpy.data.objects.new(f"{name}{i}", me); (coll or S.sc.collection).objects.link(ob); s = size * r.uniform(.55, 1.3); ob.scale = (s,) * 3; ph, w, dr, turn = r.uniform(0, math.tau, 3), r.uniform(.25, .55), r.uniform(-.1, .1), r.uniform(-1, 1, 3) * rad(spin); start = r.uniform(0, math.tau, 3) if png else np.zeros(3)
        for f in sorted({*range(a, b + 1, 5), b}): t = (f - a) / S.sc.render.fps - T / 2; ob.location = (o.x + sway * math.sin(math.tau * w * t + ph[0]) + dr * t, o.y + .5 * sway * math.sin(math.tau * w * .7 * t + ph[1]), o.z - fall * t + .25 * sway * math.sin(math.tau * w * 2 * t + ph[0])); ob.keyframe_insert("location", frame=f); ob.rotation_euler = start + turn * t * (png is not None) + .5 * np.sin(math.tau * w * t + ph) * (png is not None); ob.keyframe_insert("rotation_euler", frame=f)
        obs.append(ob)
    return obs, m


# ---------------------------------------------------------------- motion by rule
def spin(ob, angles, axis=1, first=1):
    """angles in degrees, one per frame, as signals.py gives them: positive = the lower end goes to the right of the picture. axis 1 turns in the plane of the picture"""
    for i, a in enumerate(angles): ob.rotation_euler[axis] = -rad(float(a)); ob.keyframe_insert("rotation_euler", index=axis, frame=first + i)


def pendulum(amplitude, period, phase=0.0, center=0.0, decay=0.0, frames=None):
    """Degrees per frame of something that hangs, with the numbers of signals.py: for a shot longer than the video. decay = share that it loses in each swing"""
    f = np.arange(frames or k.S.sc.frame_end); return center + amplitude * (1 - decay) ** (f / period) * np.sin(math.tau * f / period + phase)


def hanging(angles, arm, length, damping=.12):
    """What hangs from something that swings (a tassel, a chain, an earring), by real physics: angles = those of the thing above, arm = metres from its hook to this one,
    length = metres of what hangs. Returns the degrees for spin(), in the frame of its parent."""
    fps, sub = k.S.sc.render.fps, 20; n = len(angles); a = np.radians(np.interp(np.arange(-3 * fps * sub, n * sub) / sub, np.arange(n), angles)); a = np.convolve(np.pad(a, 60, mode="edge"), np.hanning(121) / np.hanning(121).sum(), "valid"); dt = 1 / fps / sub; x = arm * np.sin(a); acc = np.gradient(np.gradient(x, dt), dt); w2 = 9.81 / length; p, q, out = float(a[0]), 0.0, []
    for g in acc: q += (-w2 * math.sin(p) - 2 * damping * math.sqrt(w2) * q - g / length * math.cos(p)) * dt; p += q * dt; out.append(p)
    return np.degrees(np.array(out) - a)[3 * fps * sub::sub][:n]


def drift(ob, path, amount, every=1.5, index=-1, seed=0, step=4):
    """A small wander that never repeats (a hand-held camera, a boat, something that floats): amount = how far, every = seconds between one direction and another"""
    r = np.random.default_rng(seed); sc = k.S.sc; n = sc.frame_end + 1; base = np.array(getattr(ob, path), float); am = np.broadcast_to(np.array(amount, float), base.shape); kn = np.arange(-2, n / sc.render.fps / every + 3); V = [r.uniform(-1, 1, len(kn)) for _ in base]
    def at(t, v): u = t / every + 2; i = int(u); w = u - i; w = w * w * (3 - 2 * w); return v[i] * (1 - w) + v[i + 1] * w
    for f in sorted({*range(1, n, step), n - 1}):
        q = [b + a * (at(f / sc.render.fps, v) - at(1 / sc.render.fps, v)) for b, a, v in zip(base, am, V)]
        if index >= 0: getattr(ob, path)[index] = q[index]
        else: setattr(ob, path, q)
        ob.keyframe_insert(path, index=index, frame=f)


def ticks(ob, degrees, every, axis=1, first=1, rebound=.25, quick=2):
    """A hand of a clock, a counter, a sign that turns: jumps by so many degrees every so many frames, passes a little and comes back"""
    a = math.degrees(ob.rotation_euler[axis]); f = float(first); end = k.S.sc.frame_end
    while f <= end:
        for g, v in ((f, a), (f + quick, a + degrees * (1 + rebound)), (f + 2 * quick, a + degrees * (1 - rebound * .35)), (f + 3 * quick, a + degrees)): ob.rotation_euler[axis] = rad(v); ob.keyframe_insert("rotation_euler", index=axis, frame=g)
        a += degrees; f += every


def flicker(amount=.12, every=.12, base=1.0, drops=0.0, seed=0, frames=None):
    """{frame: value} for a flame or a tired lamp. drops = how many times per second it almost goes out"""
    r = np.random.default_rng(seed); n = frames or k.S.sc.frame_end; fps = k.S.sc.render.fps; kn = r.uniform(-1, 1, int(n / fps / every) + 3); f = np.arange(n); u = f / fps / every; y = base * (1 + amount * np.interp(u, np.arange(len(kn)), kn))
    for c in np.flatnonzero(r.random(n) < drops / fps): y[c:c + r.integers(1, 4)] *= .25
    return {int(i) + 1: float(v) for i, v in enumerate(y)}
