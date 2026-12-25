"""2.5D kit for Blender 5: turns cut-out pictures into relief meshes placed in real perspective, and animates them.

Conventions
  - The camera sits at the origin looking along +Y, Z up. One unit = one metre (MoGe scale).
  - A point of a picture is (u, v), fractions of its width and height, v down.
  - `place(u, v, d)` is the 3D point that the camera sees at (u, v) at depth d. A layer built this way matches the picture exactly.
Nothing here knows about a particular character. See examples/ for a complete scene.
"""
import bpy, json, math, os
import numpy as np
from mathutils import Matrix, Vector

S = None                                   # current Stage


class Stage:
    """New empty scene with a camera that matches the picture."""

    def __init__(self, picture, fov_x, res=(1080, 1936), fps=24, frames=124):
        global S; S = self
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.W, self.H = picture; self.f = .5 / math.tan(math.radians(fov_x) / 2)          # focal length in picture widths
        self.asp = self.H / self.W; sc = self.sc = bpy.context.scene
        sc.render.engine = "BLENDER_EEVEE"; sc.render.resolution_x, sc.render.resolution_y = res; sc.render.fps = fps
        sc.frame_start, sc.frame_end = 1, frames; self.fps = fps
        sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"; sc.render.film_transparent = False
        w = bpy.data.worlds.new("Mundo"); sc.world = w; w.color = (0, 0, 0)
        cam = bpy.data.cameras.new("Camara"); cam.sensor_fit = "HORIZONTAL"; cam.angle_x = math.radians(fov_x); cam.clip_start = .02; cam.clip_end = 500
        self.rig = self.empty("CamaraRig"); self.cam = bpy.data.objects.new("Camara", cam); sc.collection.objects.link(self.cam)
        self.cam.parent = self.rig; self.cam.rotation_euler = (math.pi / 2, 0, 0); sc.camera = self.cam

    def place(self, u, v, d):
        return Vector(((u - .5) * d / self.f, d, -(v - .5) * self.asp * d / self.f))

    def coll(self, name, parent=None):
        c = bpy.data.collections.get(name)
        if not c: c = bpy.data.collections.new(name); (parent or self.sc.collection).children.link(c)
        return c

    def empty(self, name, loc=(0, 0, 0), parent=None, coll=None, size=.1):
        e = bpy.data.objects.new(name, None); e.empty_display_size = size; e.location = loc; e.parent = parent
        (coll or self.sc.collection).objects.link(e); return e


# ---------------------------------------------------------------- pictures and materials
def image(path, data=False):
    im = bpy.data.images.load(os.path.abspath(path), check_existing=True); im.alpha_mode = "CHANNEL_PACKED"
    if data: im.colorspace_settings.name = "Non-Color"
    return im


def pixels(im, step=1):
    w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); return a.reshape(h, w, 4)[::-1][::step, ::step]      # row 0 = top


def _new_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); m.surface_render_method = "DITHERED"      # writes depth: no sorting problems, and depth of field and motion blur work
    m.use_backface_culling = False; m.show_transparent_back = True
    return m, t, t.nodes.new("ShaderNodeOutputMaterial")


class Mat:
    """Unlit picture material: texture x gain, own alpha. Extra controls are plain value nodes that can be keyed or driven:
    gain, fade (0..1 opacity), mix (second picture), tint_amount. `glow` adds light where the picture is saturated red, for eyes and neon."""

    def __init__(self, name, path, second=None, gain=1.0, glow=0.0, tint=(1, 1, 1), blend=False):
        m, t, out = _new_mat(name); self.m, self.t = m, t; self.name, self.lights, self.behind = name, None, None; n = t.nodes; L = t.links.new
        if blend: m.surface_render_method = "BLENDED"
        self.val = {}
        def value(k, v):
            x = n.new("ShaderNodeValue"); x.name = x.label = k; x.outputs[0].default_value = v; self.val[k] = x; return x.outputs[0]
        def math_(op, a, b, clamp=False):
            x = n.new("ShaderNodeMath"); x.operation = op; x.use_clamp = clamp
            for i, q in enumerate((a, b)):
                if isinstance(q, (int, float)): x.inputs[i].default_value = q
                elif q is not None: L(q, x.inputs[i])
            return x.outputs[0]
        self.math = math_
        def tex(p):
            x = n.new("ShaderNodeTexImage"); x.image = image(p); x.extension = "EXTEND"; return x
        a = tex(path); col, al = a.outputs["Color"], a.outputs["Alpha"]
        if second:
            b = tex(second); k = value("mix", 0.0)
            c = n.new("ShaderNodeMix"); c.data_type = "RGBA"; L(k, c.inputs[0]); L(col, c.inputs[6]); L(b.outputs["Color"], c.inputs[7]); col = c.outputs[2]
            c = n.new("ShaderNodeMix"); c.data_type = "FLOAT"; L(k, c.inputs[0]); L(al, c.inputs[2]); L(b.outputs["Alpha"], c.inputs[3]); al = c.outputs[0]
        g = value("gain", gain)
        if glow:                                                            # saturated red gets extra light
            s = n.new("ShaderNodeSeparateColor"); L(col, s.inputs[0]); red = math_("SUBTRACT", s.outputs[0], math_("MAXIMUM", s.outputs[1], s.outputs[2]))
            more = math_("MULTIPLY", math_("POWER", math_("MAXIMUM", red, 0.0), 1.5), value("glow", glow)); v = n.new("ShaderNodeCombineXYZ")
            for i, q in enumerate((1.0, .3, .8)): L(math_("ADD", g, math_("MULTIPLY", more, q)), v.inputs[i])      # less green: brighter red stays crimson instead of turning orange
            x = n.new("ShaderNodeVectorMath"); x.operation = "MULTIPLY"; L(col, x.inputs[0]); L(v.outputs[0], x.inputs[1]); col, g = x.outputs[0], None
        tn = n.new("ShaderNodeMix"); tn.data_type = "RGBA"; tn.blend_type = "MULTIPLY"; tn.clamp_result = False; ta = value("tint_amount", 1.0 if tint != (1, 1, 1) else 0.0)
        L(ta, tn.inputs[0]); L(col, tn.inputs[6]); tn.inputs[7].default_value = (*tint, 1); self.tint = tn
        e = n.new("ShaderNodeEmission"); L(tn.outputs[2], e.inputs[0]); self.em = e
        if g is not None: L(g, e.inputs[1])
        at = n.new("ShaderNodeAttribute"); at.attribute_name = "cover"; edge = value("fringe", 1.0)      # fringe: opacity of the parts that the next drawing leaves uncovered (Motion.fade)
        al = math_("MULTIPLY", math_("MULTIPLY", al, value("fade", 1.0)), math_("ADD", edge, math_("MULTIPLY", at.outputs["Fac"], math_("SUBTRACT", 1.0, edge)))); self.alpha = al
        tr = n.new("ShaderNodeBsdfTransparent"); mx = n.new("ShaderNodeMixShader"); L(al, mx.inputs[0]); L(tr.outputs[0], mx.inputs[1]); L(e.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0]); self.mx = mx

    def light(self, ob=None, radius=.8, box=None, soft=.03, rgb=(0, 0, 0)):
        """Light that changes on the painting. The picture is multiplied by 1 + rgb inside an area: around an object that moves (ob, radius in metres), or in a
        box of the picture (u0, v0, u1, v1, with a soft edge). rgb = (0, 0, 0) leaves it as painted, (-1, -1, -1) black, (.6, .3, .1) warmer and brighter.
        Returns the socket with rgb, which can be keyed; Signals.light does it with what the video shows. Call it as many times as lights there are."""
        n = self.t.nodes; L = self.t.links.new; m = self.math
        if ob is not None:
            c = n.new("ShaderNodeTexCoord"); c.object = ob; w = n.new("ShaderNodeMapping"); q = n.new("ShaderNodeVectorMath"); q.operation = "LENGTH"; L(c.outputs["Object"], w.inputs[0]); L(w.outputs[0], q.inputs[0]); x = m("DIVIDE", q.outputs["Value"], radius); area = m("DIVIDE", 1.0, m("POWER", m("ADD", m("MULTIPLY", x, x), 1.0), 2.0))
        else:
            c = n.new("ShaderNodeAttribute"); c.attribute_name = "pic"; q = n.new("ShaderNodeSeparateXYZ"); L(c.outputs["Vector"], q.inputs[0]); area = None
            for v, a, b in ((q.outputs[0], box[0], box[2]), (q.outputs[1], box[1], box[3])):
                for e0, e1 in ((a - soft, a + soft), (b + soft, b - soft)): r = n.new("ShaderNodeMapRange"); r.interpolation_type = "SMOOTHSTEP"; L(v, r.inputs[0]); r.inputs[1].default_value, r.inputs[2].default_value = min(e0, e1), max(e0, e1); r.inputs[3].default_value, r.inputs[4].default_value = (0, 1) if e0 < e1 else (1, 0); area = r.outputs[0] if area is None else m("MULTIPLY", area, r.outputs[0])
        s = n.new("ShaderNodeVectorMath"); s.operation = "SCALE"; s.inputs[0].default_value = rgb; L(area, s.inputs["Scale"])
        if self.lights is None:                                              # first light: 1 + it, between the picture and the emission
            self.lights = n.new("ShaderNodeVectorMath"); self.lights.operation = "ADD"; self.lights.inputs[0].default_value = (1, 1, 1); L(s.outputs[0], self.lights.inputs[1]); up = n.new("ShaderNodeVectorMath"); up.operation = "MAXIMUM"; L(self.lights.outputs[0], up.inputs[0]); up.inputs[1].default_value = (0, 0, 0); self.sum = up; mu = n.new("ShaderNodeVectorMath"); mu.operation = "MULTIPLY"; old = self.em.inputs[0].links[0].from_socket; L(old, mu.inputs[0]); L(up.outputs[0], mu.inputs[1]); L(mu.outputs[0], self.em.inputs[0])
        else: a = n.new("ShaderNodeVectorMath"); a.operation = "ADD"; L(self.lights.outputs[0], a.inputs[0]); L(s.outputs[0], a.inputs[1]); L(a.outputs[0], self.sum.inputs[0]); self.lights = a
        return s.inputs[0]

    def key(self, name, frames):
        """key("fade", {1: 0, 20: 1})"""
        s = self.val[name].outputs[0]
        for f, v in frames.items(): s.default_value = v; s.keyframe_insert("default_value", frame=f)


