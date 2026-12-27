#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "pillow", "scipy"]
# ///
"""Three drawings of the same face -> eyes that look around and blink:

  eyes.py --open ref/face_zoom.png --empty drafts/no_iris.png --closed drafts/closed.png --plain drafts/plain.png --out capas/ \
          --place .28,.12,.75,.44 --canvas 1792x2688 --names l,r [--face ref/face_plain.png] [--sheet check.jpg]

open   = the face as drawn        empty = the same without irises (white eyes)        closed = the same with the eyes closed
plain  = the same without mouth and brows (the skin that stays)            --place, --canvas = where the zoomed area sits in the master (zoom.py)
Writes, for each eye (first name = left side of the picture):
  white_l   eyeball, larger than the opening          iris_l   the whole iris, also the part the lid covered
  lid_l     closed eyelid with its lash line          lash_l   open upper lash
and face.png: the skin with two holes. Stacked as white, iris, face, lid, lash they give back the drawing. eyes.json has the guide curves of the
blend shape "blink", ready to paste into puppet.json: the lid unrolls from behind the lash, and the lash travels down with it.
  front_l  only if there are strands of hair in front of the eye: they go on top of everything and do not move
--opening "x,y x,y ...;x,y ..." = the outline of each eye opening by hand, left eye first, as fractions of the zoomed picture: for drawings whose
eyeball has almost the colour of the skin, where the tool cannot find its edge. --iris the same for the irises, when they are not ellipses or their colour is close to that of the eyeball. --each: the two irises have different sizes (a head in perspective).
--face is the whole head in the size of the master, already without mouth and brows (zoom.py paste); without it face.png covers only the zoomed area."""
import argparse, json, os
import numpy as np
from PIL import Image
from scipy import ndimage as nd
from scipy.optimize import minimize
from PIL import ImageDraw
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = p.add_argument
for x in ("open", "empty", "closed", "plain"): A("--" + x, required=True)
A("--out", required=True); A("--place", required=True); A("--canvas", required=True); A("--names", default="l,r"); A("--face"); A("--sheet"); A("--opening"); A("--iris"); A("--each", action="store_true"); A("--up", type=float, default=.35, help="how far above the opening the upper lash reaches, in eye widths"); a = p.parse_args()
R = lambda f: np.asarray(Image.open(f).convert("RGB")).astype(np.float32) / 255; g = nd.gaussian_filter; blur = lambda x, s: np.stack([g(x[..., i], s) for i in range(3)], -1); os.makedirs(a.out, exist_ok=True); [os.remove(f"{a.out}/front_{n}.{x}") for n in a.names.split(",") for x in ("png", "json") if os.path.exists(f"{a.out}/front_{n}.{x}")]
O = R(a.open); H, W = O.shape[:2]; CW, CH = map(int, a.canvas.split("x")); PL = [float(q) for q in a.place.split(",")]; KX, KY = (PL[2] - PL[0]) * CW / W, (PL[3] - PL[1]) * CH / H; cx = lambda x: PL[0] * CW + x * KX; cy = lambda y: PL[1] * CH + y * KY
yy, xx = np.mgrid[:H, :W]


def agree(X):                                                             # shift and tint a version until it matches the open drawing where nothing changed
    q3 = np.s_[4:-4:3, 4:-4:3]; o, x = O.mean(-1), X.mean(-1); err = lambda dy, dx: np.partition(np.abs(np.roll(x, (dy, dx), (0, 1))[q3] - o[q3]).ravel(), k)[:k].mean(); k = int(o[q3].size * .85)
    _, dy, dx = min((err(dy, dx) + 1e-6 * (abs(dy) + abs(dx)), dy, dx) for dy in range(-4, 5) for dx in range(-4, 5)); X = np.roll(X, (dy, dx), (0, 1)); d = O - X; ok = (np.abs(d).max(-1) < .06).astype(np.float32); k = g(ok, 25)
    return np.clip(X + np.stack([g(d[..., i] * ok, 25) / (k + .15) for i in range(3)], -1), 0, 1)


def spread(img, ok, s):                                                   # smooth continuation of a picture beyond the mask `ok`
    k = g(ok.astype(np.float32), s); q = np.stack([g(img[..., i] * ok, s) for i in range(3)], -1) / np.maximum(k, 1e-6)[..., None]; return np.where((k > 1e-3)[..., None], q, nearest(img, ok))


def nearest(img, ok): i = nd.distance_transform_edt(~ok, return_distances=False, return_indices=True); return img[i[0], i[1]]


