#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "opencv-python-headless"]
# ///
"""Sheets of drawings on green -> the pieces of scenery, each one a cut-out with its margin of paper.

  cutouts.py things sheet.png --names palm,hut,crab --out capas [--rows 2] [--scale 1.6]        separate drawings: one file each, named from left to right, row by row
  cutouts.py strip  street.png --name street_a --out capas [--scale 1.5]                         a row of houses, trees... it finds the gaps, so that each house can move on its own
  cutouts.py far    skyline.png --name skyline --out capas                                       a distant landscape on white, not on green: the white becomes pure, to be multiplied
  cutouts.py table  capas analisis/mesa.jpg [--color "#bed7c8"]                                  all of them on a colour, to look at the edges

--lift .1: clearer colours;  --ink "#4f4f5c": a softer black, for what is behind;  --halo 6: width of the margin of paper, 0 without it.
capas/capas.json keeps the size of each one, where it touches the ground (base) and the gaps of the strips (cuts): film.py and the film read it from there."""
import argparse, glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, numpy as np, green


def read(f):
    im = cv2.imread(f, -1)
    if im is None: raise SystemExit(f"{f} is not a picture that can be read")
    return im if im.dtype == np.uint8 else (im / 257).astype(np.uint8)


def things(a):
    c, A = green.key(read(a.src), a.scale, lift=a.lift, ink=a.ink); names = [n.strip() for n in a.names.split(",") if n.strip()] if a.names else []; H = A.shape[0]; r = max(3, round(H / 160)); near = cv2.dilate((A > .4).astype(np.uint8), np.ones((r, r)))
    n, lab, st, ce = cv2.connectedComponentsWithStats(near); ids = [i for i in range(1, n) if st[i, 4] > a.least * A.size]; ids.sort(key=lambda i: (int(ce[i][1] / (H / a.rows)), ce[i][0])); out = {}; stem = os.path.splitext(os.path.basename(a.src))[0]
    for j, i in enumerate(ids):
        x, y, w, h = st[i, :4]; m = a.halo + 4; q = np.where(lab == i, A, 0); q = np.pad(q[y:y + h, x:x + w], m); k = np.pad(c[y:y + h, x:x + w], ((m, m), (m, m), (0, 0)), mode="edge"); name = names[j] if j < len(names) else f"{stem}_{j}"
        if name == "-": continue
        green.save(f"{a.out}/{name}.webp", green.paper(k, q, a.halo)); ys = np.where((q > .5).any(1))[0]; out[name] = dict(w=q.shape[1], h=q.shape[0], base=int(ys[-1])); print(f"  {name:14} {q.shape[1]}x{q.shape[0]}")
    green.note(a.out, **out)
    if names and len(ids) != len(names): print(f"{len(names)} names and {len(ids)} drawings found: look at them with `table`. Two that touch are taken for one; a loose piece counts as another ('-' in --names leaves it out)")


def strip(a):
    c, A = green.key(read(a.src), a.scale, lift=a.lift, ink=a.ink); f = (A > .5).mean(1); ys = np.where(f > .004)[0]; y0, y1 = max(0, ys[0] - 14), ys[-1] + 3; full = np.where(f > .5)[0]; base = full[-1] if len(full) else ys[-1]; c, A = c[y0:y1 + 1], A[y0:y1 + 1]; W = A.shape[1]
    col = (A > .5).mean(0); cuts, x, least = [0], W // 48, W // 48
    while x < W - least:
        if col[x] < .05:
            z = x
            while z < W - 1 and col[z] < .05: z += 1
            cuts.append((x + z) // 2); x = z + least
        else: x += 1
    cuts.append(W); green.save(f"{a.out}/{a.name}.webp", green.paper(c, A, a.halo)); green.note(a.out, **{a.name: dict(w=W, h=A.shape[0], base=int(base - y0), cuts=[int(q) for q in cuts])}); print(f"  {a.name}  {W}x{A.shape[0]}, {len(cuts) - 1} pieces")


def far(a):
    f = green.big(read(a.src)[..., :3].astype(np.float32) / 255, a.scale); w = np.percentile(f.reshape(-1, 3), 93, axis=0) if not a.color_ok else np.ones(3); f = (f / w).clip(0, 1); green.save(f"{a.out}/{a.name}.webp", f); green.note(a.out, **{a.name: dict(w=f.shape[1], h=f.shape[0], base=f.shape[0])}); print(f"  {a.name}  {f.shape[1]}x{f.shape[0]}")


def table(a):
    bg = green.hexa(a.color); rows, x = [[]], 0
    for f in sorted(glob.glob(a.src + "/*.webp") + glob.glob(a.src + "/*.png")):
        im = green.over(cv2.imread(f, -1), bg); k = min(.36, 620 / im.shape[1]); im = (cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) * 255).clip(0, 255).astype(np.uint8).copy(); cv2.putText(im, os.path.splitext(os.path.basename(f))[0], (6, 18), 0, .55, (0, 0, 200), 1, cv2.LINE_AA)
        if x + im.shape[1] > 1900: rows.append([]); x = 0
        rows[-1].append(im); x += im.shape[1]
    out = []
    for r in filter(None, rows):
        R = np.empty((max(i.shape[0] for i in r), 1900, 3), np.uint8); R[:] = (bg * 255).astype(np.uint8); x = 0
        for i in r: R[:i.shape[0], x:x + i.shape[1]] = i; x += i.shape[1]
        out.append(R)
    if not out: raise SystemExit(f"there are no cut-outs in {a.src}")
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); cv2.imwrite(a.out, np.vstack(out)); print(a.out)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="do", required=True)
    for n in ("things", "strip", "far"):
        c = s.add_parser(n); c.add_argument("src"); c.add_argument("--out", required=True); c.add_argument("--scale", type=float, default={"things": 1.6, "strip": 1.5, "far": 1.0}[n])
        if n != "far": c.add_argument("--halo", type=int, default=6); c.add_argument("--lift", type=float, default=.08); c.add_argument("--ink")
        if n == "things": c.add_argument("--names"); c.add_argument("--rows", type=int, default=1); c.add_argument("--least", type=float, default=.0022, help="smallest drawing, as a share of the sheet")
        else: c.add_argument("--name", required=True)
        if n == "far": c.add_argument("--color-ok", action="store_true", help="a painted sky, not white: leave its colours as they are")
    c = s.add_parser("table"); c.add_argument("src"); c.add_argument("out"); c.add_argument("--color", default="#bed7c8"); a = p.parse_args(); globals()[a.do](a)
