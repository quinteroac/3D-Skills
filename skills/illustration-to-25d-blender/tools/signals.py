#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "opencv-python-headless"]
# ///
"""Measures in a video what the things around the character do: lights that flicker, things that swing, steam that rises, and the camera.
Blender repeats it with objects made by code: H3 gives the numbers, not the pixels.

  signals.py video/h3.mp4 senales_que_medir.json --out analisis/senales.json

The list of what to measure. Every box is u0, v0, u1, v1 and every point u, v: fractions of the width and height, read with grid.py on frame "at":
  {"at": 0, "plate": "capas/fondo.png",
   "light":  {"neon": [.77, .30, .86, .36]},                                    brightness and colour of a lamp, or of a wall that it lights
   "swing":  {"farol": {"pivot": [.27, .05], "box": [.08, .13, .46, .49]}},     something that hangs, turning around its hook
   "flow":   {"vapor": [.55, .55, .90, .68]},                                   which way and how fast smoke, steam or water goes
   "camera": {"glb": "capas/fondo.glb", "fov": 49.1, "ignore": [[.2, .3, .6, 1]]}}     the path of the camera, in metres, and its zoom
Leave out what the shot does not have. "fov" can be left out if capas/fondo_cam.json is next to the .glb.
"plate" is the background without the character: with it nothing that walks in front can fool the measure. Without it, frame "at" is the reference
and "ignore" are boxes with things that move.

What is measured moves with the picture: if the camera pushes in, the boxes and the hooks follow it.
Output: one value per frame, plus what a person needs to read: the period of the swing, the frames of each end, the frames in which a light goes off.
And a picture next to the JSON with every curve and what was measured. Look at it. In Blender: kit25.Signals. In sound.py: "at" and "ride"."""
import argparse, json, math, os, struct
import cv2, numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import curve_fit, least_squares
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("video"); ap.add_argument("what"); ap.add_argument("--out", required=True); a = ap.parse_args()
J = json.load(open(a.what, encoding="utf-8")); near = os.path.dirname(os.path.abspath(a.what))


def here(f):
    """a file seen from the list, or from the folder where you are"""
    for q in (os.path.normpath(os.path.join(near, f)), os.path.abspath(f)):
        if os.path.exists(q): return q
    raise SystemExit(f"{f} is not in {near}, nor here")

cap = cv2.VideoCapture(a.video); fps = cap.get(cv2.CAP_PROP_FPS) or 24; V = []
while True:
    ok, f = cap.read()
    if not ok: break
    V.append(f)
if not V: raise SystemExit(f"{a.video} cannot be read")
extra = set(J) - {"at", "plate", "light", "swing", "flow", "camera"}
if extra: raise SystemExit(f"unknown: {', '.join(sorted(extra))}. There are at, plate, light, swing, flow, camera")
n = len(V); H, W = V[0].shape[:2]; size = np.array([W, H], float); at = int(J.get("at", 0)); G = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in V]; lin = lambda x: (np.asarray(x, np.float32) / 255) ** 2.2; r5 = lambda x, d=5: np.round(np.asarray(x, float), d).tolist()
boxes = {**{("light", k): v for k, v in J.get("light", {}).items()}, **{("swing", k): v["box"] for k, v in J.get("swing", {}).items()}, **{("flow", k): v for k, v in J.get("flow", {}).items()}}
for (t, k), b in boxes.items():
    if len(b) != 4 or not (0 <= b[0] < b[2] <= 1 and 0 <= b[1] < b[3] <= 1): raise SystemExit(f"{t} {k}: the box is u0, v0, u1, v1, from 0 to 1, with the first corner above and to the left; it says {b}")
order = [*range(at, n), *range(at - 1, -1, -1)]; before = lambda f: f - 1 if f > at else f + 1


apply = lambda M, p: np.asarray(p, float) @ M[:, :2].T + M[:, 2]; px = lambda b: (b[0] * W, b[1] * H, b[2] * W, b[3] * H)
corners = lambda b: np.array([[b[0], b[1]], [b[2], b[1]], [b[2], b[3]], [b[0], b[3]]], float) * size


