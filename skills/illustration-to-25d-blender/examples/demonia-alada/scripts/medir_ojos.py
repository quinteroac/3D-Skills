# /// script
# dependencies = ["numpy", "scipy"]
# ///
"""Sigue los dos ojos rojos por todo el video: uv run -q --script scripts/medir_ojos.py  -> analisis/ojos.json (fracciones del cuadro)"""
import json, subprocess, numpy as np
from scipy.ndimage import gaussian_filter1d
W, H = 768, 1376
V = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", "video/h3.mp4", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout, np.uint8).reshape(-1, H, W, 3).astype(np.float32)
yy, xx = np.mgrid[0:H, 0:W]
def find(im, x, y, r):
    x0, x1, y0, y1 = int(max(x - r, 0)), int(min(x + r, W)), int(max(y - r, 0)), int(min(y + r, H)); c = im[y0:y1, x0:x1]
    w = np.clip(c[..., 0] - 170, 0, None) * np.clip((c[..., 0] - c[..., 1:].max(-1) - 60) / 60, 0, 1); w = w ** 2 * np.exp(-((xx[y0:y1, x0:x1] - x) ** 2 + (yy[y0:y1, x0:x1] - y) ** 2) / (2 * (r * .55) ** 2))
    return ((w * xx[y0:y1, x0:x1]).sum() / w.sum(), (w * yy[y0:y1, x0:x1]).sum() / w.sum(), w.sum()) if w.sum() > 0 else (x, y, 0)
def go(a, b, frames):
    out = {}; pa = pb = None
    for f in frames:
        d = np.hypot(b[0] - a[0], b[1] - a[1]); va, vb = (np.subtract(a, pa) if pa else (0, 0)), (np.subtract(b, pb) if pb else (0, 0)); qa, qb = a, b
        for r in (.62, .45, .4): A = find(V[f], a[0] + va[0] * (r == .62), a[1] + va[1] * (r == .62), r * d); B = find(V[f], b[0] + vb[0] * (r == .62), b[1] + vb[1] * (r == .62), r * d); a, b = A[:2], B[:2]
        pa, pb = qa, qb; out[f] = (*a, *b)
    return out
n = len(V); start = go((.4609 * W, .364 * H), (.6073 * W, .3823 * H), range(82, n)); back = go((.4609 * W, .364 * H), (.6073 * W, .3823 * H), range(82, -1, -1)); D = {**start, **back}
M = np.array([D[f] for f in range(n)]); S = gaussian_filter1d(M, 1.2, axis=0, mode="nearest")
d = np.hypot(S[:, 2] - S[:, 0], S[:, 3] - S[:, 1]); out = dict(u=((S[:, 0] + S[:, 2]) / 2 / W).round(5).tolist(), v=((S[:, 1] + S[:, 3]) / 2 / H).round(5).tolist(), dist=(d / W).round(5).tolist(), ang=np.degrees(np.arctan2(S[:, 3] - S[:, 1], S[:, 2] - S[:, 0])).round(3).tolist())
json.dump(out, open("analisis/ojos.json", "w"))
for f in list(range(0, n, 8)) + [n - 1]: print(f, [out[k][f] for k in out])
c = V.copy()
for f in range(n):
    for x, y in ((M[f, 0], M[f, 1]), (M[f, 2], M[f, 3])): x, y = int(np.clip(x, 8, W - 9)), int(np.clip(y, 8, H - 9)); c[f, y - 8:y + 8, x - 1:x + 1] = (0, 255, 0); c[f, y - 1:y + 1, x - 8:x + 8] = (0, 255, 0)
pick = np.linspace(0, n - 1, 16).round().astype(int); crops = []
for f in pick:
    r = int(max(d[f] * 1.3, 40)); cx, cy = int((M[f, 0] + M[f, 2]) / 2), int((M[f, 1] + M[f, 3]) / 2); y0, x0 = max(0, min(cy - r, H - 2 * r)), max(0, min(cx - r, W - 2 * r)); q = c[f, y0:y0 + 2 * r, x0:x0 + 2 * r]; i = (np.arange(240) * q.shape[0] / 240).astype(int); j = (np.arange(240) * q.shape[1] / 240).astype(int); crops.append(q[i][:, j])
s = np.array(crops).reshape(2, 8, 240, 240, 3).transpose(0, 2, 1, 3, 4).reshape(480, 1920, 3).astype(np.uint8); subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x480", "-i", "-", "analisis/ojos.jpg"], input=s.tobytes())