def heal(img, bad, n=300):                                                # smooth skin where `bad`: start from the nearest good pixels and let them diffuse
    out = nearest(img, ~bad); k = 24.
    while k > .7: out = np.where(bad[..., None], blur(out, k), img); k *= .7
    return out


def fit(x, y, deg, xs):                                                  # smooth curve through noisy points, robust to a few wrong ones
    w = np.ones_like(x, float); m, s = x.mean(), max(np.ptp(x) / 2, 1)
    for _ in range(6): c = np.polyfit((x - m) / s, y, deg, w=w); r = np.abs(np.polyval(c, (x - m) / s) - y); w = 1 / (1 + (r / 2.5) ** 2)
    return np.polyval(c, (xs - m) / s)


def save(name, rgb, al, at=(0, 0), pad=2):
    al = np.clip(al, 0, 1); ys, xs = np.where(al > .01); y0, y1, x0, x1 = max(ys.min() - pad, 0), min(ys.max() + 1 + pad, al.shape[0]), max(xs.min() - pad, 0), min(xs.max() + 1 + pad, al.shape[1]); s = np.s_[y0:y1, x0:x1]
    col = nearest(rgb, al > .5) if (al > .5).any() else rgb; col = np.where((al > .5)[..., None], rgb, col)
    Image.fromarray((np.dstack([col, al])[s] * 255 + .5).astype(np.uint8)).save(f"{a.out}/{name}.png"); json.dump({"src": [CW, CH], "box": [round(q, 3) for q in (cx(x0 + at[0]), cy(y0 + at[1]), cx(x1 + at[0]), cy(y1 + at[1]))]}, open(f"{a.out}/{name}.json", "w")); return col


N, C, L = agree(R(a.empty)), agree(R(a.closed)), agree(R(a.plain)); lum = lambda x: x @ np.array([.3, .59, .11], np.float32); grow = nd.binary_dilation; shrink = nd.binary_erosion
iris = (g(np.abs(O - N).max(-1), 1.2) > .22); lab, n = nd.label(nd.binary_opening(iris, iterations=5)); size = nd.sum_labels(iris, lab, range(1, n + 1)); two = sorted(np.argsort(size)[-2:] + 1, key=lambda k: nd.center_of_mass(lab == k)[1])
if a.iris: lab = np.zeros((H, W), int); two = [1, 2]
if len(two) < 2: raise SystemExit("two irises were not found: does --empty show the same face with white eyes?")
def outlines(text):                                                       # both eyes, drawn by hand
    out = []
    for q in text.split(";"): im = Image.new("L", (W, H)); ImageDraw.Draw(im).polygon([(float(u) * W, float(v) * H) for u, v in (z.split(",") for z in q.split())], fill=255); out.append(np.asarray(im) > 0)
    if len(out) != 2: raise SystemExit("--opening and --iris need the outlines of both eyes, separated by ;")
    return out