# ---------------------------------------------------------------- how the whole picture moves: S[f] takes a point of frame `at` to frame f
# Every frame is compared with the same reference, the plate without the character or else frame `at`, so nothing drifts. A point counts only
# where the frame looks like the reference: a character that walks in front does not, whatever it covers.
if "plate" in J:
    REF = cv2.imread(here(J["plate"]), cv2.IMREAD_GRAYSCALE)
    if REF is None: raise SystemExit(f"{J['plate']} cannot be read")
    if abs(REF.shape[0] / REF.shape[1] / (H / W) - 1) > .03: raise SystemExit(f"the plate is {REF.shape[1]}x{REF.shape[0]} and the video {W}x{H}: they need the same framing")
    REF = cv2.resize(REF, (W, H), interpolation=cv2.INTER_AREA)
else: REF = G[at]
hide = np.full((H, W), 255, np.uint8)
for b in [q for (t, _), q in boxes.items() if t != "light" and "plate" not in J] + J.get("camera", {}).get("ignore", []): x0, y0, x1, y1 = px(b); cv2.rectangle(hide, (int(x0), int(y0)), (int(x1), int(y1)), 0, -1)
q0 = [c[:, 0] + (x, y) for y in range(0, H, H // 8 + 1) for x in range(0, W, W // 5 + 1) for c in [cv2.goodFeaturesToTrack(REF[y:y + H // 8 + 1, x:x + W // 5 + 1], 40, .02, max(4, W // 110), mask=hide[y:y + H // 8 + 1, x:x + W // 5 + 1])] if c is not None]; q0 = np.concatenate(q0).astype(float) if q0 else np.zeros((0, 2)); K_ = 8; patch = np.stack(np.meshgrid(np.arange(-K_, K_ + 1), np.arange(-K_, K_ + 1)), -1).reshape(1, -1, 2)


def alike(A_, p, B_, q):
    """how much the surroundings of p in one picture look like those of q in the other, -1 to 1"""
    if not len(p): return np.zeros(0)
    def cut(I, z): m = (z[:, None] + patch).astype(np.float32); v = cv2.remap(I, m[..., 0], m[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(float); v -= v.mean(1, keepdims=True); return v / (np.linalg.norm(v, axis=1, keepdims=True) + 4)
    return (cut(A_, p) * cut(B_, q)).sum(1)


def match(f, M):
    """the points of the reference in frame f, looked for near where M puts them"""
    w = cv2.warpAffine(REF, M, (W, H), borderMode=cv2.BORDER_REPLICATE); p = apply(M, q0); i = np.flatnonzero((p[:, 0] > 12) & (p[:, 1] > 12) & (p[:, 0] < W - 12) & (p[:, 1] < H - 12))
    if len(i) < 6: return i[:0], p[:0]
    o = dict(winSize=(21, 21), maxLevel=3); a_ = p[i].astype(np.float32).reshape(-1, 1, 2); r, s1, _ = cv2.calcOpticalFlowPyrLK(w, G[f], a_, None, **o); b_, s2, _ = cv2.calcOpticalFlowPyrLK(G[f], w, r, None, **o); r = r[:, 0].astype(float); ok = (s1[:, 0] > 0) & (s2[:, 0] > 0) & (np.linalg.norm(b_ - a_, axis=2)[:, 0] < .8); ok[ok] = alike(w, p[i][ok], G[f], r[ok]) > .75; return i[ok], r[ok]


S, seen, lost = {}, {}, []
for f in order:
    M = S[before(f)] if f != at else np.eye(2, 3); i, r = match(f, M)
    if len(i) >= 15:
        N_, inl = cv2.estimateAffinePartial2D(q0[i], r, ransacReprojThreshold=2.0)
        if N_ is not None and inl.sum() >= 12: M = N_ if f != at else M
        else: lost.append(f)
    else: lost.append(f)
    S[f], seen[f] = M, (i, r)
S = np.array([S[f] for f in range(n)])
if lost and len(lost) < n - 2: k = [f for f in range(n) if f not in lost]; S = np.stack([np.interp(range(n), k, S[k].reshape(n - len(lost), 6)[:, c]) for c in range(6)], 1).reshape(n, 2, 3)      # hidden for a while: from the frame before to the frame after
S = gaussian_filter1d(S, 1.5, axis=0, mode="nearest"); S[at] = np.eye(2, 3); shift = np.array([np.linalg.norm(apply(S[f], [[W / 2, H / 2]])[0] - (W / 2, H / 2)) for f in range(n)]); scale = np.array([math.hypot(S[f][0, 0], S[f][1, 0]) for f in range(n)])
out = dict(video=os.path.basename(a.video), frames=n, fps=round(fps, 4), at=at, size=[W, H], picture=dict(scale=r5(scale), x=r5([apply(S[f], [[W / 2, H / 2]])[0][0] / W - .5 for f in range(n)]), y=r5([apply(S[f], [[W / 2, H / 2]])[0][1] / H - .5 for f in range(n)]))); show = []
drift = max(shift.max(), abs(scale - 1).max() * W / 2); print(f"picture: " + ("the camera stays still" if drift < 1.5 else f"it moves {shift.max():.1f} px and grows x{scale[-1]:.3f} by the last frame") + (f"; the background is hidden in {len(lost)} frames" if lost else ""))


# ---------------------------------------------------------------- things that hang
def straight(f, M, box, k):
    """box of frame `at`, taken out of frame f after the motion M (2x3, frame at -> frame f), k pixels per pixel"""
    x0, y0, x1, y1 = px(box); w, h = max(8, round((x1 - x0) * k)), max(8, round((y1 - y0) * k)); T = np.array([[1 / k, 0, x0], [0, 1 / k, y0], [0, 0, 1]]); return cv2.warpAffine(V[f], (np.vstack([M, [0, 0, 1]]) @ T)[:2], (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)


def turned(f, pivot, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); R = np.array([[c, -s], [s, c]]); return S[f] @ np.vstack([np.hstack([R, (pivot - R @ pivot)[:, None]]), [0, 0, 1]])


swings = {}
for name, w in J.get("swing", {}).items():
    piv = np.array(w["pivot"]) * size; b = w["box"]; reach = float(w.get("reach", 35)); k = min(1.0, 72 / max((b[2] - b[0]) * W, (b[3] - b[1]) * H)); blur = lambda x: cv2.GaussianBlur(x.astype(np.float32), (0, 0), 1.0); T = blur(straight(at, np.eye(2, 3), b, k)); h, wd = T.shape[:2]
    yy, xx = np.mgrid[:h, :wd]; mask = np.exp(-(((xx / (wd - 1) - .5) / .42) ** 2 + ((yy / (h - 1) - .5) / .46) ** 2) ** 3)[..., None]; far = np.median(np.concatenate([T[0], T[-1], T[:, 0], T[:, -1]]), 0); mask = mask * np.clip(np.abs(T - far).max(-1, keepdims=True) / 40, .05, 1)      # the thing, not what is behind it
    unit = lambda x: (lambda y: y / (np.sqrt((y ** 2 * mask).sum()) + 1e-6))(x - (x * mask).sum((0, 1)) / mask.sum()); T1 = unit(T); like = lambda f, d: float((unit(blur(straight(f, turned(f, piv, d), b, k))) * T1 * mask).sum()); ang, sure = np.zeros(n), np.ones(n); coarse = np.arange(-reach, reach + .1, 2.0)
    for f in range(n):
        if f == at: continue
        v = np.array([like(f, d) for d in coarse]); i = int(v.argmax()); d = coarse[i]
        for st in (.7, .25, .1):
            t = np.array([d - st, d, d + st]); u = np.array([like(f, q) for q in t]); den = u[0] - 2 * u[1] + u[2]; d = float(np.clip(d + (.5 * st * (u[0] - u[2]) / den if den < -1e-9 else st * (int(u.argmax()) - 1)), d - st, d + st))
        ang[f], sure[f] = d, like(f, d)
    ang = -ang                                                            # positive = its lower end goes to the right of the picture
    bad = sure < .6; x = np.arange(n); ang = np.interp(x, x[~bad], ang[~bad]) if bad.any() and (~bad).sum() > 4 else ang; sm = gaussian_filter1d(ang, 1.2, mode="nearest"); wave = lambda t, c, m, A, B, T_: c + m * (t - n / 2) + A * np.sin(math.tau * t / T_) + B * np.cos(math.tau * t / T_); best = None
    for T_ in np.geomspace(8, 2.5 * n, 60):
        X = np.stack([np.ones(n), np.sin(math.tau * x / T_), np.cos(math.tau * x / T_)], 1); c, *_ = np.linalg.lstsq(X, sm, rcond=None); e = ((X @ c - sm) ** 2).sum()
        if best is None or e < best[0]: best = (e, T_, c)
    try: q, _ = curve_fit(wave, x, sm, p0=[best[2][0], 0, best[2][1], best[2][2], best[1]], maxfev=4000)
    except RuntimeError: q = [best[2][0], 0, best[2][1], best[2][2], best[1]]
    fit = 1 - ((wave(x, *q) - sm) ** 2).sum() / max(((sm - sm.mean()) ** 2).sum(), 1e-9); A = math.hypot(q[2], q[3]); T_ = abs(q[4]); ph = math.atan2(q[3], q[2]) % math.tau; d = np.diff(sm); big = np.ptp(sm) * .12; ends = []
    for f in range(1, n - 1):
        if d[f - 1] * d[f] <= 0 and abs(sm[f] - (sm[ends[-1]] if ends else sm[0])) > big: ends.append(f)
    swings[name] = ang; still = np.ptp(sm) < .6
    out.setdefault("swing", {})[name] = dict(angle=r5(sm, 3), pivot=w["pivot"], box=b, center=round(float(q[0]), 3), amplitude=round(A, 3), period=round(T_, 2), phase=round(ph, 4), fit=round(fit, 3), ends=ends, sure=r5(sure, 2)); show.append((f"swing {name}, degrees", sm, ends, (255, 190, 90)))
    print(f"swing {name}: " + ("it does not swing" if still else f"{sm.min():+.1f} to {sm.max():+.1f} degrees, " + (f"like a pendulum of {A:.1f} degrees every {T_:.1f} frames ({fit * 100:.0f} % alike)" if fit > .8 else f"not a regular pendulum ({fit * 100:.0f} % alike): use the measured angle") + f", ends at {ends}") + (f"   not sure in {int(bad.sum())} frames" if bad.any() else ""))


# ---------------------------------------------------------------- lights
for name, b in J.get("light", {}).items():
    M = [turned(f, np.array(J["swing"][name]["pivot"]) * size, -swings[name][f]) if name in swings else S[f] for f in range(n)]; k = min(1.0, 64 / max((b[2] - b[0]) * W, (b[3] - b[1]) * H)); C = np.array([lin(straight(f, M[f], b, k)).reshape(-1, 3).mean(0)[::-1] for f in range(n)]); ref = np.median(C[max(0, at - 2):at + 3], 0); rgb = C / np.maximum(ref, 2e-4); Y = C @ (.2126, .7152, .0722); usual = np.percentile(Y, 70); g = Y / max(Y[max(0, at - 2):at + 3].mean(), 2e-4)
    low = float(np.percentile(Y, 1)); off, on = [], Y < (usual + low) / 2 if low < .72 * usual else np.zeros(n, bool)
    for f in np.flatnonzero(on):
        if off and f == off[-1][1] + 1: off[-1][1] = int(f)
        else: off.append([int(f), int(f)])
    rest = Y[~on] / usual; flick = float((rest - gaussian_filter1d(rest, 8, mode="nearest")).std()); out.setdefault("light", {})[name] = dict(gain=r5(g, 4), rgb=np.round(rgb, 4).tolist(), color=r5(np.median(C, 0) / max(np.median(C, 0).max(), 1e-4), 3), box=b, off=off, flicker=round(flick, 4)); show.append((f"light {name}", g, [q[0] for q in off], (120, 220, 255)))
    print(f"light {name}: from x{g.min():.2f} to x{g.max():.2f} of frame {at}" + (f", off in frames {', '.join(f'{p}-{q}' for p, q in off)}" if off else "") + f", it flickers {flick * 100:.1f} %")


# ---------------------------------------------------------------- smoke, steam, water
dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
for name, b in J.get("flow", {}).items():
    k = min(1.0, 260 / max((b[2] - b[0]) * W, (b[3] - b[1]) * H)); P = [cv2.cvtColor(straight(f, S[f], b, k), cv2.COLOR_BGR2GRAY) for f in range(n)]; back = np.percentile(np.stack(P[:: max(1, n // 40)]), 15, 0); v = []
    for f in range(n - 1): F = dis.calc(P[f], P[f + 1], None) / k; w = np.clip(P[f] - back - 4, 0, 60) * np.clip(np.linalg.norm(F, axis=-1) - .15, 0, 2); v.append((F * w[..., None]).sum((0, 1)) / max(w.sum(), 1e-3) if w.sum() > 30 else np.full(2, np.nan))
    v = np.array(v + v[-1:]); good = np.isfinite(v[:, 0]); m = np.median(v[good], 0) if good.any() else np.zeros(2); amount = np.array([np.clip(p - back - 4, 0, None).mean() for p in P]) / 255; sp = float(np.hypot(*m)); out.setdefault("flow", {})[name] = dict(u=round(float(m[0] / W * fps), 4), v=round(float(m[1] / H * fps), 4), box=b, amount=r5(gaussian_filter1d(amount, 1.5), 4)); show.append((f"flow {name}, how much there is", gaussian_filter1d(amount, 1.5), [], (190, 190, 190)))
    print(f"flow {name}: {sp:.1f} px per frame, {-m[1] / H * fps:+.3f} picture heights per second upwards, {m[0] / W * fps:+.3f} widths to the right")


# ---------------------------------------------------------------- the camera, with the depth of the plate
def mesh(path):
    """points of a .glb in the axes of OpenCV: x right, y down, z forward"""
    raw = open(path, "rb").read(); ln = struct.unpack_from("<I", raw, 12)[0]; g = json.loads(raw[20:20 + ln]); body = raw[28 + ln:]; P = []
    for m in g["meshes"]:
        for q in m["primitives"]: c = g["accessors"][q["attributes"]["POSITION"]]; v = g["bufferViews"][c["bufferView"]]; P.append(np.frombuffer(body, "<f4", c["count"] * 3, v.get("byteOffset", 0) + c.get("byteOffset", 0)).reshape(-1, 3))
    return np.concatenate(P) * (1, -1, -1)


if "camera" in J:
    c = J["camera"]; c["glb"] = here(c["glb"]); X = mesh(c["glb"]); side = os.path.splitext(c["glb"])[0] + "_cam.json"; fov = c.get("fov") or json.load(open(side))["fov_deg"]["horizontal"]; F = .5 * W / math.tan(math.radians(fov) / 2); K = np.array([[F, 0, W / 2], [0, F, H / 2], [0, 0, 1.]]); X = X[X[:, 2] > .05]; st = 4

    def depth(R, t):
        """nearest point of the plate in every cell of the picture, seen from a camera"""
        q = X @ R.T + t; q, src = q[q[:, 2] > .05], X[q[:, 2] > .05]; u = ((q[:, 0] / q[:, 2] * F + W / 2) / st).astype(int); v = ((q[:, 1] / q[:, 2] * F + H / 2) / st).astype(int); ok = (u >= 0) & (v >= 0) & (u < W // st) & (v < H // st); o = np.argsort(-q[ok, 2]); D = np.full((H // st, W // st), -1); D[v[ok][o], u[ok][o]] = np.flatnonzero(ok)[o]; z = np.where(D >= 0, q[D, 2], np.nan); return D, z, src

    D, z, src = depth(np.eye(3), np.zeros(3)); i = np.clip((q0 / st).astype(int), 0, (W // st - 1, H // st - 1)); hit = D[i[:, 1], i[:, 0]]; z = np.nan_to_num(z, nan=0).astype(np.float32); jump = (cv2.dilate(z, np.ones((3, 3))) - cv2.erode(z, np.ones((3, 3))))[i[:, 1], i[:, 0]]; far = z[i[:, 1], i[:, 0]]; good = (hit >= 0) & (jump < .08 * np.maximum(far, .1)); P0 = src[np.maximum(hit, 0)].astype(float)      # not on an edge: there the depth is a coin toss
    apart = float(np.median(np.linalg.norm(P0[good][:, :2] / P0[good][:, 2:] * F + (W / 2, H / 2) - q0[good], axis=1))) if good.any() else 99
    if good.sum() < 20 or apart > 6: raise SystemExit(f"camera: the .glb and the picture do not match ({good.sum()} points, {apart:.0f} px apart). It has to come from a plate with the same framing as the video, and with that fov")
    unit_ = float(np.median(P0[good][:, 2])); X = np.stack([(q0[:, 0] - W / 2) * P0[:, 2] / F, (q0[:, 1] - H / 2) * P0[:, 2] / F, P0[:, 2]], 1); pose = {at: np.zeros(7)}; err = np.zeros(n); weak = []      # pose = turn (radians), place (in units of the usual depth) and zoom (logarithm)
    def seen_by(x, X_): k = K.copy(); k[0, 0] = k[1, 1] = F * math.exp(x[6]); return cv2.projectPoints(X_, x[:3], x[3:6] * unit_, k, None)[0][:, 0]

    for f in order[1:]:                                                   # the camera that puts every point where it is seen; what the points do not decide stays as in the frame before
        x0 = pose[before(f)]; i, r = seen[f]; ok = good[i]; i, r = i[ok], r[ok]; pose[f] = x0
        if len(i) < 15 or f in lost: weak.append(f); continue
        pick = np.random.default_rng(f).permutation(len(i))[:400]; i, r = i[pick], r[pick]; x = least_squares(lambda x: np.r_[(seen_by(x, X[i]) - r).ravel(), (x - x0) * F * .02 * math.sqrt(len(r))], x0, loss="soft_l1", f_scale=1.0, x_scale=1 / F, max_nfev=12).x; pose[f] = x; err[f] = np.median(np.linalg.norm(seen_by(x, X[i]) - r, axis=1))
    if weak and len(weak) < n - 2: k = [f for f in range(n) if f not in weak]; Q = np.array([pose[f] for f in k]); pose = {f: np.array([np.interp(f, k, Q[:, c]) for c in range(7)]) for f in range(n)}
    zoom = np.exp([pose[f][6] for f in range(n)]); pose = {f: (x[:3], x[3:6] * unit_) for f, x in pose.items()}
    ax = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0.]]); loc, rot = [], []      # Blender: x right, y forward, z up
    for f in range(n): r, t = pose[f]; R = cv2.Rodrigues(r)[0]; loc.append(ax.T @ (-R.T @ t)); rot.append(cv2.Rodrigues(ax.T @ R.T @ ax)[0][:, 0])
    sm = float(c.get("smooth", 2.0)); loc, rot = [gaussian_filter1d(np.array(q), sm, axis=0, mode="nearest") if sm else np.array(q) for q in (loc, rot)]; zoom = gaussian_filter1d(zoom, sm, mode="nearest") if sm else zoom; loc -= loc[at]; rot -= rot[at]; zoom /= zoom[at]; near = unit_; go = np.linalg.norm(loc, axis=1).max(); still = drift < 1.5 and go < .02 * near and abs(zoom - 1).max() < .004
    out["camera"] = dict(loc=r5(loc), rot=r5(np.degrees(rot), 4), zoom=r5(zoom), error_px=r5(err, 2), fov=round(fov, 3), depth=round(near, 4), still=bool(still)); [show.append((f"camera {k}, metres", loc[:, i], [], col)) for i, (k, col) in enumerate((("to the right", (110, 110, 255)), ("forwards", (110, 255, 110)), ("up", (255, 130, 110))))]
    print(f"camera: " + ("still" if still else f"it goes {loc[-1][0]:+.3f} m right, {loc[-1][1]:+.3f} m forwards, {loc[-1][2]:+.3f} m up, and turns {np.degrees(np.linalg.norm(rot[-1])):.2f} degrees and zooms x{zoom[-1]:.3f}; it misses the points of the plate by {np.median(err[1:]):.2f} px" if n > 1 else "") + (f"   {len(weak)} frames with the background hidden go from the one before to the one after" if weak else ""))


# ---------------------------------------------------------------- the file and a picture to look at
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); json.dump(out, open(a.out, "w"), ensure_ascii=False); wide, row = 1500, 116; cv = lambda t, p, s=.5, c=(230, 230, 230): cv2.putText(sheet, str(t), p, cv2.FONT_HERSHEY_SIMPLEX, s, c, 1, cv2.LINE_AA)
fr = np.linspace(0, n - 1, 8).round().astype(int); tw = wide // 8; th = round(tw * H / W); sheet = np.full((th + 24 + row * len(show), wide, 3), 26, np.uint8)
for i, f in enumerate(fr):
    im = V[f].copy()
    for (t, k), b in boxes.items():
        M = turned(f, np.array(J["swing"][k]["pivot"]) * size, -swings[k][f]) if k in swings else S[f]; cv2.polylines(im, [apply(M, corners(b)).round().astype(np.int32)], True, {"light": (120, 220, 255), "swing": (255, 190, 90), "flow": (200, 200, 200)}[t], max(2, W // 250), cv2.LINE_AA)
        if t == "swing": cv2.circle(im, tuple(int(q) for q in apply(M, [np.array(J["swing"][k]["pivot"]) * size])[0]), max(4, W // 90), (90, 255, 90), -1)
    sheet[:th, i * tw:i * tw + tw] = cv2.resize(im, (tw, th), interpolation=cv2.INTER_AREA); cv(f, (i * tw + 5, 16), .5, (0, 255, 255))
for i, (t, y, marks, col) in enumerate(show):
    y = np.asarray(y, float); lo, hi = float(np.nanmin(y)), float(np.nanmax(y)); lo, hi = (lo, hi) if hi - lo > 1e-6 else (lo - 1, hi + 1); y0 = th + 24 + i * row; X_ = lambda f: int(f / max(n - 1, 1) * (wide - 1)); Y_ = lambda v: int(y0 + row - 12 - (v - lo) / (hi - lo) * (row - 40)); [cv2.line(sheet, (X_(m), y0 + 18), (X_(m), y0 + row - 8), (90, 160, 90), 1) for m in marks]
    cv2.polylines(sheet, [np.array([(X_(f), Y_(v)) for f, v in enumerate(y)], np.int32)], False, col, 2, cv2.LINE_AA); cv(f"{t}   {lo:.3g} to {hi:.3g}" + (f"   marks at {marks}" if marks else ""), (6, y0 + 12), .45)
pic = os.path.splitext(a.out)[0] + ".jpg"; cv2.imwrite(pic, sheet, [cv2.IMWRITE_JPEG_QUALITY, 90]); print(a.out, pic)
