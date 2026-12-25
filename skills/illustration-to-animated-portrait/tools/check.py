#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "pillow"]
# ///
"""Measures a finished portrait. A few seconds:

  check.py renders/name.mp4 [--scene renders/name.json] [--plan plan.json] [--bare analisis/bare.png --reference ref/original.png]

Length and frames; the loop closes; no sudden jumps outside the blinks; every row of the plan moves, and what must stay still does; the music is there, whole and
in time with the picture; and, with --bare (portrait.py --bare), the scene at rest is the drawing. It does not judge beauty: watch the video too.
A draft of render.py works too. --repeat N if the video has the loop N times. A video made with render.py --frame is checked without --plan: the boxes are those of the drawing."""
import argparse, json, os, subprocess, sys
import numpy as np
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = p.add_argument
A("video"); A("--scene"); A("--plan"); A("--bare"); A("--reference"); A("--repeat", type=int, default=1); A("--width", type=int, default=320); a = p.parse_args(); bad = 0


def say(ok, what):
    global bad; bad += not ok; print(("ok    " if ok else "FAIL  ") + what)


def probe(*q): return subprocess.run(["ffprobe", "-v", "error", *q, a.video], capture_output=True, text=True, check=True).stdout
scene = a.scene or os.path.splitext(a.video)[0] + ".json"
if not os.path.exists(scene): raise SystemExit(f"{scene} does not exist. Say which scene the video comes from: --scene renders/name.json, the file that portrait.py wrote next to the .blend")
S = json.load(open(scene, encoding="utf-8")); st = json.loads(probe("-show_streams", "-of", "json"))["streams"]; v = next(q for q in st if q["codec_type"] == "video"); w = a.width; h = round(w * v["height"] / v["width"]); u, d_ = map(int, v["r_frame_rate"].split("/")); fps = u / d_
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", a.video, "-vf", f"scale={w}:{h}:flags=area", "-pix_fmt", "gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout; F = np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(np.float32); n = round(S["seconds"] * fps) * a.repeat
say(len(F) == n, f"{len(F)} frames of {n} at {fps:g}, {len(F) / fps:.2f} s, {v['width']}x{v['height']}")
D = np.array([np.abs(F[i + 1] - F[i]).mean() for i in range(len(F) - 1)]); usual = np.median(D); top = np.percentile(D, 95); lum = F.mean((1, 2))
say(lum.min() > .3 * np.median(lum), f"no blank frames (darkest {lum.min():.0f}, usual {np.median(lum):.0f})")
if S["loop"]: q = np.abs(F[0] - F[-1]).mean(); say(q <= max(1.5 * top, usual + .4), f"the loop closes: last to first {q:.2f}, between other frames {usual:.2f}, up to {top:.2f}")
lids = [b + S["seconds"] * r for t in S["blinks"] for b in t for r in range(a.repeat)]; B = F.reshape(len(F), -1); jump = []
for i in range(1, len(D) - 1):                                           # one frame that has nothing to do with its neighbours
    if D[i] > 3 * max(np.median(D[max(0, i - 8):i + 9]), .15) and not any(-.1 < (i + 1) / fps - b < .5 for b in lids): jump.append(f"{(i + 1) / fps:.2f} s ({D[i]:.1f})")
say(not jump, "no jumps" if not jump else "sudden changes at " + ", ".join(jump[:8]))
if a.plan:
    P = json.load(open(a.plan, encoding="utf-8")); sd = F[: n // a.repeat].std(0)
    for i, r in enumerate(P["rows"], 1):
        x0, y0, x1, y1 = [int(round(c * s)) for c, s in zip(r["box"], (w, h, w, h))]; m = np.percentile(sd[y0:max(y1, y0 + 2), x0:max(x1, x0 + 2)], 95); still = r.get("moves") is False
        say(m < 1.2 if still else m > 1.2, f"plan {i}. {r['cells'][0]}: {'still' if still else 'moves'} ({m:.1f})")
if a.bare:
    from PIL import Image
    X = Image.open(a.bare).convert("RGB"); R = Image.open(a.reference).convert("RGB").resize(X.size, Image.LANCZOS); k = 1000 / max(X.size); X, R = [np.asarray(q.resize([round(s * k) for s in X.size], Image.LANCZOS)).astype(np.float32) for q in (X, R)]; d = np.abs(X - R).mean(-1); c = 25
    G = d[: d.shape[0] // c * c, : d.shape[1] // c * c].reshape(d.shape[0] // c, c, -1, c).mean((1, 3)); y, x = np.unravel_index(G.argmax(), G.shape)
    say(d.mean() < 10, f"at rest it is the drawing: average difference {d.mean():.1f} of 255; the worst place is at {(x + .5) * c / d.shape[1]:.2f},{(y + .5) * c / d.shape[0]:.2f} ({G.max():.0f})" + ("; some layers were drawn differently, look at both pictures" if d.mean() > 4 else ""))
if S.get("sound"): S["music"] = {"file": S["sound"]["file"], "start": 0}          # the song, if there is one, is already inside
if S.get("music"):
    s = next((q for q in st if q["codec_type"] == "audio"), None); say(bool(s), "it has sound" if s else "the scene has music or sounds and the video is silent")
    if s:
        from scipy.signal import correlate
        L = lambda f, *q: np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", *q, "-i", f, "-ac", "1", "-ar", "8000", "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32)
        song = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(a.scene or a.video)), S["music"]["file"])); x, y = L(a.video), L(song, "-ss", str(S["music"]["start"])); say(abs(len(x) / 8000 - len(F) / fps) < .1, f"sound {len(x) / 8000:.2f} s, picture {len(F) / fps:.2f} s"); m = min(len(x), len(y), 8000 * 30)
        c = correlate(x[:m], y[:m], method="fft"); off = (c.argmax() - m + 1) / 8; say(abs(off) < 20, f"the sound is {off:+.0f} ms from the one of the scene"); say(np.abs(x).max() > .02, "it is not silent")
print("\nPASS" if not bad else f"\n{bad} problem(s)"); sys.exit(bool(bad))
