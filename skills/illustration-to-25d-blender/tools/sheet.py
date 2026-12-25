#!/usr/bin/env python3
"""Contact sheet of a video or a list of pictures (ffmpeg only).
  sheet.py video.mp4 out.jpg [--every 8] [--cols 8] [--width 240] [--from 0] [--to 9999]
  sheet.py a.png b.png c.png out.jpg [--cols 3] [--width 480]"""
import argparse, math, subprocess
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("files", nargs="+"); p.add_argument("--every", type=int, default=8); p.add_argument("--cols", type=int, default=0)
p.add_argument("--width", type=int, default=240); p.add_argument("--from", dest="a", type=int, default=0); p.add_argument("--to", type=int, default=10**6)
o = p.parse_args(); *src, out = o.files; run = lambda c: subprocess.run(["ffmpeg", "-v", "error", "-y"] + c, check=True)
if len(src) == 1 and src[0].rsplit(".", 1)[-1].lower() in ("mp4", "webm", "mov", "mkv"):
    n = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", src[0]], capture_output=True, text=True).stdout.strip().strip(","))
    k = len(range(o.a, min(o.to + 1, n), o.every)); cols = o.cols or min(8, k)
    run(["-i", src[0], "-vf", f"select='between(n,{o.a},{o.to})*not(mod(n-{o.a},{o.every}))',scale={o.width}:-1,tile={cols}x{math.ceil(k / cols)}", "-frames:v", "1", "-fps_mode", "vfr", out])
    print(f"{out}: {k} frames, {o.a}..{min(o.to, n - 1)} every {o.every} (video has {n})")
else:
    cols = o.cols or min(4, len(src)); rows = math.ceil(len(src) / cols); wh = [tuple(map(int, subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height', '-of', 'csv=p=0:s=x', f], capture_output=True, text=True).stdout.split('x')[:2])) for f in src]; H = max(round(o.width * h / w) for w, h in wh) // 2 * 2
    f = "".join(f"[{i}]format=rgba,scale={o.width}:{H}:force_original_aspect_ratio=decrease,pad={o.width}:{H}:(ow-iw)/2:(oh-ih)/2:gray[p{i}];" for i in range(len(src)))
    f += "".join(f"[p{i}]" for i in range(len(src))) + (f"xstack=inputs={len(src)}:fill=gray:layout=" + "|".join(f"{(i % cols) * o.width}_{(i // cols) * H}" for i in range(len(src))) if len(src) > 1 else "null")
    run(sum((["-i", s] for s in src), []) + ["-filter_complex", f, "-frames:v", "1", out]); print(out)
