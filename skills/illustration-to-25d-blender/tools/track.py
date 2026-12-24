#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy"]
# ///
"""Follow parts of a character through the reference video with SAM3 (ComfyUI) and measure them in every frame.

  track.py video.mp4 --part head=0.52,0.27,0.22,0.16 [--part body=...] [--at 0] --out analisis/track.json [--sheet analisis/track.jpg]

A part is a box x,y,w,h in fractions of the frame, drawn around it in frame --at (use the clearest frame; tracking runs both ways).
JSON, per part and frame, in fractions of the frame (y down): cx cy w h area angle seen. "smooth" has the same curves without jitter.
The sheet shows the masks over the video: always look at it before using the numbers.
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np
from scipy.ndimage import gaussian_filter1d, label
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy as c
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("video"); p.add_argument("--part", action="append", required=True); p.add_argument("--at", type=int, default=0)
p.add_argument("--out", required=True); p.add_argument("--sheet"); p.add_argument("--smooth", type=float, default=1.6); a = p.parse_args()
W, H, N = map(int, subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries", "stream=width,height,nb_read_packets", "-of", "csv=p=0", a.video],
                                  capture_output=True, text=True).stdout.strip().strip(",").split(","))
tmp = tempfile.mkdtemp(); ff = lambda *x: subprocess.run(["ffmpeg", "-v", "error", "-y", *x], check=True)
runs = [("f", a.at, N, "")] + ([("b", 0, a.at + 1, ",reverse")] if a.at else [])     # forwards from the marked frame, and backwards
clips = {}
for k, s, e, extra in runs:
    clips[k] = f"{tmp}/{k}.mp4"; ff("-i", a.video, "-vf", f"trim=start_frame={s}:end_frame={e},setpts=PTS-STARTPTS{extra}", "-an", "-crf", "12", clips[k])
g = c.Graph(); names = []
g.add("m", "UNETLoader", unet_name=c.pick("UNETLoader", "unet_name", "sam3"), weight_dtype="default")
for k, path in clips.items():
    g.add("v" + k, "LoadVideo", file=c.upload(path)); g.add("c" + k, "GetVideoComponents", video=["v" + k, 0])
    g.add("one" + k, "ImageFromBatch", image=["c" + k, 0], batch_index=0, length=1)
for s in a.part:
    n, b = s.split("="); x, y, w, h = map(float, b.split(",")); names.append(n)
    for k in clips:
        g.add(f"d{n}{k}", "SAM3_Detect", model=["m", 0], image=["one" + k, 0], threshold=.5, refine_iterations=2, individual_masks=False,
              bboxes={"x": round(x * W), "y": round(y * H), "width": round(w * W), "height": round(h * H)})
        g.add(f"t{n}{k}", "SAM3_VideoTrack", images=["c" + k, 0], model=["m", 0], initial_mask=[f"d{n}{k}", 0], detection_threshold=.5, max_objects=1, detect_interval=1)
        g.add(f"k{n}{k}", "SAM3_TrackToMask", track_data=[f"t{n}{k}", 0], object_indices=""); g.add(f"i{n}{k}", "MaskToImage", mask=[f"k{n}{k}", 0])
        g.add(f"cv{n}{k}", "CreateVideo", images=[f"i{n}{k}", 0], fps=24); g.add(f"s{n}{k}", "SaveVideo", video=[f"cv{n}{k}", 0], filename_prefix="25d/track", format="mp4", codec="h264")
o = c.run(g)


def read(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
    return np.frombuffer(r, np.uint8).reshape(-1, H, W) > 127


out = {"video": os.path.basename(a.video), "size": [W, H], "frames": N, "fps": 24, "parts": {}, "smooth": {}}; masks = {}
yy, xx = np.mgrid[0:H, 0:W]
for n in names:
    got = {k: read(c.fetch(c.files(o, f"s{n}{k}")[0], f"{tmp}/{n}{k}.mp4")) for k in clips}
    M = np.concatenate([got["b"][::-1][:-1], got["f"]]) if a.at else got["f"]; masks[n] = M[:N]; r = {q: [] for q in ("cx", "cy", "w", "h", "area", "angle", "seen")}
    for m in M[:N]:
        l, k = label(m)
        if k > 1: m = l == 1 + np.argmax(np.bincount(l.ravel())[1:])
        ok = m.sum() > 30; r["seen"].append(bool(ok))
        if not ok: [r[q].append(None) for q in ("cx", "cy", "w", "h", "area", "angle")]; continue
        x, y = xx[m], yy[m]; x0, x1, y0, y1 = *np.percentile(x, (.5, 99.5)), *np.percentile(y, (.5, 99.5)); u, v = x - x.mean(), y - y.mean()
        for q, z in dict(cx=x.mean() / W, cy=y.mean() / H, w=(x1 - x0) / W, h=(y1 - y0) / H, area=m.mean(), angle=np.degrees(.5 * np.arctan2(2 * (u * v).mean(), (u * u).mean() - (v * v).mean()))).items(): r[q].append(round(float(z), 5))
    out["parts"][n] = r; out["smooth"][n] = {}
    for q in ("cx", "cy", "w", "h", "area"):
        v = np.array([np.nan if z is None else z for z in r[q]]); i = np.arange(len(v)); good = ~np.isnan(v)
        out["smooth"][n][q] = np.round(gaussian_filter1d(np.interp(i, i[good], v[good]), a.smooth, mode="nearest"), 5).tolist()
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); json.dump(out, open(a.out, "w"))
print(a.out); 
for n in names:
    s = out["smooth"][n]; print(f"{n}: seen in {sum(out['parts'][n]['seen'])}/{N}"); [print(f"  f{f:3d}  cx {s['cx'][f]:.3f}  cy {s['cy'][f]:.3f}  w {s['w'][f]:.3f}  h {s['h'][f]:.3f}  area {s['area'][f]:.4f}") for f in range(0, N, 12)]
if a.sheet:
    pick = np.linspace(0, N - 1, 16).round().astype(int); raw = subprocess.run(["ffmpeg", "-v", "error", "-i", a.video, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    V = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)[pick].astype(np.float32); col = [(0, 255, 120), (255, 200, 0), (0, 170, 255), (255, 0, 255)]
    for j, n in enumerate(names): V = np.where(masks[n][pick][..., None], V * .5 + np.array(col[j % 4]) * .5, V)
    S = V.reshape(2, 8, H, W, 3).transpose(0, 2, 1, 3, 4).reshape(2 * H, 8 * W, 3).astype(np.uint8)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{8 * W}x{2 * H}", "-i", "-", "-vf", "scale=1920:-1", a.sheet], input=S.tobytes(), check=True); print(a.sheet)
