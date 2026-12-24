#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "opencv-python-headless"]
# ///
"""Follows two points of a face (normally the eyes) through the whole video: position, size and tilt of the head for every frame.

  pins.py video.mp4 --at 83 --a .461,.364 --b .607,.382 --out analisis/ojos.json

--at      frame, counted from 0, where both points are easy to see. Read them there with grid.py: fractions of the width and height.
--smooth  frames of smoothing (1.2)
Output: {"u","v" = middle point, "dist" = distance between the points in picture WIDTHS, "ang" = degrees, clockwise} with one value per
frame, and a picture next to the JSON with the points drawn on 16 frames. Look at it: a wrong track shows at once."""
import argparse, json, os
import cv2, numpy as np
from scipy.ndimage import gaussian_filter1d
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = ap.add_argument
xy = lambda s: tuple(map(float, s.split(",")))
A("video"); A("--at", type=int, required=True); A("--a", type=xy, required=True); A("--b", type=xy, required=True); A("--out", required=True); A("--smooth", type=float, default=1.2); a = ap.parse_args()
cap = cv2.VideoCapture(a.video); V = []
while True:
    ok, f = cap.read()
    if not ok: break
    V.append(f)
G = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in V]; n = len(V); H, W = G[0].shape; size = (W, H)
N = 200; C0 = np.array([[N * .32, N * .42], [N * .68, N * .42]])                      # where the points sit in the normalised head patch
three = lambda p: np.vstack([p, p[0] + (p[1] - p[0]) @ np.array([[0, 1], [-1, 0]])]).astype(np.float32)       # third corner of the square: fixes the turn
to_patch = lambda p: cv2.getAffineTransform(three(p), three(C0)); patch = lambda f, p: cv2.warpAffine(G[f], to_patch(p), (N, N), flags=cv2.INTER_AREA, borderMode=cv2.BORDER_REPLICATE)
move = lambda M, p: p @ M[:, :2].T + M[:, 2]


def step(f, g, p):
    """points p in frame f -> same points in frame g, from every detail of the head that both frames share"""
    c, d = p.mean(0), np.linalg.norm(p[1] - p[0]); m = np.zeros_like(G[f]); cv2.ellipse(m, (int(c[0]), int(c[1] + .15 * d)), (int(1.15 * d), int(1.35 * d)), 0, 0, 360, 255, -1)
    q = cv2.goodFeaturesToTrack(G[f], 300, .005, max(2, d / 25), mask=m)
    if q is None or len(q) < 8: return p
    win = (int(np.clip(d / 2.5, 11, 45)) | 1,) * 2; o = dict(winSize=win, maxLevel=4); r, s1, _ = cv2.calcOpticalFlowPyrLK(G[f], G[g], q, None, **o); b, s2, _ = cv2.calcOpticalFlowPyrLK(G[g], G[f], r, None, **o)
    k = (s1[:, 0] > 0) & (s2[:, 0] > 0) & (np.linalg.norm(b - q, axis=2)[:, 0] < 1.0)
    if k.sum() < 8: return p
    M, _ = cv2.estimateAffinePartial2D(q[k], r[k], ransacReprojThreshold=max(1.0, d * .015)); return p if M is None else move(M, p)


def refine(g, p, keys):
    """removes drift: lines the head up with an earlier patch that looks alike"""
    best = (.55, p)
    for K in keys:
        try: cc, M = cv2.findTransformECC(K, patch(g, p), np.eye(2, 3, dtype=np.float32), cv2.MOTION_AFFINE, (3, 40, 1e-4), None, 5)
        except cv2.error: continue
        q = move(cv2.invertAffineTransform(to_patch(p)), move(M, C0))
        if cc > best[0] and np.linalg.norm(q - p, axis=1).max() < .12 * np.linalg.norm(p[1] - p[0]): best = (cc, q)
    return best


start = np.array([a.a, a.b]) * size; D = {a.at: start}; score = {a.at: 1.0}
for way in (range(a.at + 1, n), range(a.at - 1, -1, -1)):
    p, prev, keys = start, a.at, [patch(a.at, start)]
    for f in way:
        p = step(prev, f, p); score[f], p = refine(f, p, [keys[0], keys[-1]]); D[f] = p; prev = f
        if abs(f - a.at) % 12 == 0: keys.append(patch(f, p))
M = np.array([D[f] for f in range(n)]).reshape(n, 4); X = gaussian_filter1d(M, a.smooth, axis=0, mode="nearest") if a.smooth else M; dx, dy = X[:, 2] - X[:, 0], X[:, 3] - X[:, 1]
out = dict(u=((X[:, 0] + X[:, 2]) / 2 / W).round(5).tolist(), v=((X[:, 1] + X[:, 3]) / 2 / H).round(5).tolist(), dist=(np.hypot(dx, dy) / W).round(5).tolist(), ang=np.degrees(np.arctan2(dy, dx)).round(3).tolist())
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); json.dump(out, open(a.out, "w")); T = []
for f in np.linspace(0, n - 1, 16).round().astype(int):
    q = M[f].reshape(2, 2); d = np.linalg.norm(q[1] - q[0]); r = max(d * 1.4, 30); c = q.mean(0); m = np.float32([[120 / r, 0, 120 - c[0] * 120 / r], [0, 120 / r, 120 - c[1] * 120 / r]]); t = cv2.warpAffine(V[f], m, (240, 240))
    for z in q: cv2.drawMarker(t, tuple(int(i) for i in move(m, z[None])[0]), (0, 255, 0), cv2.MARKER_CROSS, 16, 2)
    cv2.putText(t, str(f), (6, 20), 0, .6, (0, 255, 255), 2); T.append(t)
pic = os.path.splitext(a.out)[0] + ".jpg"; cv2.imwrite(pic, np.vstack([np.hstack(T[:8]), np.hstack(T[8:])])); low = [f for f in range(n) if score[f] <= .55]
print(f"{n} frames   distance {out['dist'][0]:.4f} -> {out['dist'][-1]:.4f} of the width   {a.out}  {pic}" + (f"\nframes without a sure match, check them: {low}" if low else ""))
