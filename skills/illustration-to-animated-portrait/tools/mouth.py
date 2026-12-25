#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "scipy"]
# ///
"""The mouth of the drawing -> one mouth that opens, smiles and rounds without steps, as in Live2D (no AI, one second):

  mouth.py ref/face_zoom.png capas/mouth.png --box .40,.70,.60,.76 --place .28,.12,.75,.44 --canvas 1792x2688

It measures the closed mouth of the drawing (place, width, tilt, curve, thickness and colour of the line) and builds a small mesh that at rest
is that same line. Writes the picture of the open mouth, which can be repainted by hand, and capas/mouth.json with the place and the `grid`:
the position of every vertex in the picture, at rest and in each blend shape. In puppet.json the layer only needs {"image": "capas/mouth.png", "bones": [...]}.

Blend shapes, they add up: mouth_open, mouth_smile, mouth_sad, mouth_wide (e, i), mouth_round (o, u).
--box is a tight box around the line of the mouth and nothing else (not the nose, not the chin). --place and --canvas come from zoom.py; without them the picture is the master.
Sizes are in widths of the closed mouth. No teeth and no lips on purpose: painted lips and teeth on a face made of thin lines are what makes a talking mouth look wrong."""
import argparse, json, os
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = p.add_argument
A("face"); A("out"); A("--box", required=True); A("--place"); A("--canvas"); A("--open", type=float, default=.72, help="height of the mouth at mouth_open = 1"); A("--smile", type=float, default=1.5, help="width of the smile"); A("--round", type=float, default=.56, help="width of the o")
A("--line", help="colour of the line, #rrggbb; default: the one of the drawing"); A("--inside", default="#7d3237"); A("--tongue", default="#cf7472"); A("--thick", type=float, help="thickness of the line in pixels of the master; default: the one of the drawing"); a = p.parse_args()
F = np.asarray(Image.open(a.face).convert("RGB")).astype(np.float32) / 255; H, W = F.shape[:2]; CW, CH = map(int, a.canvas.split("x")) if a.canvas else (W, H); PL = [float(q) for q in a.place.split(",")] if a.place else [0, 0, 1, 1]
kx, ky = (PL[2] - PL[0]) * CW / W, (PL[3] - PL[1]) * CH / H; hexa = lambda s: np.array([int(s[i:i + 2], 16) for i in (1, 3, 5)], float) / 255

