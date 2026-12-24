#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "opencv-python-headless"]
# ///
"""Makes several drawings of one character move as a single one: every drawing is bent, point by point, with the motion of the video, and
two neighbours are pulled onto each other while they cross-fade. Without this a change of drawing looks like a cut.

  flow.py video.mp4 poses.json --out analisis/movimiento.npz [--sheet analisis/movimiento.jpg]

poses.json, in the order in which they appear (paths relative to the current folder):
  {"poses": [{"name": "A", "png": "capas/pose_a.png", "frame": 0},
             {"name": "P22", "png": "capas/pose_22.png", "frame": 22, "crop": [150, 290, 500, 896], "in": [8, 18]}, ...]}
frame  the video frame it was drawn from, counted from 0.
crop   x, y, w, h of the piece of that frame that was redrawn, in video pixels. Leave it out if the whole frame was used.
in     frames where it fades in over the one before. Default: 10 frames half way between both. Use a stretch of quick motion.
png    whole character, cut out by key.py (its JSON must be next to it).

One drawing every 10-14 frames is enough while the pose changes; fewer when only the distance does.
The .npz holds, per pose, where every point of a grid over the drawing is in every frame; in Blender: kit25.Motion.
The sheet shows the result in 2D (video above, drawings below) on the frames in the middle of every fade: look for double lines.
"""
import argparse, json, os
from concurrent.futures import ThreadPoolExecutor
import cv2, numpy as np
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import binary_erosion, gaussian_filter, gaussian_filter1d

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = ap.add_argument
A("video"); A("poses"); A("--out", required=True); A("--sheet"); A("--cells", type=int, default=90); a = ap.parse_args()
cap = cv2.VideoCapture(a.video); V = []
while True:
    ok, f = cap.read()
    if not ok: break
    V.append(f)
n = len(V); H, W = V[0].shape[:2]; G = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in V]; PO = json.load(open(a.poses))["poses"]


dis = lambda x, y: cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(x, y, None)                  # one object per call: it is not thread safe


def sample(F, q): return cv2.remap(F, q[..., 0].astype(np.float32), q[..., 1].astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def fill(d, w, s=1.0):
    """smooth field from the trusted points only; the rest takes the motion of its neighbours, near ones first"""
    out, done = np.zeros_like(d), np.zeros(w.shape)
    for k in (s, 2 * s, 4 * s, 9 * s, 22 * s):
        ww = gaussian_filter(w, k); v = np.stack([gaussian_filter(d[..., i] * w, k) for i in (0, 1)], -1) / np.maximum(ww, 1e-9)[..., None]; c = np.clip(ww / .25, 0, 1) * (1 - done); out += v * c[..., None]; done += c
    return out + v * (1 - done)[..., None]


def trust(d, w):
    """drops the points that do not move like the ones around them (background seen through the hair, edges)"""
    m = np.stack([cv2.medianBlur(np.where(w > 0, d[..., i], fill(d, w, 2)[..., i]).astype(np.float32), 5) for i in (0, 1)], -1); e = np.linalg.norm(d - m, axis=-1); return w * (e < 1.2 + .25 * np.linalg.norm(m, axis=-1))


# ---------------------------------------------------------------- drawings: grid, trusted points, position in their own frame
for i, p in enumerate(PO):
    im = cv2.imread(p["png"], cv2.IMREAD_UNCHANGED); j = json.load(open(os.path.splitext(p["png"])[0] + ".json")); x, y, w, h = p.get("crop", (0, 0, W, H)); sx, sy = w / j["src"][0], h / j["src"][1]
    b = j["box"]; p["rect"] = r = (x + b[0] * sx, y + b[1] * sy, x + b[2] * sx, y + b[3] * sy); p["im"] = im
    if i and "in" not in p: c = (PO[i - 1]["frame"] + p["frame"]) / 2; p["in"] = [int(round(c - 5)), int(round(c + 5))]
    k = a.cells / max(r[2] - r[0], r[3] - r[1]); nx, ny = max(8, int((r[2] - r[0]) * k)), max(8, int((r[3] - r[1]) * k)); p["gx"], p["gy"] = np.linspace(r[0], r[2], nx + 1), np.linspace(r[1], r[3], ny + 1)
    Q = np.stack(np.meshgrid(p["gx"], p["gy"]), -1).astype(np.float32); p["Q"] = Q; al = cv2.resize(im[..., 3], (4 * nx + 1, 4 * ny + 1), interpolation=cv2.INTER_AREA) > 128
    p["w"] = np.where(binary_erosion(al, iterations=3)[::4, ::4], 1.0, .1) * al[::4, ::4]
for i, p in enumerate(PO): p["span"] = (min(p["in"][0] - 2, p["frame"]) if i else 0, max(PO[i + 1]["in"][1] + 4, p["frame"]) if i + 1 < len(PO) else n - 1); p["span"] = (max(0, p["span"][0]), min(n - 1, p["span"][1]))


def pose_image(p, pos, back=None):
    """the drawing bent so that its grid lies on pos, in video pixels: colour and alpha"""
    x0, y0 = np.floor(pos.reshape(-1, 2).min(0)).astype(int); x1, y1 = np.ceil(pos.reshape(-1, 2).max(0)).astype(int); x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1 + 1), min(H, y1 + 1); st = 3
    src = (p["Q"] - (p["rect"][0], p["rect"][1])) / (p["rect"][2] - p["rect"][0], p["rect"][3] - p["rect"][1]) * (p["im"].shape[1], p["im"].shape[0])
    gx, gy = np.meshgrid(np.arange(x0, x1 + st, st), np.arange(y0, y1 + st, st)); m = LinearNDInterpolator(pos.reshape(-1, 2), src.reshape(-1, 2), fill_value=-1e4)(gx, gy).astype(np.float32); m = cv2.resize(m, None, fx=st, fy=st, interpolation=cv2.INTER_LINEAR)
    sh = np.float32([[1, 0, (st - 1) / 2], [0, 1, (st - 1) / 2]]); m = cv2.warpAffine(m, sh, (x1 - x0, y1 - y0), borderMode=cv2.BORDER_REPLICATE)
    f = max(1.0, p["im"].shape[1] / max(1, pos[..., 0].max() - pos[..., 0].min())); pre = p["im"].astype(np.float32); pre[..., :3] *= pre[..., 3:] / 255; pre = cv2.GaussianBlur(pre, (0, 0), .4 * f) if f > 1.3 else pre
    t = cv2.remap(pre, m[..., 0], m[..., 1], cv2.INTER_LINEAR, borderValue=0); out = np.zeros((H, W, 4), np.float32); out[y0:y1, x0:x1] = t; return out