hand, round_ = outlines(a.opening) if a.opening else [], outlines(a.iris) if a.iris else []
holes = np.zeros((H, W), np.float32); skin = L.copy(); curves, E = {}, {}; YY, XX = yy, xx; full = (O, N, C, L); soft_ = lambda m, s, k=1.5: np.clip(g(m.astype(np.float32), s) * k, 0, 1)
for k, q in zip(two, round_): lab[q & (hand[k - 1] if hand else q)] = k
for k, name in zip(two, a.names.split(",")):
    iy, ix = nd.center_of_mass(lab == k); r0 = np.sqrt((lab == k).sum() / np.pi); win = np.s_[max(0, int(iy - r0 * 2.6)):int(iy + r0 * 2.6), max(0, int(ix - r0 * 3.8)):int(ix + r0 * 3.8)]; oy, ox = win[0].start, win[1].start
    O, N, C, L = (q[win] for q in full); xx, yy = XX[win], YY[win]; blob = nd.binary_fill_holes(lab[win] == k); full_line = lambda x, y, e=0: np.interp(xx[0], np.r_[x[0] - 1e-3, x, x[-1] + 1e-3], np.r_[y[0] + e, y, y[-1] + e])[None]
    # --- the closed lash line: the thick dark stroke, without the thin lines that cross it
    base = nd.grey_closing(g(lum(C), 1), (max(9, int(r0 * 1.3)), 1)); dark = base - g(lum(C), 1) > .16; l3, m = nd.label(nd.binary_opening(dark, iterations=2) & (np.abs(xx - ix) < r0 * 2.6) & (yy > iy - r0 * 1.2) & (yy < iy + r0 * 1.9))
    if not m: raise SystemExit(f"eye {name}: no closed lash line found in --closed")
    line = l3 == 1 + np.argmax(nd.sum_labels(l3 > 0, l3, range(1, m + 1))); stroke = grow(line, iterations=7) | (grow(line, iterations=24) & grow(dark, iterations=4))
    # --- the opening: in the drawing without iris, what is around the iris and is neither skin nor lash
    flat = heal(C, stroke); rb = lambda x: g(x[..., 0] - x[..., 2], 1); other = ((rb(flat) - rb(N) > .055) | (rb(N) < .05)) & (lum(N) > .42); l2, _ = nd.label(nd.binary_opening(other & (yy < iy + r0 * 1.5), iterations=3)); ids = l2[blob & (l2 > 0)]
    hole = hand[len(E)][win] if hand else nd.binary_fill_holes(nd.binary_closing(l2 == np.bincount(ids).argmax(), iterations=6)); hole = g(nd.binary_opening(hole, iterations=5).astype(np.float32), 3) > .5; cols = np.flatnonzero(hole.sum(0) > 2); X = cols + float(ox)
    top, bot = [np.array([f(np.flatnonzero(hole[:, c])) for c in cols], float) + oy for f in (np.min, np.max)]; w = np.ptp(cols); xa, xb = X[0], X[-1]; xs = np.linspace(xa, xb, 13); otop, obot = fit(X, top, 4, xs), fit(X, bot, 4, xs)
    lc = np.flatnonzero(line.sum(0) > 1); inn = lc[(lc >= cols[0]) & (lc <= cols[-1])]; ct, cb = [np.array([f(np.flatnonzero(line[:, c])) for c in inn], float) + oy for f in (np.min, np.max)]; thick = np.median(cb - ct); mid = fit(inn + float(ox), (ct + cb) / 2, 3, xs); ctop, cbot = mid - thick * .55, mid + thick * .55
    # --- skin of the open eye without its upper lash: the closed drawing, without its own lash line
    od = nd.grey_closing(g(lum(L), 1), (max(9, int(w * .3)), 1)) - g(lum(L), 1) > .1; 
    brow = np.zeros(hole.shape, bool) if a.plain == a.open else grow((lum(L) - lum(C) > .04) & (yy < full_line(xs, otop) - w * .15) & ~stroke, iterations=8); q = (soft_(brow, 2) * (1 - soft_(grow(od, iterations=4), 2)))[..., None]; C = C * (1 - q) + L * q      # the closed drawing still has its eyebrow
    bare = np.where((stroke & ~grow(od, iterations=3) & ~grow(hole, iterations=4))[..., None], L, C); bare = heal(bare, stroke & grow(od | hole, iterations=5))
    low = full_line(xs, obot - w * .03, w * .3); zone = (yy > full_line(xs, otop) - w * (a.up + .1)) & (yy < low) & (xx > xa - w * .55) & (xx < xb + w * .55); l6, m = nd.label(nd.binary_opening(np.abs(O - C).max(-1) > .07, iterations=1) & (yy > iy - r0 * 1.7) & (yy < iy + r0 * 2)); near = np.unique(l6[grow(hole, iterations=int(w * .1)) & (l6 > 0)]); zone |= grow(np.isin(l6, near), iterations=6) & (yy < low)      # and the corners of the lash, wherever the two drawings differ
    M = np.clip(g(zone.astype(np.float32), 5) * 1.6 - .3, 0, 1)[..., None]; skin[win] = skin[win] * (1 - M) + bare * M; S = skin[win]
    # --- open upper lash: everything there that is darker than that skin
    lash = np.clip((lum(S) - lum(O)) / np.maximum(lum(S) - .17, .1) * 1.2 - .07, 0, 1) * (M[..., 0] > .02) * ~(shrink(hole, iterations=2) & ~blob) * ~(shrink(hole, iterations=5) & blob); l4, m = nd.label(lash > .12); keep = np.zeros(m + 1, bool)
    if m: keep[1:] = nd.sum_labels(lash > .12, l4, range(1, m + 1)) > w * .12
    lash = lash * soft_(grow(keep[l4], iterations=2), 1); holes[win] = np.maximum(holes[win], np.clip(g(grow(hole, iterations=1).astype(np.float32), 1.) * 1.2 - .1, 0, 1)); dk = nearest(O, lash > .8); save("lash_" + name, np.where((lash > .8)[..., None], O, dk), lash, (ox, oy))
    # --- eyeball, larger than the opening, with the colour that it has in the drawing where the iris leaves it in sight
    see = shrink(hole, iterations=5) & ~grow(blob, iterations=7) & (lash < .05)
    if see.sum() > 60: tint = spread(O - N, see, w * .1); v = soft_(see, 1.5, 1)[..., None] * see[..., None]; N = np.clip((N + tint) * (1 - v) + O * v, 0, 1)
    ok = shrink(hole, iterations=5); ball = np.where(ok[..., None], N, spread(N, ok, w * .06)); soft = (g(ok.astype(np.float32), 2) * ok)[..., None]; ball = N * soft + spread(N, ok, w * .06) * (1 - soft); save("white_" + name, ball, g(grow(hole, iterations=int(w * .16)).astype(np.float32), 3), (ox, oy))
    # --- closed lid: from above the open lash to just under the closed line
    side = np.clip((xx - (xa - w * .12)) / (w * .14), 0, 1) * np.clip(((xb + w * .12) - xx) / (w * .14), 0, 1); lbot = full_line(xs, cbot + thick * .3); al = np.clip((yy - (full_line(xs, otop) - w * a.up * .8)) / (w * .1), 0, 1) * np.clip((lbot - yy) / max(4, thick * .4), 0, 1) * side
    al = np.maximum(al, soft_(grow(line, iterations=3) | (dark & grow(line, iterations=14)), 1.5, 1.4)); al = np.maximum(al, soft_(grow(hole, iterations=4), 2)); save("lid_" + name, C, al, (ox, oy)); 
    # --- strands in front: the same in the open and in the closed drawing, inside the lid, and not of the colour of the skin
    tone = np.median(S[grow(hole, iterations=30) & ~grow(hole, iterations=12) & (lum(S) > .4)], 0); odd = np.abs((S - lum(S)[..., None]) - (tone - lum(tone))).max(-1); same = np.abs(full[0][win] - full[2][win]).max(-1) < .07
    lock = nd.binary_opening(same & (odd > .07), iterations=2); lock = grow(lock, iterations=5) & same & ~grow(line, iterations=5) & (yy < full_line(xs, obot)); l5, m = nd.label(lock); lock = np.isin(l5, 1 + np.flatnonzero(nd.sum_labels(lock & (al > .3), l5, range(1, m + 1)) > 40)) if m else lock
    if lock.any(): save("front_" + name, full[0][win], soft_(lock, 1, 1.3), (ox, oy))
    E[name] = dict(O=O, hole=hole, blob=blob, xx=xx, yy=yy, ix=ix, iy=iy, r0=r0, at=(ox, oy))
    q = lambda y: [[round(float(cx(x)), 2), round(float(cy(v)), 2)] for x, v in zip(xs, y)]; up = otop - w * a.up; hide = otop - w * .035
    curves[name] = {"lid": {"blink": {"drawn": 1, "from": [q(up), q(hide - thick * .4), q(hide), q(hide + 1)], "to": [q(up), q(ctop), q(cbot), q(np.maximum(cbot, obot) + w * .08)]}}, "lash": {"blink": {"drawn": 0, "from": [q(up), q(otop - w * .1), q(otop)], "to": [q(ctop - w * a.up * .35), q(ctop), q(cbot)]}},
                    "opening": {"width": round(w * KX, 1), "height": round(float((bot - top).max()) * KY, 1)}, "center": [round(float(cx(ix)), 1), round(float(cy(iy)), 1)]}
    print(f"eye {name}: opening {w * KX:.0f}x{(bot - top).max() * KY:.0f} px at {cx(ix):.0f},{cy(iy):.0f}   closed line {thick * KY:.0f} px thick, {float(np.mean(mid - otop)) * KY:.0f} px below the open one")
