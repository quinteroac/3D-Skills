#!/usr/bin/env python3
"""Several shots -> one film, with cuts, dissolves and one soundtrack. Standard library and ffmpeg.

  film.py pelicula.json --out renders/pelicula.mp4 [--draft] [--plan]

  {"size": [1080, 1936], "fps": 24, "fade_in": 12, "fade_out": 24, "sound": "renders/sonido.wav",
   "shots": [{"file": "renders/puesto.mp4"},
             {"file": "renders/chico.mp4", "from": 10, "to": 96, "join": "fade", "frames": 12},
             {"file": "ref/titulo.png", "length": 48, "join": "fadeblack", "frames": 20, "level": -6}]}

from, to   frames of the shot, counted from 0; `to` is not included. Without them, the whole shot. A picture needs "length".
join       how it takes over from the shot before: "cut" (default), "fade", "fadeblack", "fadewhite", "dissolve", "wipeleft", "slideup", "circleopen"... any
           transition of ffmpeg's xfade. "frames" = how long both are seen; the film gets that much shorter.
level      loudness of the shot's own sound in dB; null = without it. "sound" goes over everything: a file, or {"file": ..., "level": -3}.
fit        "crop" (default) fills the size of the film, "pad" shows the whole shot.
--plan     only prints in which frame of the film every shot begins: the frames that sound.py needs for a score of the whole film."""
import argparse, json, os, subprocess, sys

p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("film"); p.add_argument("--out"); p.add_argument("--draft", action="store_true", help="a third of the size"); p.add_argument("--plan", action="store_true"); a = p.parse_args()
J = json.load(open(a.film, encoding="utf-8")); here = lambda f: os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(a.film)), f)); fps = J.get("fps", 24)
if not a.plan and not a.out: raise SystemExit("--out is missing")
if not J.get("shots"): raise SystemExit('the film needs "shots"')


def probe(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-show_entries", "stream=codec_type,width,height,nb_read_packets,r_frame_rate", "-of", "json", f], capture_output=True, text=True)
    if r.returncode: raise SystemExit(f"{f} cannot be read. {r.stderr.strip()[-200:]}")
    s = json.loads(r.stdout)["streams"]; v = next((q for q in s if q["codec_type"] == "video"), None)
    if not v: raise SystemExit(f"{f} has no picture")
    u, d = map(int, v["r_frame_rate"].split("/")); return dict(size=(v["width"], v["height"]), n=int(v["nb_read_packets"]), fps=u / max(d, 1), sound=any(q["codec_type"] == "audio" for q in s))


shots = []
for i, s in enumerate(J["shots"]):
    f = here(s["file"]); q = probe(f); still = f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")); bad = set(s) - {"file", "from", "to", "length", "join", "frames", "level", "fit"}
    if bad: raise SystemExit(f"shot {i + 1}: '{sorted(bad)[0]}' is not one of from, to, length, join, frames, level, fit")
    if still and not s.get("length"): raise SystemExit(f"shot {i + 1} is a picture: give its \"length\" in frames")
    total = s["length"] if still else round(q["n"] * fps / q["fps"]); x, y = (0, s["length"]) if still else (s.get("from", 0), min(s.get("to") or total, total)); y = min(y, x + s["length"]) if s.get("length") else y; join = s.get("join", "cut"); over = 0 if i == 0 or join == "cut" else int(s.get("frames", 12))
    if y <= x: raise SystemExit(f"shot {i + 1}: nothing is left between {x} and {y}; it has {total} frames")
    if over >= y - x or shots and over >= shots[-1]["n"]: raise SystemExit(f"shot {i + 1}: a join of {over} frames needs longer shots")
    shots.append(dict(name=s["file"], file=f, still=still, sound=q["sound"] and s.get("level", 0) is not None, a=x, n=y - x, join=join, over=over, level=s.get("level", 0) or 0, fit=s.get("fit", "crop"), size=q["size"]))
at = 0
for i, s in enumerate(shots): at -= s["over"]; s["at"] = at; at += s["n"]; print(f"  {i + 1:2}  frame {s['at']:5} to {at - 1:5}   {s['n']:4} frames   " + (f"{s['join']} of {s['over']}" if s["over"] else "cut" if i else "opens") + f"   {s["name"]}")
print(f"  {at} frames, {at / fps:.2f} s"); W, H = J.get("size") or shots[0]["size"]; W, H = [2 * round(q / (6 if a.draft else 2)) for q in (W, H)]
if a.plan: sys.exit()

cmd, g = ["ffmpeg", "-v", "error", "-y"], []; sec = lambda n: f"{n / fps:.6f}"
for i, s in enumerate(shots):
    cmd += (["-loop", "1", "-framerate", str(fps), "-t", sec(s["n"])] if s["still"] else []) + ["-i", s["file"]]; fit = f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}" if s["fit"] == "crop" else f"scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2"
    g.append(f"[{i}:v]fps={fps},trim=start_frame={s['a']}:end_frame={s['a'] + s['n']},setpts=PTS-STARTPTS,{fit},setsar=1,format=yuv444p,settb=AVTB[v{i}]")
    g.append((f"[{i}:a]atrim=start={sec(s['a'])}:duration={sec(s['n'])},asetpts=PTS-STARTPTS,aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={s['level']}dB,apad=whole_dur={sec(s['n'])}" if s["sound"] else f"anullsrc=r=48000:cl=stereo,aformat=sample_fmts=fltp,atrim=duration={sec(s['n'])}") + f"[a{i}]")
v, s_ = "v0", "a0"
for i, s in enumerate(shots[1:], 1):
    if s["over"]: g += [f"[{v}][v{i}]xfade=transition={s['join']}:duration={sec(s['over'])}:offset={sec(s['at'])},settb=AVTB[w{i}]", f"[{s_}][a{i}]acrossfade=d={sec(s['over'])}:c1=qsin:c2=qsin[b{i}]"]
    else: g += [f"[{v}][{s_}][v{i}][a{i}]concat=n=2:v=1:a=1[x{i}][b{i}]", f"[x{i}]settb=AVTB[w{i}]"]
    v, s_ = f"w{i}", f"b{i}"
fi, fo = J.get("fade_in", 0), J.get("fade_out", 0); g.append(f"[{v}]" + ",".join([*([f"fade=t=in:s=0:n={fi}"] if fi else []), *([f"fade=t=out:s={at - fo}:n={fo}"] if fo else []), "scale=out_color_matrix=bt709:out_range=tv", "format=yuv420p"]) + "[video]")
if J.get("sound"):
    m = J["sound"] if isinstance(J["sound"], dict) else {"file": J["sound"]}; cmd += ["-i", here(m["file"])]; g += [f"[{len(shots)}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={m.get('level', 0)}dB,apad=whole_dur={sec(at)}[over]", f"[{s_}][over]amix=inputs=2:normalize=0:duration=first[mix]"]; s_ = "mix"
g.append(f"[{s_}]alimiter=limit=0.89:level=0,atrim=duration={sec(at)}" + (f",afade=t=out:st={sec(at - fo)}:d={sec(fo)}" if fo else "") + "[sound]"); os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
r = subprocess.run([*cmd, "-filter_complex", ";".join(g), "-map", "[video]", "-map", "[sound]", "-c:v", "libx264", "-crf", "15", "-preset", "veryfast" if a.draft else "slow", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", a.out], capture_output=True, text=True)
if r.returncode: raise SystemExit(r.stderr.strip()[-1200:])
n = probe(a.out)["n"]; print(f"{a.out}  {W}x{H}, {n} frames, {n / fps:.2f} s")
if n != at: raise SystemExit(f"it should have {at} frames and has {n}")