over = lambda t, b: t[..., :3] + b * (1 - t[..., 3:] / 255)


def register(p):
    f = p["frame"]; P = p["Q"].copy(); w = p["w"]
    for turn in range(3):
        g = cv2.cvtColor(np.clip(over(pose_image(p, P), V[f].astype(np.float32)), 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY); d = sample(dis(g, G[f]), P)
        if turn == 0:                                                        # first as a whole, then by areas
            M, _ = cv2.estimateAffinePartial2D(P[w > .5], (P + d)[w > .5], ransacReprojThreshold=2.5)
            if M is not None: P = (P @ M[:, :2].T + M[:, 2]).astype(np.float32); continue
        P = (P + fill(d, trust(d, w), 2.0)).astype(np.float32)
    return P


with ThreadPoolExecutor(8) as ex:
    need = sorted({f for p in PO for f in range(p["span"][0], p["span"][1])}); fw = dict(zip(need, ex.map(lambda f: dis(G[f], G[f + 1]), need))); bw = dict(zip(need, ex.map(lambda f: dis(G[f + 1], G[f]), need)))      # f -> f+1, f+1 -> f
    for p, r in zip(PO, ex.map(register, PO)): p["P"] = {p["frame"]: r}; p["shift"] = np.linalg.norm((r - p["Q"])[p["w"] > .5], axis=1)


def advance(p):
    for s in (1, -1):
        P = p["P"][p["frame"]]; f = p["frame"]
        while f != p["span"][s > 0]:
            go, ret = (fw[f], bw[f]) if s > 0 else (bw[f - 1], fw[f - 1]); d = sample(go, P); e = np.linalg.norm(d + sample(ret, P + d), axis=-1); inside = (P[..., 0] > 2) & (P[..., 1] > 2) & (P[..., 0] < W - 3) & (P[..., 1] < H - 3)
            P = (P + fill(d, trust(d, p["w"] * inside * np.exp(-(e / (1 + .08 * np.linalg.norm(d, axis=-1))) ** 2)))).astype(np.float32); f += s; p["P"][f] = P


with ThreadPoolExecutor(8) as ex: list(ex.map(advance, PO))
smooth = lambda x: (lambda t: t * t * (3 - 2 * t))(np.clip(x, 0, 1))


def meet(i):
    """what is left between both drawings in the middle of their fade: found with the same flow, shared between the two"""
    p, q = PO[i - 1], PO[i]; m = sum(q["in"]) // 2; res = np.zeros_like(p["Q"]); P = p["P"][m]; B = pose_image(q, q["P"][m]); mid = np.full((H, W, 3), 96, np.float32); gb = cv2.cvtColor(np.clip(over(B, mid), 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY)
    for turn in range(3):
        g = cv2.cvtColor(np.clip(over(pose_image(p, P + res), mid), 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY); d = sample(dis(g, gb), P + res); on = sample(B[..., 3], P + res) > 128; w = p["w"] * on; res = res + fill(d, trust(d, np.maximum(w, 1e-6)), 1.6 if turn else 3.0)
    p["cover"] = np.clip(sample(cv2.GaussianBlur(B[..., 3], (0, 0), 2.0), P + res) / 255, 0, 1)                      # where the next drawing hides this one
    lim = .09 * max(np.ptp(p["gx"]), np.ptp(p["gy"])); l = np.linalg.norm(res, axis=-1, keepdims=True); return (res * np.minimum(1, lim / np.maximum(l, 1e-6))).astype(np.float32)      # hair that is simply somewhere else is faded, not dragged across


with ThreadPoolExecutor(8) as ex: R = [None] + list(ex.map(meet, range(1, len(PO))))
for i in range(1, len(PO)):                                                      # both move together through the whole fade: p by r, q by r - 1
    p, q = PO[i - 1], PO[i]; s, e = q["in"]; m = (s + e) // 2; to_p = LinearNDInterpolator((p["P"][m] + R[i]).reshape(-1, 2), R[i].reshape(-1, 2)); z = to_p(q["P"][m]); bad = ~np.isfinite(z[..., 0]); z = fill(np.where(bad[..., None], 0, z), np.where(bad, 1e-6, 1.0), .7); q["R"] = z
    lead = 3
    for f, X in p["P"].items(): p.setdefault("add", {}); p["add"][f] = p["add"].get(f, 0) + smooth((f - s + lead) / (e - s + 2 * lead)) * R[i]
    for f, X in q["P"].items(): q.setdefault("add", {}); q["add"][f] = q["add"].get(f, 0) + (smooth((f - s + lead) / (e - s + 2 * lead)) - 1) * z
for p in PO:
    for f in p["P"]: p["P"][f] = p["P"][f] + p.get("add", {}).get(f, 0)
lum = lambda c: (np.clip(c, 0, 255) / 255) ** 2.2 @ (.0722, .7152, .2126)


def light(p):
    """how bright the video is on the character, frame by frame, against the drawing: so the light does not jump between drawings"""
    f0 = p["frame"]; on = p["w"] > .5; D = pose_image(p, p["Q"]); mid = lambda q: np.sort(q[on])[on.sum() // 10:-(on.sum() // 10)].mean(); c = mid(lum(sample(cv2.GaussianBlur(D[..., :3], (0, 0), 2.5), p["Q"]))); fs = range(p["span"][0], p["span"][1] + 1)
    r = [mid(lum(sample(cv2.GaussianBlur(V[f].astype(np.float32), (0, 0), 2.5), p["P"][f]))) / max(c, 1e-4) for f in fs]; return np.clip(gaussian_filter1d(r, 2.0, mode="nearest"), .4, 1.8)


with ThreadPoolExecutor(8) as ex:
    for p, r in zip(PO, ex.map(light, PO)): p["light"] = r
for p in PO:                                                                     # and no tremble from the flow
    fs = sorted(p["P"]); X = gaussian_filter1d(np.stack([p["P"][f] for f in fs]).astype(np.float32), .8, axis=0, mode="nearest"); p["P"] = dict(zip(fs, X))
out = {"names": np.array([p["name"] for p in PO]), "size": np.array([W, H])}
for p in PO:
    s, e = p["span"]; k = p["name"]; out |= {k + "_pos": (np.stack([p["P"][f] for f in range(s, e + 1)]) / (W, H)).astype(np.float32), k + "_gx": p["gx"] / W, k + "_gy": p["gy"] / H, k + "_span": np.array([s, e]), k + "_in": np.array(p.get("in", [-1, -1])), k + "_light": p["light"].astype(np.float32), k + "_cover": p.get("cover", np.zeros(p["w"].shape)).astype(np.float32)}
    print(f"{k}: drawn from frame {p['frame']}, off by {np.median(p['shift']):.1f} px (max {p['shift'].max():.0f})   light x{p['light'][0]:.2f} x{p['light'][p['frame'] - s]:.2f} x{p['light'][-1]:.2f} (first, own, last)   followed {s}..{e}" + (f"   fades in {p['in'][0]}..{p['in'][1]}" if "in" in p else ""))
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); np.savez_compressed(a.out, **out); print(a.out)
if a.sheet:
    def tile(job):
        i, f = job; p, q = PO[i - 1], PO[i]; r = smooth((f - q["in"][0]) / (q["in"][1] - q["in"][0])); back = np.full((H, W, 3), 110, np.float32); A_, B_ = pose_image(p, p["P"][f]), pose_image(q, q["P"][f]); im = over(A_, back); im = im * (1 - r * B_[..., 3:] / 255) + B_[..., :3] * r
        c = q["P"][f].reshape(-1, 2); x0, y0 = np.maximum(c.min(0) - 20, 0).astype(int); x1, y1 = np.minimum(c.max(0) + 20, (W, H)).astype(int); t = [cv2.resize(z[y0:y1, x0:x1], (300, 520)) for z in (V[f], np.clip(im, 0, 255).astype(np.uint8))]; cv2.putText(t[0], f"{f}", (6, 28), 0, .9, (0, 255, 255), 2); return np.vstack(t)
    jobs = [(i, f) for i in range(1, len(PO)) for f in np.linspace(PO[i]["in"][0], PO[i]["in"][1], 3).round().astype(int)]
    with ThreadPoolExecutor(6) as ex: T = list(ex.map(tile, jobs))
    T += [np.zeros_like(T[0])] * (-len(T) % 6); cv2.imwrite(a.sheet, np.vstack([np.hstack(T[i:i + 6]) for i in range(0, len(T), 6)])); print(a.sheet)
