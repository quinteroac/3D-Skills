#!/usr/bin/env python3
"""The .blend of a portrait -> video, with its music and its sounds. Standard library, Blender and ffmpeg.

  render.py renders/name.blend --out renders/name.mp4 [--height 1620] [--jobs 3] [--samples 8] [--from 0 --to 12]
  render.py renders/name.blend --out drafts/look.jpg --at 0,1.2,4.5 [--height 800]          moments side by side, seconds
  render.py renders/name.blend --out renders/name.mp4 --gif --webm                          more formats of the same frames
  render.py renders/name.blend --out renders/tall.mp4 --frame 1080x1920 [--fill blur|crop]  another shape: over a blurred copy, or cut
  render.py renders/name.blend --out renders/long.mp4 --repeat 5                            a loop, five times in a row

--height is that of the video; the default is the drawing's, at most 1920. --draft = a third of the size, half of the frames: to judge movement in seconds.
--keep DIR keeps the frames, and if the render stops half way the same command goes on where it was; with --reuse DIR a second format does not render again. name.json, written by portrait.py next to the .blend, says how long it is and which music it has.
A model still loaded in ComfyUI takes the video memory that Blender needs: if ComfyUI is idle, it is asked to let it go before rendering"""
import argparse, glob, hashlib, json, os, shutil, subprocess, sys, tempfile, time
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = p.add_argument
A("blend"); A("--out", required=True); A("--height", type=int); A("--jobs", type=int, default=3); A("--samples", type=int, default=8); A("--from", dest="a", type=float, default=0); A("--to", type=float); A("--at"); A("--gif", action="store_true"); A("--webm", action="store_true"); A("--gif-width", type=int, default=480)
A("--frame"); A("--fill", choices=("blur", "crop"), default="blur"); A("--repeat", type=int, default=1); A("--draft", action="store_true"); A("--keep"); A("--reuse"); A("--crf", type=int, default=16); A("--cols", type=int, default=0); a = p.parse_args()
J = json.load(open(os.path.splitext(a.blend)[0] + ".json", encoding="utf-8")); W, H = J["size"]; FPS, N = J["fps"], J["frames"]; HERE = os.path.dirname(os.path.abspath(__file__)); even = lambda q: max(2, round(q / 2) * 2); out = os.path.abspath(a.out); os.makedirs(os.path.dirname(out), exist_ok=True)
FW, FH = map(int, a.frame.split("x")) if a.frame else (0, 0); h = a.height or min(H, 1920)
if a.frame: k = max(FW / W, FH / H) if a.fill == "crop" else min(FW / W, FH / H); h = H * k
if a.draft: h /= 3; FW, FH = even(FW / 3), even(FH / 3)
size = f"{even(h * W / H)}x{even(h)}"; step = 2 if a.draft else 1


def ff(*x): subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, x)], check=True)


def blender(d, i, *more): return subprocess.Popen([find_blender.exe(), "-b", os.path.abspath(a.blend), "--python-exit-code", "1", "--python", HERE + "/blender/frames.py", "--", "--out", d, "--size", size, "--samples", str(a.samples), *map(str, more)], stdout=open(f"{d}/log_{i}.txt", "w"), stderr=subprocess.STDOUT)


def render(d, sets, want):
    t = time.time(); jobs = [blender(d, i, *s) for i, s in enumerate(sets)]; bad = [i for i, q in enumerate(jobs) if q.wait()]; have = sorted(glob.glob(d + "/[0-9]*.png"))
    if bad or len(have) < want: raise SystemExit(f"{len(have)} of {want} frames. The end of {d}/log_{(bad or [0])[0]}.txt:\n" + "".join(open(f"{d}/log_{(bad or [0])[0]}.txt").readlines()[-8:]) + "\nIf it is memory: python3 tools/comfy.py free, or --jobs 1")
    small = [f for f in have if os.path.getsize(f) < 3000]
    if small: raise SystemExit(f"{len(small)} blank frames, such as {small[0]}: the video memory ran out. python3 tools/comfy.py free, or --jobs 1")
    print(f"{len(have)} frames of {size} in {time.time() - t:.0f} s"); return have


