#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "opencv-python-headless"]
# ///
"""A video of the character on green -> a loop with transparency that the film can repeat for ever. It also measures the feet, so that the ground moves exactly as they do.

  loop.py video/gato.mp4 capas/gato [--period 30] [--start 61] [--scale 2] [--halo 12] [--line "#23201f" --fill "#ece1df"]      a walk, a dance, a wave of the hand
  loop.py video/cara.mp4 capas/cara --whole [--from 0 --to 123]                                                                 a full picture, without green: a "clip" of the film
  loop.py ref/figura.png capas/figura        loop.py cuadros/ capas/zorro                                                       one drawing (it will only bob), or a folder of transparent PNG

It looks for the stretch that repeats best and avoids the ones where the video skips a frame (MiniMax H3 does it every 48). --period: frames of one cycle; without it, it is searched for.
--line and --fill: only for doodles of one ink and one colour; they fix the colours that the video washed out. --halo 0: no margin of paper.  --still: the character does not walk.
--flip: mirrored. --steps: how many feet land in a cycle (2; an animal on four legs, 4).
Writes 000.webp, 001.webp..., loop.json (frames, size, floor, head, how many pixels the foot moves back in a frame, in which frame it lands) and, next to the folder, <name>.jpg to look at."""
import argparse, glob, json, os
from concurrent.futures import ProcessPoolExecutor
import cv2, numpy as np
import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import green


def read(path):
    if os.path.isdir(path): return [cv2.imread(f, -1) for f in sorted(glob.glob(path + "/*.png") + glob.glob(path + "/*.webp"))], 24.0
    if path.lower().endswith((".png", ".jpg", ".jpeg", ".webp")): return [cv2.imread(path, -1)], 24.0
    c = cv2.VideoCapture(path); F = []
    while True:
        ok, f = c.read()
        if not ok: break
        F.append(f)
    if not F: raise SystemExit(f"{path}: no pictures can be read from it")
    return F, c.get(cv2.CAP_PROP_FPS) or 24.0


def slips(F, way=None):
    """frames in which the foot on the ground goes back about twice as much as usual: there the video skipped one"""
    E = []
    for f in F:
        q = f.astype(np.int16); m = q[..., 1] - np.maximum(q[..., 0], q[..., 2]); m = m < .45 * np.median(m[:8]); y = np.where(m.sum(1) > 3)[0]
        if not len(y): return np.zeros(len(F))
        x = np.where(m[max(0, y[-1] - round(.008 * len(m))):y[-1] + 1].any(0))[0]; E.append((x.min(), x.max()))
    d = np.diff(np.array(E, float), axis=0); near = d[(np.abs(d) > 1) & (np.abs(d) < .12 * F[0].shape[1])]
    if len(near) < len(F) / 3: return np.zeros(len(F))
    v = np.median(near[np.sign(near) == np.sign(np.median(near))]); r = d / v; return np.append(((r > 1.6) & (r < 2.7)).any(1), False).astype(float)


def best(F, period, start):
    """where it repeats best, without skipped frames; the shortest cycle that closes about as well as the best one"""
    h, w = F[0].shape[:2]; S = np.array([cv2.resize(cv2.cvtColor(f[..., :3], cv2.COLOR_BGR2GRAY), (120, round(120 * h / w)), interpolation=cv2.INTER_AREA) for f in F], np.float32); n = len(S); move = np.abs(np.diff(S, axis=0)).mean((1, 2)); usual = np.median(move) + 1e-6; slip = slips(F); by = {}
    if move.max() < .02: raise SystemExit("nothing moves in the video")
    for p in ([period] if period else range(12, min(80, n - 6))):
        for i in ([start] if start is not None else range(2, n - p - 1)):
            if i + p + 1 >= n: continue
            e = float(np.abs(S[i] - S[i + p]).mean() + .6 * np.abs(S[i + 1] - S[i + p + 1]).mean()) / usual; by.setdefault(p, []).append((e + .8 * slip[i:i + p].sum(), e, int(slip[i:i + p].sum()), i))
    if not by: raise SystemExit(f"the video has {n} frames, and a cycle of {period} from {start} does not fit")
    top = min(min(v)[0] for v in by.values()); p = min(q for q, v in by.items() if min(v)[0] <= top + .45); seen = []
    for r in sorted(by[p]):
        if all(abs(r[3] - q[3]) > 3 for q in seen): seen.append(r)
    print(f"a cycle of {p} frames.  " + ";  ".join(f"from {i}: join {e:.2f}" + (f", {j} skipped" if j else "") for _, e, j, i in seen[:5]) + "   (join: how much it changes where it closes; 1 = as between two frames)")
    _, e, j, i = seen[0]
    if e > 1.6: print("the loop will be seen to close: ask the video for a figure that stays in place, with the same picture as first and last frame")
    if j: print("the video skips a frame inside the loop: the foot will slide there. Another seed, or a longer video")
    return i, p


def one(job):
    f, o = job
    if o["flip"]: f = f[:, ::-1]
    c, a = green.key(f, o["scale"], o["line"], o["fill"]); return c, green.specks(a, 60 * o["scale"] ** 2 / 4)