# --- the whole irises: the ellipses, equal in both eyes, that best explain what is seen of them
def miss(v, E):
    r, c = v[-2:]; tot = .1 * abs(c / r - 1.08)
    for (n, e), (x, y) in zip(E.items(), np.reshape(v[:-2], (-1, 2))):
        q = np.sqrt(((e["xx"][::3, ::3] - x) / r) ** 2 + ((e["yy"][::3, ::3] - y) / c) ** 2); q = 1 / (1 + np.exp(np.clip((q - 1) * r / 2, -30, 30))); tot += (np.abs(q - e["blob"][::3, ::3]) * shrink(e["hole"], iterations=3)[::3, ::3]).sum() / max(1, e["blob"][::3, ::3].sum())
    return tot


best = {}
for group in ([[n] for n in E] if a.each else [list(E)]):
    e_ = {n: E[n] for n in group}; r = float(np.mean([e["r0"] for e in e_.values()])); v0 = np.array([q for e in e_.values() for q in (e["ix"], e["iy"])] + [r, r * 1.08])
    v = minimize(miss, v0, args=(e_,), method="Nelder-Mead", options={"initial_simplex": v0 + np.vstack([np.zeros(len(v0)), np.diag([r * .2] * len(v0))]), "maxiter": 900, "xatol": .05, "fatol": 1e-5}).x; best.update({n: (*q, *v[-2:]) for n, q in zip(group, np.reshape(v[:-2], (-1, 2)))})
