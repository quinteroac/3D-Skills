#!/usr/bin/env python3
"""The frames of a .blend -> video, with several Blender processes at once. Standard library, Blender and ffmpeg.

  render.py scene.blend out.mp4 START END [WxH] [--jobs 3] [--audio FILE] [--fps 24] [--keep DIR] [more options of blender/frames.py]

--jobs: fewer if the video memory runs out. --audio: the sound of that file, a video or a .wav. --keep DIR leaves the frames there.
If it stops half way, the same command goes on where it was: the frames of the same scene with the same options are good."""
import argparse, glob, hashlib, os, shutil, subprocess, sys, tempfile
SIZE, CRF, PRESET, BLOCKS = "720x1280", 17, "medium", True      # BLOCKS: each process takes a stretch, and frames.py knows the whole range, for --orbit; if not, one frame out of every --jobs
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import comfy, find_blender


def arguments():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS, allow_abbrev=False); A = p.add_argument
    A("--jobs", type=int, default=3); A("--audio"); A("--fps", default="24"); A("--keep"); a, rest = p.parse_known_args()
    n = next((i for i, x in enumerate(rest) if x.startswith("-")), len(rest)); head, a.more = rest[:n], rest[n:]      # what this program does not know is for frames.py
    if len(head) not in (4, 5) or not all(x.isdigit() for x in head[2:4]): raise SystemExit(__doc__)
    a.blend, a.out, a.start, a.end = head[0], head[1], int(head[2]), int(head[3]); a.res = head[4] if len(head) > 4 else SIZE; a.jobs = max(1, a.jobs)
    if a.end < a.start: raise SystemExit(f"from {a.start} to {a.end} there are no frames")
    for f in filter(None, (a.blend, a.audio)):
        if not os.path.isfile(f): raise SystemExit(f"{f} does not exist")
    return a


def signature(a):
    """The same while the scene, its baked physics and the options are the same"""
    h = hashlib.sha1(); bake = os.path.join(os.path.dirname(a.blend), "blendcache_" + os.path.splitext(os.path.basename(a.blend))[0])
    for f in (a.blend, HERE + "/blender/frames.py"): h.update(open(f, "rb").read())
    for f in sorted(os.path.join(d, x) for d, _, names in os.walk(bake) for x in names): s = os.stat(f); h.update(repr((os.path.relpath(f, bake), s.st_size, s.st_mtime_ns)).encode())
    h.update(repr((a.start, a.end, a.res, a.more)).encode()); return h.hexdigest()[:16]


def shares(a):
    """The options of frames.py for each process"""
    n = a.end - a.start + 1; jobs = min(a.jobs, n)
    if not BLOCKS: return [["--start", a.start + i, "--end", a.end, "--step", jobs] for i in range(jobs)]
    k = -(-n // jobs); return [["--start", s, "--end", min(s + k - 1, a.end), "--first", a.start, "--total", n] for s in range(a.start, a.end + 1, k)]


def main():
    a = arguments(); blender = find_blender.exe(); sig = signature(a); d = os.path.abspath(a.keep or os.path.join(tempfile.gettempdir(), "render-" + sig)); mark = d + "/scene.txt"
    os.makedirs(d, exist_ok=True); os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); done = lambda: glob.glob(glob.escape(d) + "/[0-9][0-9][0-9][0-9].png")
    old = [] if os.path.exists(mark) and open(mark).read().strip() == sig else done()                    # frames of another scene
    for f in old + glob.glob(glob.escape(d) + "/*.part.png"): os.remove(f)
    open(mark, "w").write(sig); had = len(done())
    if had: print(f"{had} frames were already done", flush=True)
    try: comfy.room()
    except OSError as e: print(f"ComfyUI did not answer: {e}")
    logs = []; jobs = []
    for i, s in enumerate(shares(a)):
        logs.append(f"{d}/log_{i}.txt")
        with open(logs[-1], "w") as log: jobs.append(subprocess.Popen([blender, "-b", a.blend, "--python-exit-code", "1", "--python", HERE + "/blender/frames.py", "--", "--out", d, "--resume", *map(str, s), "--res", a.res, *a.more], stdout=log, stderr=subprocess.STDOUT))
    bad = [f for f, q in zip(logs, jobs) if q.wait()]; left = [f for f in range(a.start, a.end + 1) if not os.path.exists(f"{d}/{f:04d}.png")]
    if bad or left:
        for f in bad or logs: print(f"--- the end of {f}:\n" + "".join([x for x in open(f, errors="replace") if x.strip()][-6:]).rstrip())
        raise SystemExit(f"{len(left)} of {a.end - a.start + 1} frames are missing. The same command goes on from those that are done; if it is memory: python3 tools/comfy.py free, or --jobs 1")
    sound = ["-i", a.audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-shortest"] if a.audio else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", a.fps, "-start_number", str(a.start), "-i", d + "/%04d.png", *sound, "-c:v", "libx264", "-crf", str(CRF), "-preset", PRESET, "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out], check=True)
    print(f"{a.out} ({a.end - a.start + 1} frames)")
    if not a.keep: shutil.rmtree(d)


if __name__ == "__main__": main()