# ---------------------------------------------------------------- layers
def box_blur(a, r):
    for ax in (0, 1):
        k = np.cumsum(np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in (0, 1)], mode="edge"), ax); n = a.shape[ax]
        a = (np.take(k, np.arange(n) + 2 * r + 1, ax) - np.take(k, np.arange(n), ax)) / (2 * r + 1)
    return a


def inflate(alpha, r):
    """Pillow-shaped height map 0..1 from a mask: three blurs of growing size, zero outside."""
    m = (alpha > .4).astype(np.float32); h = sum(box_blur(box_blur(m, max(1, int(r * k))), max(1, int(r * k))) for k in (.25, .5, 1)) / 3
    return np.clip((h - .45) / .55, 0, 1) * m


def layer(name, path, box, depth, mat=None, cells=110, relief=0.0, push=None, head=(.5, .5), coll=None, parent=None, keep=.02, puff=.06, volume=0.0):
    """Relief mesh of a cut-out picture.

    box     = (u0, v0, u1, v1), where the cut-out sits in the reference picture (fractions). A list from key.py's JSON works with `box_of`.
    depth   = distance to the camera at which the layer matches the picture.
    relief  = how far the inflated shape comes towards the camera, in metres.
    push    = function(U, V) of picture fractions -> metres AWAY from the camera (skirt behind the head, wing tips...). Vertices slide
              along the camera rays, so the picture does not change at `depth` but real perspective appears when anything moves.
    volume  = 1 gives a lantern, a bowl, a bottle its real volume: every row of the drawing becomes half a circle as wide as it is. .5 = half as deep.
    head    = picture point used as the origin of the object: scale and rotation happen around it.
    """
    im = image(path); iw, ih = im.size; st = max(1, max(iw, ih) // 700); A = pixels(im, st)[..., 3]; hgt = inflate(A, int(max(A.shape) * puff)) if relief else None
    u0, v0, u1, v1 = box; nx = cells if iw >= ih else max(4, round(cells * iw / ih)); ny = max(4, round(nx * ih / iw))
    # a cell survives if any pixel in it (or just next to it) is visible
    gy = np.minimum((np.arange(A.shape[0]) * ny / A.shape[0]).astype(int), ny - 1); gx = np.minimum((np.arange(A.shape[1]) * nx / A.shape[1]).astype(int), nx - 1)
    cell = np.zeros((ny, nx), bool); np.logical_or.at(cell, (gy[:, None], gx[None]), A > keep)
    s, t = np.meshgrid(np.linspace(0, 1, nx + 1), np.linspace(0, 1, ny + 1)); U, V = u0 + s * (u1 - u0), v0 + t * (v1 - v0)
    D = np.full(U.shape, float(depth))
    if relief: D -= relief * hgt[np.minimum((t * A.shape[0]).astype(int), A.shape[0] - 1), np.minimum((s * A.shape[1]).astype(int), A.shape[1] - 1)]
    if volume:
        on = A > .5; rows = np.flatnonzero(on.any(1)); lo, hi = np.full(A.shape[0], .5), np.full(A.shape[0], .5); lo[rows], hi[rows] = on[rows].argmax(1) / A.shape[1], 1 - on[rows][:, ::-1].argmax(1) / A.shape[1]; y = t[:, 0] * A.shape[0]; near = np.clip(y.astype(int), rows[0], rows[-1]); wide = 5
        lo, hi = (np.array([np.median(q[max(rows[0], i - wide):min(rows[-1], i + wide) + 1]) for i in near]) for q in (lo, hi)); c, h = (lo + hi) / 2, np.maximum((hi - lo) / 2, 1e-3); D -= volume * np.sqrt(np.clip(1 - ((s - c[:, None]) / h[:, None]) ** 2, 0, 1)) * h[:, None] * (u1 - u0) * depth / S.f
    if push is not None: D += push(U, V)
    o = S.place(*head, depth); P = np.stack([(U - .5) * D / S.f, D, -(V - .5) * S.asp * D / S.f], -1) - np.array(o)
    used = np.zeros((ny + 1, nx + 1), bool); used[:-1, :-1] |= cell; used[1:, :-1] |= cell; used[:-1, 1:] |= cell; used[1:, 1:] |= cell
    idx = np.full(used.shape, -1); idx[used] = np.arange(used.sum()); r, c = np.nonzero(cell)
    F = np.stack([idx[r + 1, c], idx[r + 1, c + 1], idx[r, c + 1], idx[r, c]], 1)
    me = bpy.data.meshes.new(name); me.from_pydata(P[used].tolist(), [], F.tolist()); uv = me.uv_layers.new(name="uv")
    vi = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", vi); uv.data.foreach_set("uv", np.stack([s[used], 1 - t[used]], 1)[vi].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = bpy.data.objects.new(name, me); (coll or S.sc.collection).objects.link(ob); ob.parent = parent
    if parent is None: ob.location = o
    pic = np.stack([U[used], V[used]], 1); a = me.attributes.new("pic", "FLOAT2", "POINT"); a.data.foreach_set("vector", pic.astype(np.float32).ravel())
    if mat: me.materials.append(mat.m)
    ob["depth"] = float(depth); ob["head"] = list(head)
    return ob


def box_of(json_path):
    """Box of a cut-out in fractions of its source picture, from the JSON written by key.py."""
    d = json.load(open(json_path)); W, H = d["src"]; x0, y0, x1, y1 = d["box"]; return (x0 / W, y0 / H, x1 / W, y1 / H)


def pic(ob):
    a = ob.data.attributes["pic"]; v = np.empty(len(a.data) * 2, np.float32); a.data.foreach_get("vector", v); return v.reshape(-1, 2)


def co(ob):
    v = np.empty(len(ob.data.vertices) * 3, np.float32); ob.data.vertices.foreach_get("co", v); return v.reshape(-1, 3)


def attr(ob, name, values):
    a = ob.data.attributes.get(name) or ob.data.attributes.new(name, "FLOAT", "POINT"); a.data.foreach_set("value", np.asarray(values, np.float32)); return ob


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- morph between two drawings of the same character
def tps(src, dst, smooth=1e-4):
    """Thin plate spline through matching points. Returns f(points) -> points. smooth lets it miss a little instead of folding."""
    s, d = np.asarray(src, float), np.asarray(dst, float); n = len(s)
    K = lambda a, b: (lambda r2: .5 * r2 * np.log(np.maximum(r2, 1e-12)))(((a[:, None] - b[None]) ** 2).sum(-1))
    A = np.zeros((n + 3, n + 3)); A[:n, :n] = K(s, s) + smooth * np.eye(n); A[:n, n] = A[n, :n] = 1; A[:n, n + 1:] = s; A[n + 1:, :n] = s.T
    w = np.linalg.solve(A, np.vstack([d, np.zeros((3, 2))]))
    return lambda q: K(np.asarray(q, float), s) @ w[:n] + w[n] + np.asarray(q, float) @ w[n + 1:]


def similarity(src, dst):
    """Best move + turn + scale between matching points, as a function."""
    s, d = np.asarray(src, float), np.asarray(dst, float); a, b = s.mean(0), d.mean(0); p, q = (s - a) @ (1, 1j), (d - b) @ (1, 1j); k = (np.conj(p) @ q) / (np.conj(p) @ p)
    def f(x):
        z = ((np.asarray(x, float) - a) @ (1, 1j)) * k; return np.stack([z.real, z.imag], -1) + b
    return f


def morph_key(ob, name, src, dst, to_ob, reach=.16):
    """Shape key that bends `ob` (drawn in pose src) onto the layout of pose dst. src/dst: matching landmarks, picture fractions.
    `to_ob` is any layer of the other pose: its depth and origin put both poses in the same place. Further than `reach` (picture widths)
    from every landmark the bend fades into a plain move + scale, so hair tips and hems without a landmark keep their shape."""
    asp = np.array([1, S.asp]); a, b = np.asarray(src) * asp, np.asarray(dst) * asp; x = pic(ob) * asp
    far = np.sqrt(((x[:, None] - a[None]) ** 2).sum(-1).min(1)); w = np.exp(-(np.maximum(far - reach * .5, 0) / reach) ** 2)[:, None]; near = np.exp(-((x[:, None] - a[None]) ** 2).sum(-1) / (2 * reach ** 2)) + 1e-9
    plain = similarity(a, b)(x); local = plain + (near[..., None] * (b - similarity(a, b)(a))[None]).sum(1) / near.sum(1, keepdims=True); q = (tps(a, b)(x) * w + local * (1 - w)) / asp
    d, h = to_ob["depth"], to_ob["head"]; k = ob["depth"]; base = co(ob); o = S.place(*ob["head"], k)
    back = (base[:, 1] + o[1]) / k                                       # relative depth of every vertex is kept
    D = d * back; oo = S.place(*h, d)
    P = np.stack([(q[:, 0] - .5) * D / S.f, D, -(q[:, 1] - .5) * S.asp * D / S.f], -1) - np.array(oo)
    if not ob.data.shape_keys: ob.shape_key_add(name="Basis")
    sk = ob.shape_key_add(name=name); sk.data.foreach_set("co", P.astype(np.float32).ravel()); return sk


def key(target, path, frames, index=-1, interp=None):
    """key(ob, "location", {1: (0,0,0), 24: (1,0,0)})   key(shape_key, "value", {...})"""
    for f, v in frames.items():
        if index >= 0: getattr(target, path)[index] = v
        else: setattr(target, path, v)
        target.keyframe_insert(path, frame=f, index=index)
    if interp: set_interp(target, interp, path)


def curves(target):
    ad = getattr(target, "animation_data", None)
    if not ad or not ad.action: return []
    return [c for l in ad.action.layers for s in l.strips for b in s.channelbags for c in b.fcurves]


def set_interp(target, kind="LINEAR", path=None):
    for c in curves(target):
        if path and path not in c.data_path: continue
        for k in c.keyframe_points: k.interpolation = kind


# ---------------------------------------------------------------- motion of the video, point by point (flow.py)
class Motion:
    """Result of flow.py: several drawings of one character that follow the video and meet while they fade.

        mo = Motion("analisis/movimiento.npz")
        mo.bind(layer_object, "P22", root)          every layer of a drawing, once root (the empty that carries the character) has its keys
        mo.fade(mat, layer_object, "P22")           opacity and visibility
        mo.light(mat, "P22")                        brightness of the character in the video"""

    def __init__(self, path):
        z = np.load(path); self.names = [str(x) for x in z["names"]]; self.d = {n: {k: z[f"{n}_{k}"] for k in ("pos", "gx", "gy", "span", "in", "light", "cover")} for n in self.names}

    def on_grid(self, name, q, P):
        """values P[frame, row, column, channel] of the grid of a drawing, at the points q of that drawing"""
        d = self.d[name]; i = []
        for g, x in ((d["gx"], q[:, 0]), (d["gy"], q[:, 1])): t = (x - g[0]) / (g[1] - g[0]); k = np.clip(t.astype(int), 0, len(g) - 2); i += [k, (t - k)[None, :, None]]
        a, s, b, t = i; return (P[:, b, a] * (1 - s) + P[:, b, a + 1] * s) * (1 - t) + (P[:, b + 1, a] * (1 - s) + P[:, b + 1, a + 1] * s) * t

    def bind(self, ob, name, root, near=.07):
        """One shape key per frame. Every vertex stays on the camera ray of its point of the video, at the depth of root times its own relative
        depth, so relief and layer order are kept. While it fades in, the drawing is `near` closer to the camera, along the same rays."""
        d = self.d[name]; a, b = d["span"]; X = self.on_grid(name, pic(ob), d["pos"]); base = co(ob); back = (base[:, 1] + S.place(*ob["head"], ob["depth"])[1]) / ob["depth"]; now = S.sc.frame_current; rig = S.rig
        if not ob.data.shape_keys: ob.shape_key_add(name="Basis")
        for i, f in enumerate(range(a, b + 1)):
            S.sc.frame_set(f + 1); M = np.array(root.matrix_world.inverted() @ rig.matrix_world); D = float((rig.matrix_world.inverted() @ root.matrix_world.translation).y)
            z = D * back * (1 - near * (1 - float(ramp(np.array(float(f)), d["in"][1], d["in"][1] + 8))) * (d["in"][0] >= 0)); P = np.stack([(X[i, :, 0] - .5) * z / S.f, z, -(X[i, :, 1] - .5) * S.asp * z / S.f], -1)
            k = ob.shape_key_add(name=f"v{f:03d}"); k.data.foreach_set("co", (P @ M[:3, :3].T + M[:3, 3]).astype(np.float32).ravel())
            for g, v in ((f - 1, 0), (f, 1), (f + 1, 0)):
                if a <= g <= b: k.value = v; k.keyframe_insert("value", frame=g + 1)
        set_interp(ob.data.shape_keys, "LINEAR"); S.sc.frame_set(now)

    def light(self, mat, name, amount=1.0):
        a = int(self.d[name]["span"][0]); mat.key("gain", {a + i + 1: 1 + amount * (float(q) - 1) for i, q in enumerate(self.d[name]["light"]) if i % 3 == 0})

    def fade(self, mat, ob, name, part=None):
        """Fades in over the drawing before it. That one stays opaque where it is covered, so the background never shows through, and what is
        left uncovered (a lock of hair, a corner of the skirt) goes away little by little during the whole fade.
        A drawing made of several layers cannot fade in as such: half transparent, each layer shows what it should hide. Give the whole
        cut-out as part="whole", a little in front of its layers (push about -.1 of the depth): it fades in, and once it is opaque it
        dissolves into the layers, part="layers"."""
        i = self.names.index(name); s, e = self.d[name]["in"]; last = i + 1 == len(self.names); s2, e2 = (0, 0) if last else self.d[self.names[i + 1]]["in"]; k = {}
        if s >= 0 and part != "layers": k |= {int(s) + 1: 0, int(e) + 1: 1}
        if not last: k |= {int(e2) + 1: 1, int(e2) + 3: 0}; mat.key("fringe", {int(s2) + 1: 1, int(e2) + 1: 0}); attr(ob, "cover", np.clip(self.on_grid(name, pic(ob), self.d[name]["cover"][None, ..., None])[0, :, 0], 0, 1))
        if part == "whole": k |= {int(e) + 3: 1, int(e) + 11: 0}
        if k: mat.key("fade", k)
        on, off = (int(s) + 1 if s >= 0 else 1), (10 ** 6 if last else int(e2) + 3); on, off = (on, int(e) + 12) if part == "whole" else (int(e) + 2, off) if part == "layers" else (on, off)
        for path in ("hide_render", "hide_viewport"): key(ob, path, {f: v for f, v in ((1, on > 1), (on, False), (off, True)) if f < 10 ** 6})


# ---------------------------------------------------------------- what the video does around the character (signals.py)
class Signals:
    """Measures of signals.py, to move and light the scene like the H3 video.

        sg = Signals("analisis/senales.json")
        sg.swing(hook, "farol")                     an empty at the hook turns like the thing in the video; .angles("farol") gives the degrees
        sg.light(mbg, "neon", box=(...))            the painting brightens and darkens there, in the measured colour
        sg.light(lamp, "farol")                     a set25.Lamp, or any material with a "gain"
        sg.camera()                                 the camera of the shot, on S.rig"""

    def __init__(self, path, first=1): self.d = json.load(open(path)); self.first = first; self.n = self.d["frames"]

    def get(self, kind, name):
        if name not in self.d.get(kind, {}): raise SystemExit(f"nothing called '{name}' was measured as {kind}; there is {', '.join(self.d.get(kind, {})) or 'nothing'}")
        return self.d[kind][name]

    def angles(self, name, amount=1.0, center=None):
        """degrees per frame; center = the angle around which it swings, to straighten a drawing that the video tilts"""
        q = self.get("swing", name); a = np.array(q["angle"]); return a * amount if center is None else (a - q["center"]) * amount + center

    def swing(self, ob, name, amount=1.0, center=None, axis=1):
        for i, a in enumerate(self.angles(name, amount, center)): ob.rotation_euler[axis] = -math.radians(a); ob.keyframe_insert("rotation_euler", index=axis, frame=self.first + i)

    def light(self, what, name, amount=1.0, box=None, soft=None, ob=None, radius=.8, power=1.0):
        """what = a Mat of a picture where that light is painted (with box, the area measured if it is left out, or ob and radius), a set25.Lamp or a material with "gain".
        amount = how much of the change is applied; power > 1 exaggerates it, for a neon whose strokes change more than the average of its box."""
        q = self.get("light", name); rgb = np.maximum(np.array(q["rgb"]), 0) ** power; g = np.maximum(np.array(q["gain"]), 0) ** power
        if isinstance(what, Mat):
            if what.behind: self.light(what.behind, name, amount, box, soft, ob, radius, power)      # and on the copy that closes the gaps
            b = box or q["box"]; s = what.light(ob=ob, radius=radius, box=None if ob is not None else b, soft=soft if soft is not None else .2 * min(b[2] - b[0], b[3] - b[1]))
            for i, c in enumerate(rgb): s.default_value = tuple(amount * (c - 1)); s.keyframe_insert("default_value", frame=self.first + i)
            return s
        v = {self.first + i: float(1 + amount * (x - 1)) for i, x in enumerate(g)}
        if hasattr(what, "ob"): what.key(v)
        else: base = what.val["gain"].outputs[0].default_value; what.key("gain", {f: base * x for f, x in v.items()})

    def air(self, looks, name, what="density"):
        """the materials of set25.steam get thicker and thinner as in the video"""
        q = np.array(self.get("flow", name)["amount"]); q = np.clip(q / max(np.percentile(q, 85), 1e-6), 0, 1.3)
        for m in looks if isinstance(looks, (list, tuple)) else [looks]: b = m.val[what].outputs[0].default_value; m.key(what, {self.first + i: float(b * q[i]) for i in range(0, self.n, 3)})

    def rise(self, name, depth):
        """metres per second at which steam climbs, at that distance"""
        return abs(self.get("flow", name)["v"]) * S.asp * depth / S.f

    def camera(self, focus=None, lens=False, amount=1.0):
        """H3 often fakes a push-in: the picture grows like with a zoom, and near and far grow alike. Here the camera really travels: what is at `focus` metres
        (by default the usual depth of the plate) keeps the size of the video, and the rest gets true perspective. lens=True copies the zoom as it is;
        only for shots without a character, because kit25 places the character with a fixed lens."""
        q = self.d.get("camera")
        if not q: raise SystemExit('the camera was not measured: add "camera": {"glb": "capas/fondo.glb"} to the list of signals.py')
        z = 1 + amount * (np.array(q["zoom"]) - 1); loc, rot = amount * np.array(q["loc"]), amount * np.radians(q["rot"]); d = focus or q["depth"]; c = S.cam.data; rig = S.rig; rig.rotation_mode = "QUATERNION"; base = c.lens; was = None
        for i in range(self.n):
            v = Vector(rot[i]); r = Matrix.Rotation(v.length, 3, v.normalized()) if v.length > 1e-9 else Matrix.Identity(3); p = Vector(loc[i]) + (Vector() if lens else r @ Vector((0, d * (1 - 1 / z[i]), 0))); e = r.to_quaternion()
            if was and was.dot(e) < 0: e.negate()
            rig.location, rig.rotation_quaternion, was = p, e, e; rig.keyframe_insert("location", frame=self.first + i); rig.keyframe_insert("rotation_quaternion", frame=self.first + i)
            if lens: c.lens = base * z[i]; c.keyframe_insert("lens", frame=self.first + i)
        return z


# ---------------------------------------------------------------- wind: travelling wave, stronger towards the loose end
def wind(ob, weight, phase, amp=(.02, 0, .01), freq=.8, waves=1.5, stream=(0, 0, 0), name="Viento", seed=0.0):
    """Geometry nodes modifier. weight 0 (attached) .. 1 (loose tip), phase 0..1 along the strand, both one value per vertex.
    amp = swing in metres on x, y, z. stream = constant drift of the loose end. Inputs that can be keyed: Fuerza, Arrastre."""
    attr(ob, "w_" + name, weight); attr(ob, "ph_" + name, phase)
    g = bpy.data.node_groups.get("Viento25") or _wind_group(); m = ob.modifiers.new(name, "NODES"); m.node_group = g
    ids = {i.name: i.identifier for i in g.interface.items_tree if i.item_type == "SOCKET" and i.in_out == "INPUT"}
    for k, v in dict(Peso="w_" + name, Fase="ph_" + name, Amplitud=amp, Frecuencia=freq, Ondas=waves, Flujo=stream, Semilla=seed, Fuerza=1.0, Arrastre=0.0).items(): set_input(m, ids[k], v)
    return m


def set_input(mod, ident, v, frame=None):
    """Value of a geometry nodes input. Blender 5.3 moved them from mod["Socket_1"] to mod.properties.inputs.Socket_1.value."""
    if getattr(mod, "properties", None) is not None and hasattr(mod.properties, "inputs"):
        s = getattr(mod.properties.inputs, ident); s.value = v
        if frame is not None: s.keyframe_insert("value", frame=frame)
    else:
        mod[ident] = v
        if frame is not None: mod.id_data.keyframe_insert(f'modifiers["{mod.name}"]["{ident}"]', frame=frame)


def wind_key(mod, name, frames):
    """wind_key(modifier, "Fuerza", {1: 1, 20: 3})"""
    ident = next(i.identifier for i in mod.node_group.interface.items_tree if i.item_type == "SOCKET" and i.in_out == "INPUT" and i.name == name)
    for f, v in frames.items(): set_input(mod, ident, float(v), f)


def _wind_group():
    g = bpy.data.node_groups.new("Viento25", "GeometryNodeTree"); I = g.interface; n = g.nodes; L = g.links.new
    I.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    for a, t in (("Peso", "String"), ("Fase", "String"), ("Amplitud", "Vector"), ("Frecuencia", "Float"), ("Ondas", "Float"), ("Flujo", "Vector"), ("Semilla", "Float"), ("Fuerza", "Float"), ("Arrastre", "Float")):
        I.new_socket(a, in_out="INPUT", socket_type="NodeSocket" + t)
    I.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry"); i = n.new("NodeGroupInput"); o = n.new("NodeGroupOutput"); P = i.outputs
    def named(sock):
        x = n.new("GeometryNodeInputNamedAttribute"); x.data_type = "FLOAT"; L(sock, x.inputs["Name"]); return x.outputs[0]
    def m(op, a, b=0.0):
        x = n.new("ShaderNodeMath"); x.operation = op
        for k, q in enumerate((a, b)):
            if isinstance(q, (int, float)): x.inputs[k].default_value = q
            else: L(q, x.inputs[k])
        return x.outputs[0]
    def scale(v, f):
        x = n.new("ShaderNodeVectorMath"); x.operation = "SCALE"; L(v, x.inputs[0]); L(f, x.inputs["Scale"]); return x.outputs[0]
    w, ph = named(P["Peso"]), named(P["Fase"]); t = n.new("GeometryNodeInputSceneTime").outputs["Seconds"]
    arg = m("SUBTRACT", m("ADD", m("MULTIPLY", t, P["Frecuencia"]), P["Semilla"]), m("MULTIPLY", ph, P["Ondas"])); a = m("MULTIPLY", arg, math.tau)
    comp = n.new("ShaderNodeCombineXYZ")                                 # each axis with its own rhythm: never looks like one sine
    L(m("ADD", m("SINE", a), m("MULTIPLY", m("SINE", m("MULTIPLY", a, 1.73)), .35)), comp.inputs[0]); L(m("SINE", m("ADD", m("MULTIPLY", a, .81), 1.1)), comp.inputs[1])
    L(m("ADD", m("SINE", m("ADD", a, 1.7)), m("MULTIPLY", m("SINE", m("MULTIPLY", a, 2.1)), .25)), comp.inputs[2])
    mul = n.new("ShaderNodeVectorMath"); mul.operation = "MULTIPLY"; L(comp.outputs[0], mul.inputs[0]); L(P["Amplitud"], mul.inputs[1])
    wave = scale(scale(mul.outputs[0], w), P["Fuerza"]); drift = scale(scale(P["Flujo"], m("POWER", w, 1.6)), P["Arrastre"])
    add = n.new("ShaderNodeVectorMath"); L(wave, add.inputs[0]); L(drift, add.inputs[1])
    sp = n.new("GeometryNodeSetPosition"); L(P["Geometry"], sp.inputs["Geometry"]); L(add.outputs[0], sp.inputs["Offset"]); L(sp.outputs[0], o.inputs[0])
    return g


# ---------------------------------------------------------------- bones for wings, limbs, ribbons
def chain(ob, name, points, blend=.35, coll=None, depth_push=None):
    """Bone chain through picture points (u, v) with smooth weights measured along the chain. Returns the armature.
    Bones are called name.0, name.1... Each one turns around its own start; local Z looks at the camera, so rotating on Z is a turn in
    the picture plane and rotating on X/Y brings the tip towards the viewer."""
    d, h = ob["depth"], ob["head"]; o = S.place(*h, d); P = [S.place(u, v, d + (depth_push(u, v) if depth_push else 0)) - o for u, v in points]
    arm = bpy.data.armatures.new(name); a = bpy.data.objects.new(name, arm); (coll or S.sc.collection).objects.link(a); a.parent = ob.parent; a.location = ob.location; a.show_in_front = True
    vl = bpy.context.view_layer; vl.objects.active = a; bpy.ops.object.mode_set(mode="EDIT"); prev = None
    for i in range(len(P) - 1):
        b = arm.edit_bones.new(f"{name}.{i}"); b.head, b.tail = P[i], P[i + 1]; b.parent = prev; b.use_connect = prev is not None; b.align_roll(Vector((0, -1, 0))); prev = b
    bpy.ops.object.mode_set(mode="OBJECT"); q = pic(ob) * np.array([1, S.asp]); K = np.array(points) * np.array([1, S.asp])
    seg = np.diff(K, axis=0); ln = np.linalg.norm(seg, axis=1); cum = np.r_[0, np.cumsum(ln)]; best = np.full(len(q), 1e9); pos = np.zeros(len(q))
    for i in range(len(seg)):                                            # nearest point of the chain -> distance travelled along it
        lo = -np.inf if i == 0 else 0; t = np.clip(((q - K[i]) @ seg[i]) / ln[i] ** 2, max(lo, -.0), 1); dist = np.linalg.norm(q - K[i] - t[:, None] * seg[i], axis=1); b = dist < best; best[b] = dist[b]; pos[b] = cum[i] + t[b] * ln[i]
    W = np.ones((len(q), len(seg)))
    for i in range(1, len(seg)):
        r = blend * min(ln[i - 1], ln[i]); s = ramp(pos, cum[i] - r, cum[i] + r); W[:, i] = s
    W = np.stack([W[:, i] * (1 - W[:, i + 1] if i + 1 < len(seg) else 1) for i in range(len(seg))], 1); W /= W.sum(1, keepdims=True)
    for i in range(len(seg)):
        vg = ob.vertex_groups.new(name=f"{name}.{i}")
        for k in np.flatnonzero(W[:, i] > .002): vg.add([int(k)], float(W[k, i]), "REPLACE")
    m = ob.modifiers.new("Huesos", "ARMATURE"); m.object = a
    for b in a.pose.bones: b.rotation_mode = "XYZ"
    return a


def pose(arm, bone, frames, axis=2):
    """pose(wing, 0, {1: 0, 12: -40}) degrees around local axis (2 = in the picture plane, 0 and 1 = in depth)"""
    b = arm.pose.bones[f"{arm.name}.{bone}"]
    for f, deg in frames.items(): b.rotation_euler[axis] = math.radians(deg); b.keyframe_insert("rotation_euler", frame=f, index=axis)



def aim(arm, frame, wanted, side=1):
    """Keys a whole chain from ABSOLUTE directions, one (angle, toward, twist) in degrees per bone, whatever the bones before it do:
    angle  = above the horizontal, measured outwards;  side = 1 if the limb grows to the right of the picture, -1 to the left
    toward = how much it points at the camera (90 = straight into the lens)
    twist  = turn around its own length: 0 shows the drawing flat, 90 shows it edge-on, trailing edge going away from the camera"""
    prev = None
    for i, (a, b, t) in enumerate(wanted):
        pb = arm.pose.bones[f"{arm.name}.{i}"]; rest = pb.bone.matrix_local.to_3x3(); a, b, t = (math.radians(float(q)) for q in (a, b, t))
        y = Vector((side * math.cos(a) * math.cos(b), -math.sin(b), math.sin(a) * math.cos(b))); z = Vector((0, -1, 0)); z = z - y * z.dot(y)
        z = z.normalized() if z.length > 1e-4 else Vector((0, 0, 1)); m = Matrix((y.cross(z), y, z)).transposed() @ Matrix.Rotation(side * t, 3, "Y")
        base = prev[0] @ prev[1].inverted() @ rest if prev else rest; q = (base.inverted() @ m).to_quaternion(); prev = (m, rest)
        if pb.rotation_mode != "QUATERNION": pb.rotation_mode = "QUATERNION"
        elif q.dot(pb.rotation_quaternion) < 0: q.negate()
        pb.rotation_quaternion = q; pb.keyframe_insert("rotation_quaternion", frame=frame)


def fold_key(ob, name, points, amount=.55):
    """Shape key that closes a fan (hand feathers, fingers, a tail) against the line points[0] -> points[-1]: 0 = as drawn, 1 = folded."""
    asp = np.array([1, S.asp]); a, b = np.array(points[0]) * asp, np.array(points[-1]) * asp; x = pic(ob) * asp; n = np.linalg.norm(b - a); t = (b - a) / n; al = (x - a) @ t; side = (x - a) - al[:, None] * t
    w = ramp(al / n, -.12, .45); q = (x - side * (amount * w)[:, None]) / asp; P = co(ob); o = np.array(S.place(*ob["head"], ob["depth"])); D = P[:, 1] + o[1]
    if not ob.data.shape_keys: ob.shape_key_add(name="Basis")
    sk = ob.shape_key_add(name=name); sk.data.foreach_set("co", (np.stack([(q[:, 0] - .5) * D / S.f, D, -(q[:, 1] - .5) * S.asp * D / S.f], -1) - o).astype(np.float32).ravel()); return sk

# ---------------------------------------------------------------- background, floor mirror
def _pic(me, uv): a = me.attributes.get("pic") or me.attributes.new("pic", "FLOAT2", "POINT"); a.data.foreach_set("vector", np.asarray(uv, np.float32).ravel())


def _rims(ob, uv, P, mat, coll):
    """The mesh is cut along every depth jump, and the cut takes the outline of what is in front: the rim of a bowl would look dotted. These small faces give it back, at the depth of the nearest side."""
    q = np.array([v for f in ob.data.polygons for v in f.vertices[:3]]).reshape(-1, 3); t = uv[q]; e = np.linalg.norm((t[:, 1] - t[:, 0]) * (1, S.asp), axis=1); n = int(np.clip(.8 / np.median(e), 200, 900)); h = round(n * S.asp); full = np.zeros((h, n), bool)
    for a in np.linspace(0, 1, 5):
        for b in np.linspace(0, 1 - a, 5): c = t[:, 0] * a + t[:, 1] * b + t[:, 2] * (1 - a - b); full[np.clip((c[:, 1] * h).astype(int), 0, h - 1), np.clip((c[:, 0] * n).astype(int), 0, n - 1)] = True
    D = np.full((h, n), np.inf); np.minimum.at(D, (np.clip((uv[:, 1] * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * n).astype(int), 0, n - 1)), P[:, 1])
    for _ in range(2): E = np.pad(D, 1, constant_values=np.inf); D = np.min([E[1 + j:h + 1 + j, 1 + i:n + 1 + i] for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)
    y, x = np.nonzero((box_blur((~full).astype(np.float32), 1) > .01) & np.isfinite(D)); d = D[y, x] * 1.0005; g = .06
    V = np.stack([np.stack([(x + i) / n, (y + j) / h], 1) for i, j in ((-g, 1 + g), (1 + g, 1 + g), (1 + g, -g), (-g, -g))], 1); d = d[:, None].repeat(4, 1); Q = np.stack([(V[..., 0] - .5) * d / S.f, d, -(V[..., 1] - .5) * S.asp * d / S.f], -1).reshape(-1, 3)
    me = bpy.data.meshes.new("FondoBordes"); me.from_pydata(Q.tolist(), [], np.arange(len(Q)).reshape(-1, 4).tolist()); l = me.uv_layers.new(name="uv"); l.data.foreach_set("uv", (V.reshape(-1, 2) * (1, -1) + (0, 1)).astype(np.float32).ravel())
    me.materials.append(mat.m); _pic(me, V.reshape(-1, 2)); o = bpy.data.objects.new("FondoBordes", me); (coll or S.sc.collection).objects.link(o); return o


def _behind(uv, P, plate, behind, reach=.03, n=420):
    """The picture for the closed copy: at the far side of a cut there can be the background, and then `behind` is right; or another of the things in front (the table under a bowl), and then the plate is."""
    A, B = pixels(image(plate)), pixels(image(behind)); H, W = A.shape[:2]
    if abs(B.shape[0] / B.shape[1] / (H / W) - 1) > .02: raise SystemExit(f"{behind} is {B.shape[1]}x{B.shape[0]} and the plate {W}x{H}: they need the same framing")
    B = B[np.linspace(0, B.shape[0] - 1, H).round().astype(int)][:, np.linspace(0, B.shape[1] - 1, W).round().astype(int)]; h = round(n * S.asp); iy, ix = np.linspace(0, H - 1, h).astype(int), np.linspace(0, W - 1, n).astype(int)
    most = lambda m, r, q: box_blur(m.astype(np.float32), r) > q; new = most(most(box_blur(np.abs(A - B)[..., :3].max(-1), max(1, W // 400))[iy][:, ix] > .05, 4, .5), 4, .98)      # what was taken away, without its edge
    D = np.zeros((h, n)); np.maximum.at(D, (np.clip((uv[:, 1] * h).astype(int), 0, h - 1), np.clip((uv[:, 0] * n).astype(int), 0, n - 1)), P[:, 1])
    if not (new & (D > 0)).any(): raise SystemExit(f"{behind} is the same picture as the plate: nothing was taken away in it")
    limit = np.percentile(D[new & (D > 0)], 97) * 1.04                   # as far as the things in front go
    for _ in range(round(reach * n)): E = np.pad(D, 1, mode="edge"); D = np.max([E[1 + j:h + 1 + j, 1 + i:n + 1 + i] for i, j in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1))], 0)      # how far is the furthest thing around
    k = box_blur((D < limit).astype(np.float32), 1)[np.linspace(0, h - 1, H).round().astype(int)][:, np.linspace(0, n - 1, W).round().astype(int)][..., None]; C = A * k + B * (1 - k); C[..., 3] = 1
    path = os.path.join(bpy.app.tempdir, os.path.splitext(os.path.basename(behind))[0] + "_cierre.png"); im = bpy.data.images.new("cierre", W, H, alpha=False); im.pixels.foreach_set(C[::-1].astype(np.float32).ravel()); im.filepath_raw = path; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im); return path


def background(glb, plate, coll=None, glow=.35, closed=1.012, behind=None):
    """Geometry from geometry.py with the plate projected from the camera. Returns (object, material). A second copy slightly further away,
    with its depth jumps bridged, closes the gaps that open behind the edges when the camera moves. behind = the same plate without the things in front
    (a table, a post): that copy shows it, instead of repeating their edge. Worth drawing it when the camera travels more than a tenth of the distance to them."""
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=os.path.abspath(glb)); new = [o for o in bpy.data.objects if o not in before]
    ob = next(o for o in new if o.type == "MESH"); M = ob.matrix_world.copy(); ob.parent = None; ob.data.transform(M); ob.matrix_world = Matrix(); ob.name = "Fondo"
    for o in new:
        if o is not ob: bpy.data.objects.remove(o)
    for c in list(ob.users_collection): c.objects.unlink(ob)
    (coll or S.sc.collection).objects.link(ob); P = co(ob); UV = picture_uv(P); vi = np.empty(len(ob.data.loops), int); ob.data.loops.foreach_get("vertex_index", vi)
    ob.data.uv_layers[0].data.foreach_set("uv", np.stack([UV[:, 0], 1 - UV[:, 1]], 1)[vi].astype(np.float32).ravel())
    m = Mat("Fondo", plate, glow=glow); opaque(m); ob.data.materials.clear(); ob.data.materials.append(m.m); _pic(ob.data, UV)
    if closed:                                                           # low resolution depth map without holes: the furthest point of every cell
        nx, ny = 96, round(96 * S.asp); ix, iy = np.clip((UV[:, 0] * nx).astype(int), 0, nx - 1), np.clip((UV[:, 1] * ny).astype(int), 0, ny - 1); D = np.zeros((ny, nx)); np.maximum.at(D, (iy, ix), P[:, 1])
        for _ in range(4): D = np.where(D > 0, D, np.max([np.roll(D, s, a) for s, a in ((1, 0), (-1, 0), (1, 1), (-1, 1))], 0))
        E = np.pad(D, 1, mode="edge"); D = np.max([E[1 + j:ny + 1 + j, 1 + i:nx + 1 + i] for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)      # the furthest around: never in front of the plate, not even on steep surfaces
        m_ = .06; us, vs = np.linspace(-m_, 1 + m_, nx), np.linspace(-m_, 1 + m_, ny); U, V = np.meshgrid(us, vs); D = D[np.clip((vs * ny).astype(int), 0, ny - 1)][:, np.clip((us * nx).astype(int), 0, nx - 1)] * closed
        Q = np.stack([(U - .5) * D / S.f, D, -(V - .5) * S.asp * D / S.f], -1).reshape(-1, 3); i = np.arange(nx * ny).reshape(ny, nx); F = np.stack([i[1:, :-1], i[1:, 1:], i[:-1, 1:], i[:-1, :-1]], -1).reshape(-1, 4)
        me = bpy.data.meshes.new("FondoCierre"); me.from_pydata(Q.tolist(), [], F.tolist()); uv = me.uv_layers.new(name="uv"); vi = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", vi)
        uv.data.foreach_set("uv", np.stack([U.ravel(), 1 - V.ravel()], 1)[vi].astype(np.float32).ravel()); c = bpy.data.objects.new("FondoCierre", me); (coll or S.sc.collection).objects.link(c); me.materials.append(m.m)
        if behind: m.behind = Mat("FondoDetras", _behind(UV, P, plate, behind), glow=glow); opaque(m.behind); me.materials[0] = m.behind.m; _rims(ob, UV, P, m, coll)
        _pic(me, np.stack([U.ravel(), V.ravel()], 1))
    return ob, m


def picture_uv(P):
    """3D points -> picture fractions (u, v down) as seen from the original camera."""
    P = np.asarray(P); return np.stack([P[:, 0] * S.f / P[:, 1] + .5, -P[:, 2] * S.f / P[:, 1] / S.asp + .5], 1)


def opaque(mat):
    """Drops the transparency of a Mat."""
    mat.t.links.new(mat.em.outputs[0], next(n for n in mat.t.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])


def split(ob, name, mask):
    """Moves the faces whose vertices are all in mask to a new object that shares the data layout."""
    import bmesh
    new = ob.copy(); new.data = ob.data.copy(); new.name = name; [c.objects.link(new) for c in ob.users_collection]
    for o, keep in ((ob, False), (new, True)):
        bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
        kill = [f for f in bm.faces if all(mask[v.index] for v in f.verts) != keep]; bmesh.ops.delete(bm, geom=kill, context="FACES"); bm.to_mesh(o.data); bm.free()
    return new


def mirror_floor(room, mask, plate, point, normal, actors, strength=.6, cells=140):
    """Wet floor: the collection `actors` hangs mirrored under it and darkens and colours the painting instead of covering it.
    room = object from background(), mask = which of its vertices are floor, point and normal = its plane (plane_fit). The painted floor
    becomes a flat sheet, a little larger than the mask so that no gap shows, that lets the mirrored cast through multiplied by the plate."""
    n_ = np.array(normal, float); p_ = np.array(point, float); old = split(room, "Suelo", mask); q = picture_uv(co(old)); faces = np.array([v for f in old.data.polygons for v in f.vertices[:3]]).reshape(-1, 3); q = q[faces].mean(1); bpy.data.objects.remove(old)
    nx, ny = cells, round(cells * S.asp); on = np.zeros((ny, nx), bool); on[np.clip((q[:, 1] * ny).astype(int), 0, ny - 1), np.clip((q[:, 0] * nx).astype(int), 0, nx - 1)] = True
    def grow(a): z = np.pad(a, 1, mode="edge"); return z[1:-1, 1:-1] | z[:-2, 1:-1] | z[2:, 1:-1] | z[1:-1, :-2] | z[1:-1, 2:]
    for _ in range(3): on = grow(on)
    core = on; m_ = 4; big = np.pad(on, m_, mode="edge")                      # and past the edges of the picture, for when the camera moves
    U, V = np.meshgrid((np.arange(nx + 2 * m_ + 1) - m_) / nx, (np.arange(ny + 2 * m_ + 1) - m_) / ny); ray = np.stack([(U - .5) / S.f, np.ones_like(U), -(V - .5) * S.asp / S.f], -1); den = ray @ n_; d = (p_ @ n_) / np.where(np.abs(den) < 1e-6, 1e-6, den); good = (d > 0) & (d < 60)
    P = ray * d[..., None]; idx = np.arange(U.size).reshape(U.shape); r, c = np.nonzero(big & good[:-1, :-1] & good[1:, :-1] & good[:-1, 1:] & good[1:, 1:]); F = np.stack([idx[r + 1, c], idx[r + 1, c + 1], idx[r, c + 1], idx[r, c]], 1); use, F = np.unique(F, return_inverse=True); F = F.reshape(-1, 4)
    me = bpy.data.meshes.new("Suelo"); me.from_pydata(P.reshape(-1, 3)[use].tolist(), [], F.tolist()); uv = me.uv_layers.new(name="uv"); vi = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", vi); uv.data.foreach_set("uv", np.stack([U.ravel(), 1 - V.ravel()], 1)[use][vi].astype(np.float32).ravel())
    floor = bpy.data.objects.new("Suelo", me); [k.objects.link(floor) for k in room.users_collection]; back = bpy.data.objects.get("FondoCierre")
    if back:                                                                 # the copy that closes the gaps lies right under the floor: open it there
        X = co(back); w = picture_uv(X); low = ((X - p_) @ n_) < .02 * X[:, 1]; inside = core[np.clip((w[:, 1] * ny).astype(int), 0, ny - 1), np.clip((w[:, 0] * nx).astype(int), 0, nx - 1)]; bpy.data.objects.remove(split(back, "x", low & inside))
    m, t, out = _new_mat("Suelo"); m.surface_render_method = "BLENDED"; n = t.nodes; L = t.links.new
    x = n.new("ShaderNodeTexImage"); x.image = image(plate); x.extension = "EXTEND"; e = n.new("ShaderNodeEmission"); tr = n.new("ShaderNodeBsdfTransparent"); mx = n.new("ShaderNodeMixShader")
    L(x.outputs[0], e.inputs[0]); L(x.outputs[0], tr.inputs[0]); mx.inputs[0].default_value = strength; mx.name = "Reflejo"; L(e.outputs[0], mx.inputs[1]); L(tr.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0]); me.materials.append(m)
    i = bpy.data.objects.new("Reflejo", None); i.instance_type = "COLLECTION"; i.instance_collection = actors; S.sc.collection.objects.link(i); i.matrix_world = mirror_matrix(point, normal)
    w, t, out = _new_mat("Blanco"); e = t.nodes.new("ShaderNodeEmission"); t.links.new(e.outputs[0], out.inputs[0])
    me = bpy.data.meshes.new("BajoSuelo"); me.from_pydata([(-90, -90, 0), (90, -90, 0), (90, 90, 0), (-90, 90, 0)], [], [(0, 1, 2, 3)]); s = bpy.data.objects.new("BajoSuelo", me); me.materials.append(w); S.sc.collection.objects.link(s)
    s.rotation_mode = "QUATERNION"; s.rotation_quaternion = Vector(normal).to_track_quat("Z", "Y"); s.location = Vector(point) - Vector(normal) * 12; return floor


def plane_fit(P, rounds=60, tol=.03, seed=0):
    """Robust plane through points: returns (point, unit normal)."""
    r = np.random.default_rng(seed); best = (0, None); dist = np.median(np.linalg.norm(P, axis=1))
    for _ in range(rounds):
        a, b, c = P[r.choice(len(P), 3, replace=False)]; n = np.cross(b - a, c - a); l = np.linalg.norm(n)
        if l < 1e-9: continue
        ok = np.abs((P - a) @ (n / l)) < tol * dist
        if ok.sum() > best[0]: best = (ok.sum(), ok)
    Q = P[best[1]]; m = Q.mean(0); n = np.linalg.svd(Q - m, full_matrices=False)[2][2]; return m, n * (1 if n[2] > 0 else -1)


def mirror_matrix(point, normal):
    n = Vector(normal).normalized(); R = Matrix(((1 - 2 * n.x * n.x, -2 * n.x * n.y, -2 * n.x * n.z, 0), (-2 * n.x * n.y, 1 - 2 * n.y * n.y, -2 * n.y * n.z, 0), (-2 * n.x * n.z, -2 * n.y * n.z, 1 - 2 * n.z * n.z, 0), (0, 0, 0, 1)))
    p = Vector(point); return Matrix.Translation(p) @ R @ Matrix.Translation(-p)


# ---------------------------------------------------------------- following the video
def follow(ob, u, v, size, real, first=1, smooth=0):
    """Puts `ob` where the video shows it: u, v = position of its origin per frame, size = its height per frame (fractions of the picture
    height), real = height in metres at scale 1. Depth comes out of the size, so perspective is right. Returns the depth per frame."""
    d = real * S.f / (np.asarray(size) * S.asp)
    for i, (a, b, c) in enumerate(zip(u, v, d)): ob.location = S.place(a, b, c); ob.keyframe_insert("location", frame=first + i)
    set_interp(ob, "LINEAR", "location"); return d


# ---------------------------------------------------------------- finish: glow, vignette, lens
def finish(glow=.35, threshold=.75, vignette=.45, dispersion=.008, grain=0.0, samples=32, motion_blur=.35, dof=None, halation=0.0):
    """glow = light that spills from what is bright; halation = the thin red edge that film gives to strong lights (.1 to .3); grain = film grain that changes in
    every frame (.03 is seen without disturbing); vignette, dispersion = lens; dof = aperture, with S.cam.data.dof.focus_distance keyed by the scene."""
    sc = S.sc; e = sc.eevee; e.taa_render_samples = samples; e.use_raytracing = False; sc.render.use_motion_blur = motion_blur > 0; sc.render.motion_blur_shutter = max(motion_blur, .01)
    g = bpy.data.node_groups.new("Acabado", "CompositorNodeTree"); sc.compositing_node_group = g; sc.render.use_compositing = True; g.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    n = g.nodes; L = g.links.new; x = n.new("CompositorNodeRLayers").outputs["Image"]; out = n.new("NodeGroupOutput")
    def put(node, **kw):
        for k, v in kw.items(): node.inputs[k].default_value = v
        return node
    if glow: b = put(n.new("CompositorNodeGlare"), Type="Bloom", Quality="High", Threshold=threshold, Strength=glow, Size=.6); b.name = "Resplandor"; L(x, b.inputs["Image"]); x = b.outputs["Image"]
    if halation: b = put(n.new("CompositorNodeGlare"), Type="Bloom", Quality="High", Threshold=max(threshold, .8), Strength=halation, Size=.22, Tint=(1.0, .22, .06, 1.0), Saturation=1.0); b.name = "Halacion"; L(x, b.inputs["Image"]); x = b.outputs["Image"]
    if dispersion: b = put(n.new("CompositorNodeLensdist"), Dispersion=dispersion, Fit=True); b.name = "Lente"; L(x, b.inputs["Image"]); x = b.outputs["Image"]
    if vignette:
        k = put(n.new("CompositorNodeEllipseMask"), Size=(1.0, 1.0)); bl = put(n.new("CompositorNodeBlur"), Size=(sc.render.resolution_x * .32,) * 2); L(k.outputs[0], bl.inputs["Image"])
        mr = n.new("ShaderNodeMapRange"); L(bl.outputs[0], mr.inputs[0]); mr.inputs[3].default_value = 1 - vignette; mr.inputs[4].default_value = 1.0
        mu = n.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.inputs[0].default_value = 1; L(x, mu.inputs[6]); L(mr.outputs[0], mu.inputs[7]); x = mu.outputs[2]
    if grain:
        p = n.new("CompositorNodeImageCoordinates"); L(x, p.inputs[0]); w = n.new("ShaderNodeTexWhiteNoise"); w.noise_dimensions = "4D"; L(p.outputs["Pixel"], w.inputs["Vector"]); L(n.new("CompositorNodeSceneTime").outputs["Frame"], w.inputs["W"]); b = put(n.new("CompositorNodeBlur"), Size=(1.0, 1.0)); L(w.outputs[0], b.inputs["Image"])      # grains are a little larger than a pixel
        mr = n.new("ShaderNodeMapRange"); mr.clamp = False; L(b.outputs[0], mr.inputs[0]); mr.inputs[3].default_value = 1 - 4 * grain; mr.inputs[4].default_value = 1 + 4 * grain; mu = n.new("ShaderNodeMix"); mu.data_type = "RGBA"; mu.blend_type = "MULTIPLY"; mu.clamp_result = False; mu.inputs[0].default_value = 1; mu.name = "Grano"; L(x, mu.inputs[6]); L(mr.outputs[0], mu.inputs[7]); x = mu.outputs[2]
    L(x, out.inputs[0])
    if dof: c = S.cam.data.dof; c.use_dof = True; c.aperture_fstop = dof


def save(path):
    """Packs the pictures and writes the .blend, so it opens anywhere."""
    for im in bpy.data.images:
        if im.source == "FILE" and not im.packed_file: im.pack()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(path), compress=True); print("saved", path)