# ---------------------------------------------------------------- the closed mouth of the drawing
u0, v0, u1, v1 = map(float, a.box.split(",")); x0, y0, x1, y1 = [int(round(q)) for q in (u0 * W, v0 * H, u1 * W, v1 * H)]; C = F[y0:y1, x0:x1]; L = C @ np.array([.3, .59, .11], np.float32)
dark = nd.grey_closing(L, (max(9, (y1 - y0) // 2), 1)) - L; lab, n = nd.label(nd.binary_dilation(dark > .07, iterations=3)); mass = nd.sum_labels(dark, lab, range(1, n + 1))
if not n: raise SystemExit("no line inside --box: is the mouth there?")
dark = np.where(lab == 1 + np.argmax(mass), np.maximum(dark - .03, 0), 0); col = np.flatnonzero(dark.max(0) > .05); yy = np.arange(L.shape[0])[:, None]
X = (col + x0 + .5) * kx + PL[0] * CW; Y = ((dark * yy).sum(0)[col] / dark.sum(0)[col] + y0 + .5) * ky + PL[1] * CH; w = dark.sum(0)[col]
slope, _ = np.polyfit(X, Y, 1, w=w); cx, half = (X[0] + X[-1]) / 2, (X[-1] - X[0]) / 2; cy = np.interp(cx, X, Y); half *= np.hypot(1, slope); ex, ey = np.array([1, slope]) / np.hypot(1, slope), np.array([-slope, 1]) / np.hypot(1, slope)      # axes of the mouth: along it, and down
R = np.stack([X - cx, Y - cy], -1); curve = np.polyfit(R @ ex / half, R @ ey, 3, w=w)
ink = hexa(a.line) if a.line else np.median(C[dark > np.percentile(dark[dark > 0], 92)], 0).astype(float); thick = a.thick or float(np.clip(np.percentile((dark > .5 * dark.max(0)).sum(0)[col] * ky, 70), .03 * 2 * half, .08 * 2 * half)); size = 2 * half

# ---------------------------------------------------------------- shapes: rows of vertices that follow the lines, so the line keeps its thickness when the mouth closes
u = np.sin(np.linspace(-np.pi / 2, np.pi / 2, 33)); e = 1 - np.abs(u) ** 2; taper = .45 + .55 * np.sqrt(e); cl = np.polyval(curve, u); INNER = 6; PAD = thick * 1.2; MIN = .05      # engines throw away triangles without height when they import, and the mouth would open empty


def mouth(open=0, smile=0, sad=0, wide=0, round=0):
    """-> rows x columns x 2, pixels of the master"""
    x = half * u * (1 - .06 * open + (a.smile - 1) * smile - .06 * sad + .2 * wide + (a.round - 1) * round); bend = -smile * size * .17 * (np.abs(u) ** 1.7 - .35) + sad * size * .12 * (u ** 2 - .4) + round * size * .13 * (u ** 2 - .5)
    mid = cl * (1 - .5 * open - .5 * smile) + bend; t = (thick * taper / 2)[:, None]; at = lambda q: np.stack([cx + x * ex[0] + q * ey[0], cy + x * ex[1] + q * ey[1]], -1)
    top = at(mid - open * a.open * size * .2 * e ** .8 - round * open * size * .05 * e); low = at(mid + open * a.open * size * .8 * e ** .62); T, L = normal(top), normal(low); t2 = MIN + open * t * 1.5
    a0, a1 = top - T * t, top + T * t; b0, b1 = low + L * (t + MIN * (INNER + 1)), low + L * (t + t2 + MIN * (INNER + 1))
    return np.stack([a0 - T * PAD, a0, a1, *[a1 + (b0 - a1) * k / INNER for k in range(1, INNER)], b0, b1, b1 + L * PAD])


def normal(q):                                                            # downwards, across the line
    d = np.gradient(q, axis=0); d /= np.hypot(*d.T)[:, None]; return np.stack([-d[:, 1], d[:, 0]], -1)


side = lambda G: np.concatenate([G[:, :1] - PAD * ex, G, G[:, -1:] + PAD * ex], 1)      # a transparent column at each side
S = {"mouth_open": dict(open=1), "mouth_smile": dict(smile=1), "mouth_sad": dict(sad=1), "mouth_wide": dict(wide=1), "mouth_round": dict(round=1)}
drawn = side(mouth(open=1, wide=1)); rest = side(mouth()); shapes = {k: side(mouth(**v)) for k, v in S.items()}

# ---------------------------------------------------------------- picture: the open mouth, drawn four times larger and reduced
lo, hi = drawn.reshape(-1, 2).min(0) - 2, drawn.reshape(-1, 2).max(0) + 2; res = 3; k = res * 4; w, h = [int(np.ceil(q * res)) for q in hi - lo]; at = lambda P: [tuple(q) for q in ((np.asarray(P) - lo) * k)]
G = mouth(open=1, wide=1); band = lambda i, j: at(np.concatenate([G[i], G[j][::-1]])); im = lambda: Image.new("L", (w * 4, h * 4)); down = lambda q: np.asarray(q.resize((w, h), Image.BOX)).astype(float)[..., None] / 255
def fill(*polys):
    q = im(); d = ImageDraw.Draw(q)
    for z in polys: d.polygon(z, fill=255)
    return q
T, M, B_ = 1, 2, len(G) - 3; inside = fill(band(T, B_)); shut = np.asarray(inside) > 0
c = (G[M].mean(0) * .28 + G[B_].mean(0) * .72) + ey * a.open * size * .30; ang = np.linspace(0, 2 * np.pi, 90); r = np.stack([np.cos(ang) * half * .74, np.sin(ang) * a.open * size * .42], -1); tg = fill(at(c + r[:, :1] * ex + r[:, 1:] * ey)); tg = Image.fromarray(np.where(shut, np.asarray(tg), 0).astype(np.uint8))
rgb = np.broadcast_to(hexa(a.inside), (h, w, 3)).copy(); yy, xx = np.mgrid[:h, :w]; depth = np.clip((((xx / res + lo[0] - cx) * ey[0] + (yy / res + lo[1] - cy) * ey[1]) + .15 * a.open * size) / (a.open * size * .5), 0, 1)[..., None]; rgb *= .78 + .22 * depth      # darker under the upper line
rgb = rgb + (hexa(a.tongue) - rgb) * nd.gaussian_filter(down(tg)[..., 0], res * .5)[..., None]; upper, lower = fill(band(T, M)), fill(band(B_, B_ + 1)); rgb = rgb + (ink - rgb) * down(lower) * .85; rgb = rgb + (ink - rgb) * down(upper)
al = down(Image.fromarray((shut | (np.asarray(upper) > 0) | (np.asarray(lower) > 0)).astype(np.uint8) * 255)); i = nd.distance_transform_edt(al[..., 0] < .5, return_distances=False, return_indices=True); rgb = np.where(al >= .5, rgb, rgb[i[0], i[1]])      # colour continues under the transparent part
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); Image.fromarray((np.clip(np.dstack([rgb, al]), 0, 1) * 255 + .5).astype(np.uint8)).save(a.out)
r3 = lambda P: np.round(P, 2).tolist(); json.dump({"src": [CW, CH], "box": [round(float(q), 3) for q in (*lo, lo[0] + w / res, lo[1] + h / res)], "grid": {"drawn": r3(drawn), "rest": r3(rest), "shapes": {k: r3(v) for k, v in shapes.items()}}}, open(os.path.splitext(a.out)[0] + ".json", "w"))
print(f"{a.out}  centre {cx:.0f},{cy:.0f}  width {size:.0f}  tilt {np.degrees(np.arctan(slope)):.1f}  line {thick:.1f} px #{''.join(f'{int(q * 255 + .5):02x}' for q in ink)}")