for name, e in E.items():
    ex, ey, rx, ry = best[name]; O_, el = e["O"], lambda d: np.clip((1 - np.sqrt(((e["xx"] - ex) / (rx + d)) ** 2 + ((e["yy"] - ey) / (ry + d)) ** 2)) * rx / 1.5 + .5, 0, 1); seen = shrink(e["hole"], iterations=6) & (el(-1.5) > .9); glint = (lum(O_) > .55) & (e["yy"] < ey + ry * .2); src = seen & ~grow(glint, iterations=4)
    if a.iris: shape = round_[list(E).index(name)][e["at"][1]:e["at"][1] + e["hole"].shape[0], e["at"][0]:e["at"][0] + e["hole"].shape[1]]; el = lambda d, m=shape: np.clip(g(m.astype(np.float32), 1.2) * 1.5 - .25, 0, 1) if d <= 0 else grow(m, iterations=int(d)).astype(np.float32); seen = shrink(e["hole"], iterations=2) & shape; src = seen & ~grow(glint, iterations=4)
    fill = np.where(seen[..., None], O_, heal(np.where(src[..., None], O_, nearest(O_, src)), ~seen & (el(6) > 0))); save("iris_" + name, fill, el(0), e["at"]); print(f"iris {name}: {2 * rx * KX:.0f}x{2 * ry * KY:.0f} px, center {cx(ex):.0f},{cy(ey):.0f}")
O = full[0]; xx, yy = XX, YY
json.dump(curves, open(f"{a.out}/eyes.json", "w"), indent=1)
if a.face:                                                               # into the whole head, at the size of the master, keyed by key.py --like afterwards or here from the green
    F = Image.open(a.face).convert("RGB"); x0, y0, x1, y1 = round(PL[0] * CW), round(PL[1] * CH), round(PL[2] * CW), round(PL[3] * CH); F.paste(Image.fromarray((skin * 255 + .5).astype(np.uint8)).resize((x1 - x0, y1 - y0), Image.LANCZOS), (x0, y0)); F.save(a.out + "/face_green.png")
    m = Image.new("L", F.size, 0); m.paste(Image.fromarray((holes * 255).astype(np.uint8)).resize((x1 - x0, y1 - y0), Image.LANCZOS), (x0, y0)); m.save(a.out + "/face_holes.png"); print(a.out + "/face_green.png and face_holes.png: key.py face_green.png face.png --holes face_holes.png")
else: save("face", skin, 1 - holes, pad=0)
if a.sheet:                                                              # open, looking away, half and closed, put together from the layers just written
    def over(b, n, dx=0, dy=0, f=lambda P: P):
        im = Image.open(f"{a.out}/{n}.png"); b_ = json.load(open(f"{a.out}/{n}.json"))["box"]; b.alpha_composite(im, (max(0, round((b_[0] - PL[0] * CW) / KX + dx)), max(0, round((b_[1] - PL[1] * CH) / KY + dy))))
    out = [Image.fromarray((O * 255).astype(np.uint8)).convert("RGBA")]
    for (dx, dy, shut) in ((0, 0, 0), (w * .1, 0, 0), (-w * .1, w * .05, 0), (0, 0, 1)):
        b = Image.new("RGBA", (W, H), (255, 0, 255, 255)); face = Image.fromarray((np.dstack([skin, 1 - holes]) * 255 + .5).astype(np.uint8))
        for nme in a.names.split(","): over(b, "white_" + nme); over(b, "iris_" + nme, dx, dy)
        b.alpha_composite(face); [over(b, ("lid_" if shut else "lash_") + nme) for nme in a.names.split(",")]; [over(b, "front_" + nme) for nme in a.names.split(",") if os.path.exists(f"{a.out}/front_{nme}.png")]; out.append(b)
    ys = [v[1] for c in curves.values() for v in c["lash"]["blink"]["from"][0]]; t, u = int((min(ys) - PL[1] * CH) / KY - 40), int((max(ys) - PL[1] * CH) / KY + w * 1.5); s = Image.new("RGB", (W, (u - t) * len(out)))
    for i, b in enumerate(out): s.paste(b.convert("RGB").crop((0, t, W, u)), (0, i * (u - t)))
    s.save(a.sheet, quality=92); print(a.sheet, "rows: drawing, layers, looking right, looking left and down, closed")