def feet(A, steps):
    """how much the foot on the ground moves back per frame, and the frame in which the other one is flat on it"""
    n = len(A); low = [int(np.where((a > .6).any(1))[0].max()) for a in A]; band = max(4, round(.011 * A[0].shape[0])); E = []
    for a, b in zip(A, low): x = np.where((a[b - band + 1:b + 1] > .6).any(0))[0]; E.append((int(x.min()), int(x.max())))
    E = np.array(E, float); d = np.diff(np.vstack([E, E[:1]]), axis=0); small = np.abs(d) < .12 * A[0].shape[1]; m = d[small & (np.abs(d) > 1)]
    if len(m) < n / 3: return 0.0, 0, 0, 9.0
    way = np.sign(np.median(m)); side = 0 if way < 0 else 1; m = d[:, side][small[:, side] & (np.sign(d[:, side]) == way)]; v = np.median(m); good = m[np.abs(m - v) < .3 * abs(v)]; v = float(good.mean()); leap = [i for i in range(n) if -way * d[i - 1, side] > 3 * abs(v)]      # the back foot leaves: the front one is flat
    half = n / steps; ang = np.exp(2j * np.pi * np.array(leap) / half).mean() if leap else 1; contact = (np.angle(ang) / 2 / np.pi * half) % half; contact = int(contact + .5 + 1e-6); foot = float(np.mean([E[(contact + round(k * half)) % n].mean() for k in range(steps)])); return v, contact, foot, float(good.std() / abs(v))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = p.add_argument
    A("video"); A("out"); A("--period", type=int); A("--start", type=int); A("--scale", type=float, default=2.0); A("--halo", type=int, default=12); A("--line"); A("--fill"); A("--whole", action="store_true"); A("--from", dest="a", type=int, default=0); A("--to", dest="b", type=int); A("--still", action="store_true"); A("--flip", action="store_true"); A("--steps", type=int, default=2); a = p.parse_args()
    F, fps = read(a.video); os.makedirs(a.out, exist_ok=True); [os.remove(f) for f in glob.glob(a.out + "/[0-9][0-9][0-9].webp")]
    if a.whole:
        F = F[a.a:(a.b + 1) if a.b is not None else None]
        for j, f in enumerate(F): cv2.imwrite(f"{a.out}/{j:03d}.webp", f[:, ::-1] if a.flip else f, [cv2.IMWRITE_WEBP_QUALITY, 90])
        json.dump(dict(frames=len(F), fps=round(fps, 3), w=F[0].shape[1], h=F[0].shape[0], whole=True), open(a.out + "/loop.json", "w")); print(f"{a.out}: clip of {len(F)} frames at {fps:g}, {F[0].shape[1]}x{F[0].shape[0]}"); return
    made = os.path.isdir(a.video) or len(F) == 1; scale = 1.0 if made else a.scale; i, n = (0, len(F)) if made else best(F, a.period, a.start); o = dict(scale=scale, line=a.line, fill=a.fill, flip=a.flip)
    with ProcessPoolExecutor(4) as ex: K = list(ex.map(one, [(f, o) for f in F[i:i + n]]))
    M = np.max([q for _, q in K], 0); ys, xs = np.where(M > .4); m = a.halo + 14; y0, x0 = max(0, ys.min() - m), max(0, xs.min() - m); y1, x1 = min(M.shape[0], ys.max() + m + 1), min(M.shape[1], xs.max() + m + 1); K = [(c[y0:y1, x0:x1], q[y0:y1, x0:x1]) for c, q in K]; H, W = y1 - y0, x1 - x0
    edges = [n_ for n_, v in (("top", M[:3].max()), ("left", M[:, :3].max()), ("right", M[:, -3:].max()), ("bottom", M[-3:].max())) if v > .4 and not made]
    if edges: print(f"the figure touches the {' and the '.join(edges)} edge of the video: something of it may be cut")
    low = [int(np.where((q > .6).any(1))[0].max()) for _, q in K]; v, contact, foot, uneven = feet([q for _, q in K], a.steps) if n > 1 and not a.still else (0.0, 0, 0, 0); floor = round(float(np.mean(low))); head, mids = [], []
    for c, q in K:
        s = q > .6; rows = np.where(s.any(1))[0]; t, b = rows[0], rows[-1]; h = b - t; x = np.where(s[t:t + int(.22 * h)].any(0))[0]; head.append([int((x.min() + x.max()) / 2), int(t + .13 * h)]); z = np.where(s[t + int(.3 * h):t + int(.6 * h)])[1]; mids.append(np.median(z))
    ims = [green.paper(c, q, a.halo) for c, q in K]; [green.save(f"{a.out}/{j:03d}.webp", im, 95) for j, im in enumerate(ims)]; top = min(int(np.where((q > .6).any(1))[0][0]) for _, q in K)
    json.dump(dict(frames=n, fps=round(fps, 3), w=int(W), h=int(H), floor=floor, tall=floor - top, center=int(np.mean(mids)), head=head, speed=round(v, 2), contact=contact, foot=round(foot), steps=a.steps, source=[os.path.basename(os.path.normpath(a.video)), i]), open(a.out + "/loop.json", "w"))
    pick = ims[:: max(1, n // 8)][:9]; bg = np.array([.80, .88, .94], np.float32); s = np.hstack([green.over(q, bg) for q in pick]); jpg = os.path.normpath(a.out) + ".jpg"; k = min(1, 2300 / s.shape[1]); cv2.imwrite(jpg, (cv2.resize(s, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) * 255).astype(np.uint8))
    print(f"{a.out}: {n} frames of {W}x{H}, from frame {i} of the video   {jpg}"); walk = n > 1 and not a.still
    if walk and abs(v) > 1: print(f"it walks to the {'right' if v < 0 else 'left'}: the foot goes back {abs(v):.1f} px per frame (varies {uneven * 100:.0f} %), and lands in frame {contact}. One cycle = {a.steps} steps = {n} frames: with {a.steps} beats per cycle at {fps:g} fps, {60 * fps * a.steps / n:.4g} beats per minute")
    elif walk: print("no foot was found that moves back steadily: the world will stand still unless film.json says \"speed\"")


if __name__ == "__main__": main()
