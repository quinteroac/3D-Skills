#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "opencv-python-headless"]
# ///
"""Finds changes of drawing that are seen as a cut.

  cuts.py render.mp4 [--ref h3.mp4] [--poses analisis/movimiento.npz] [--limit 1.5]

Between two frames it takes away everything that is motion (optical flow) and measures what is left on the character: new shapes that
appeared from nowhere. A frame is reported when that is --limit times what the frames around it have. --ref prints the same measure for
the video, and ignores the places where the video changes just as much (a fast wing beat). --poses (output of flow.py) tells where the character is; without it the whole picture is measured. Exit code 1 if there are cuts."""
import argparse, sys
from concurrent.futures import ThreadPoolExecutor
import cv2, numpy as np
from scipy.ndimage import maximum_filter1d, median_filter
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = ap.add_argument
A("render"); A("--ref"); A("--poses"); A("--limit", type=float, default=1.5); a = ap.parse_args(); W = 384


def read(p):
    c, V = cv2.VideoCapture(p), []
    while True:
        ok, f = c.read()
        if not ok: return V
        V.append(cv2.resize(f, (W, round(W * f.shape[0] / f.shape[1])), interpolation=cv2.INTER_AREA))


def masks(n, H):
    if not a.poses: return [np.ones((H, W), bool)] * n
    z = np.load(a.poses); M = [np.zeros((H, W), np.uint8) for _ in range(n)]
    for k in z["names"]:
        P, (s, e) = z[f"{k}_pos"], z[f"{k}_span"]
        for f in range(s, min(e + 1, n)): cv2.fillConvexPoly(M[f], cv2.convexHull((P[f - s].reshape(-1, 2) * (W, H)).astype(np.float32)).astype(np.int32), 1)
    return [m > 0 for m in M]


def left(V):
    H = V[0].shape[0]; G = [cv2.cvtColor(v, cv2.COLOR_BGR2GRAY) for v in V]; M = masks(len(V), H); gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    def one(f):
        r = []
        for x, y in ((f, f + 1), (f + 1, f)):
            d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM).calc(G[x], G[y], None); w = cv2.remap(V[y], gx + d[..., 0], gy + d[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            r.append(np.abs(cv2.GaussianBlur(w, (0, 0), 1.2).astype(float) - cv2.GaussianBlur(V[x], (0, 0), 1.2)).max(-1)[M[x]].mean())
        return np.mean(r)
    with ThreadPoolExecutor(8) as ex: return np.array(list(ex.map(one, range(len(V) - 1))))


E = left(read(a.render)); R = left(read(a.ref)) if a.ref else None; base = np.maximum(median_filter(E, 17, mode="nearest"), .8); bad = E > a.limit * base
if R is not None: n = min(len(E), len(R)); bad[:n] &= E[:n] > 1.3 * maximum_filter1d(R[:n], 5)                    # the video changes as much there: fast motion, not a cut
for i, e in enumerate(E): print(f"{i:4d} -> {i + 1:<4d} {e:5.1f}" + (f"  video {R[i]:5.1f}" if R is not None and i < len(R) else "") + f"  {'#' * int(e * 4)}{'   <-- CUT' if bad[i] else ''}")
print(f"\nworst {(E / base).max():.2f} times its surroundings, at frame {(E / base).argmax()} (frames from 0)" + (f"; in the video {(R / np.maximum(median_filter(R, 17, mode='nearest'), .8)).max():.2f}" if R is not None else "") + f"\n{'cuts at ' + str(np.flatnonzero(bad).tolist()) if bad.any() else 'no cuts'}"); sys.exit(int(bad.any()))