sys.path.insert(0, HERE); import comfy, find_blender
if not a.reuse: comfy.room()
tmp = a.keep or a.reuse or tempfile.mkdtemp(prefix="portrait_"); os.makedirs(tmp, exist_ok=True); tmp = os.path.abspath(tmp)
try:
    if a.at:
        fr = [min(N, max(1, round(float(q) * FPS) + 1)) for q in a.at.split(",")]; d = tempfile.mkdtemp(dir=tmp); render(d, [("--only", ",".join(map(str, sorted(set(fr)))))], len(set(fr))); files = [f"{d}/{f:05d}.png" for f in fr]; n = len(files); cols = a.cols or min(n, 6)
        if n == 1: ff("-i", files[0], "-q:v", 2, "-frames:v", 1, out)
        else:
            w, h_ = map(int, size.split("x")); ff(*sum((["-i", f] for f in files), []), "-filter_complex", "".join(f"[{i}]" for i in range(n)) + f"xstack=inputs={n}:fill=gray:layout=" + "|".join(f"{i % cols * w}_{i // cols * h_}" for i in range(n)), "-q:v", 2, "-frames:v", 1, out)
        shutil.rmtree(d); print(out); sys.exit()
    f0, f1 = round(a.a * FPS) + 1, min(N, round(a.to * FPS)) if a.to else N; part = f0 > 1 or f1 < N; n = len(range(f0, f1 + 1, step))
    if a.reuse: have = sorted(glob.glob(tmp + "/[0-9]*.png")); print(f"{len(have)} frames from {tmp}")
    else:
        sig = hashlib.sha1(open(a.blend, "rb").read() + repr((size, a.samples, f0, f1, step)).encode()).hexdigest(); mark = tmp + "/scene.txt"
        if not os.path.exists(mark) or open(mark).read() != sig: [os.remove(f) for f in glob.glob(tmp + "/[0-9]*.png")]      # frames of another scene
        [os.remove(f) for f in glob.glob(tmp + "/*.part.png")]; open(mark, "w").write(sig); had = len(glob.glob(tmp + "/[0-9]*.png")); print(f"{had} frames were already done") if had else None
        have = render(tmp, [("--resume", "--start", f0 + i * step, "--end", f1, "--step", step * a.jobs) for i in range(min(a.jobs, n))], n)
    seq = tempfile.mkdtemp(dir=tmp); rate = FPS / step; [os.symlink(f, f"{seq}/{i:06d}.png") for i, f in enumerate(have * a.repeat)]; film = ["-framerate", f"{rate:g}", "-i", seq + "/%06d.png"]; secs = len(have) * a.repeat / rate; gain = []; stem = os.path.splitext(out)[0]
    fit = ""
    if a.frame and a.fill == "crop": fit = f"scale={FW}:{FH}:force_original_aspect_ratio=increase,crop={FW}:{FH},"
    if a.frame and a.fill == "blur": fit = f"split[x][y];[x]scale={FW}:{FH}:force_original_aspect_ratio=increase,crop={FW}:{FH},gblur=sigma={FW / 28:.0f},eq=brightness=-0.06[b];[y]scale={FW}:{FH}:force_original_aspect_ratio=decrease[f];[b][f]overlay=(W-w)/2:(H-h)/2,"
    vf = fit + "format=yuv420p"
    snd = []
    if J.get("sound"):                                                   # sound.py makes it from the score, with the song inside if there is one
        q = J["sound"]; near = os.path.dirname(os.path.abspath(a.blend)); wav = os.path.join(near, q["file"]); subprocess.run([HERE + "/sound.py", "make", os.path.join(near, q["score"]), "--out", wav], check=True); J["music"] = {"file": q["file"], "start": 0}
    if J.get("music"):
        m = J["music"]; song = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(a.blend)), m["file"])); snd = ["-ss", f"{m['start'] + a.a:.4f}", "-i", song]
        peak = [float(q.split(":")[-1]) for q in subprocess.run(["ffmpeg", "-hide_banner", "-i", song, "-af", "astats=measure_perchannel=none:measure_overall=Peak_level", "-f", "null", "-"], capture_output=True, text=True).stderr.splitlines() if "Peak level" in q]
        one = secs / a.repeat; af = [f"aresample=48000,atrim=end={one:.6f},apad=whole_dur={one:.6f},aloop=loop={a.repeat - 1}:size={round(one * 48000)}"] if a.repeat > 1 else []
        if peak and peak[0] > -.3: af.append(f"volume={-1 - peak[0]:.2f}dB"); print(f"the song peaks at {peak[0]:+.1f} dB: turned down {1 + peak[0]:.1f} dB so that it does not crackle")
        gain = ["-af", ",".join(af)] if af else []
    colour = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
    ff(*film, *snd, "-vf", vf.replace("format=yuv420p", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p"), "-map", "0:v", *(["-map", "1:a", "-c:a", "aac", "-b:a", "256k", *gain] if snd else []), "-t", f"{secs:.6f}", "-c:v", "libx264", "-crf", a.crf, "-preset", "slow", *colour, "-movflags", "+faststart", stem + ".mp4"); print(f"{stem}.mp4  {secs:.2f} s" + ("  with sound" if snd else ""))
    if a.webm: ff(*film, *snd, "-vf", vf, "-map", "0:v", *(["-map", "1:a", "-c:a", "libopus", "-b:a", "160k", *gain] if snd else []), "-t", f"{secs:.6f}", "-c:v", "libvpx-vp9", "-crf", 24, "-b:v", 0, "-row-mt", 1, "-cpu-used", 3, stem + ".webm"); print(stem + ".webm")
    if a.gif: ff(*film, "-t", f"{secs / a.repeat:.6f}", "-filter_complex", f"{fit}fps={min(rate, 20):g},scale={a.gif_width}:-1:flags=lanczos,split[g1][g2];[g1]palettegen=stats_mode=full[p];[g2][p]paletteuse=dither=bayer:bayer_scale=4", "-loop", 0, stem + ".gif"); print(f"{stem}.gif  {os.path.getsize(stem + '.gif') / 2**20:.1f} MB")
finally:
    if not a.keep and not a.reuse: shutil.rmtree(tmp, ignore_errors=True)
