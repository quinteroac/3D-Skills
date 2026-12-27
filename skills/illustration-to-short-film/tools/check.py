#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "opencv-python-headless", "scipy"]
# ///
"""Looks at the finished video, every frame, for what the eye misses at speed:  check.py renders/film.mp4 [--film myfilm] [--sheet analisis/hoja.jpg]

- frames, size, length and sound are those of plan.json;
- frames that came out EMPTY. When graphics memory runs out, a render gives one flat frame every so many, and says that all went well: with a white background nobody notices until it plays;
- frames that jump: unlike the one before AND the one after, which do look like each other;
- flashes: more than three big changes of light in a second can harm people with photosensitive epilepsy;
- the ground against the foot that loop.py measured, and the sound of each step against its beat;
- loudness, peaks and silences.
Ends with 1 if something must be repaired. --sheet: a contact sheet, a frame per second, to look at."""
import argparse, json, os, re, subprocess, sys
import cv2, numpy as np


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("video"); p.add_argument("--film", default="."); p.add_argument("--sheet"); a = p.parse_args(); J = os.path.join(a.film, "plan.json"); P = json.load(open(J, encoding="utf-8")) if os.path.exists(J) else None; bad = 0

    def say(ok, x): nonlocal bad; bad += not ok; print(("ok      " if ok else "REPAIR  ") + x)

    c = cv2.VideoCapture(a.video); fps = c.get(cv2.CAP_PROP_FPS) or 24; W, H = int(c.get(3)), int(c.get(4)); w = 96; h = max(8, round(96 * H / W)); G, thumbs = [], []
    while True:
        ok, f = c.read()
        if not ok: break
        s = cv2.resize(f, (w * 2, h * 2), interpolation=cv2.INTER_AREA); G.append(cv2.resize(s, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32))
        if len(G) % round(fps) == round(fps / 2) % round(fps): thumbs.append(s)
    if not G: raise SystemExit(f"{a.video}: no pictures can be read from it")
    G = np.array(G); n = len(G); at = lambda i: f"{i / fps:.2f}"
    if P: want = round(P["seconds"] * P["fps"]); say(abs(n - round(P["seconds"] * fps)) <= 1 and [W, H] == P["size"], f"{n} frames at {fps:g} fps, {W}x{H}" + ("" if [W, H] == P["size"] and abs(n - round(P["seconds"] * fps)) <= 1 else f"; the script says {want} at {P['fps']}, {P['size'][0]}x{P['size'][1]}"))
    flat = G.reshape(n, -1, 3).std(1).max(1) < 2.2; fade = lambda i: all(flat[j] for j in range(i, n)) or all(flat[j] for j in range(0, i + 1)); empty = [i for i in np.flatnonzero(flat) if not fade(i)]; say(not empty, f"{len(empty)} empty frames" + (f": at {', '.join(at(i) for i in empty[:12])} s{'...' if len(empty) > 12 else ''}. Unless the script wants them so, render again; if they come back, with fewer --workers" if empty else ""))
    L = G.mean(3); d = np.abs(np.diff(L, axis=0)).mean((1, 2)); two = np.abs(L[2:] - L[:-2]).mean((1, 2)); jump = [i + 1 for i in range(n - 2) if min(d[i], d[i + 1]) > 9 and two[i] < .45 * min(d[i], d[i + 1])]; meant = lambda i: P and any(g["at"] - .05 <= i / fps <= g["at"] + g["for"] + .05 for g in P["glitches"]); odd = [i for i in jump if not meant(i)]; say(not odd, f"{len(odd)} frames that jump" + (f": at {', '.join(at(i) for i in odd[:10])} s" if odd else "") + (f" ({len(jump) - len(odd)} more inside the glitches of the script)" if len(jump) > len(odd) else ""))
    big = np.argsort(-d)[:4]; print("        biggest changes: " + ", ".join(f"{at(i + 1)} s ({d[i]:.0f})" for i in sorted(big)) + f"; usual {np.median(d):.1f}" + ("; does each one match a transition?" if d.max() > 12 else ""))
    Y = (L / 255) ** 2.2; dy = np.diff(Y, axis=0); up = ((dy > .1) & (Y[:-1] < .8)).mean((1, 2)) > .25; dn = ((dy < -.1) & (Y[1:] < .8)).mean((1, 2)) > .25; ev, last = [], 0
    for i in range(n - 1):
        k = 1 if up[i] else -1 if dn[i] else 0
        if k and k != last: ev.append(i + 1); last = k
    k = max((sum(i <= j < i + fps for j in ev) / 2 for i in ev), default=0); say(k <= 3, f"flashes: at most {k:g} in one second" + ("" if k <= 3 else f", around {at(next(i for i in ev if sum(i <= j < i + fps for j in ev) / 2 > 3))} s. The limit is 3: soften the glitch, or make its changes smaller"))
    still = d < .02; run = best = end = 0
    for i, s in enumerate(still):
        run = run + 1 if s else 0
        if run > best: best, end = run, i + 1
    if best > fps: print(f"        nothing moves for {best / fps:.1f} s, until {at(end)} s")
    if P and P.get("actor") and P["steps"]:
        for q in P["sprites"].values():
            if not q["beats"] or abs(q["speed"]) < 1 or abs(P["speed"]) < 1: continue
            foot = abs(q["speed"]) * P["actor"]["scale"] * q["frames"] / (q["beats"] * 60 / P["bpm"]) / fps; ground = abs(P["speed"]) / fps; say(abs(foot - ground) < .06 * foot, f"the foot goes back {foot:.1f} px per frame and the ground {ground:.1f}"); break
        f = os.path.join(a.film, "assets/steps.wav")
        if os.path.exists(f):
            from scipy.io import wavfile
            sr, x = wavfile.read(f); x = x.astype(float).mean(1) / 32768; e = np.sqrt(np.convolve(x ** 2, np.ones(240) / 240, "same")); lag = []
            for s in P["steps"]:
                i = int(s["t"] * sr); z = e[max(0, i - 4800):i + 7200]
                if i > 4800 and len(z) and z.max() > 1e-4: lag.append((np.flatnonzero(z > .3 * z.max())[0] - 4800) / sr * 1000)
            if lag: say(max(abs(np.percentile(lag, 5)), abs(np.percentile(lag, 95))) < 45, f"each step sounds {np.median(lag):+.0f} ms from its beat (from {min(lag):+.0f} to {max(lag):+.0f}); a frame lasts {1000 / fps:.0f}")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", a.video, "-vn", "-af", "ebur128=peak=true,silencedetect=n=-55dB:d=0.7", "-f", "null", "-"], capture_output=True, text=True).stderr; I, pk = re.findall(r"I:\s+(-?[\d.]+) LUFS", r), re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)
    if not I: say(False, "the video has no sound")
    else:
        say(float(pk[-1]) < -.4, f"sound: {I[-1]} LUFS, peak {pk[-1]} dB" + ("" if float(pk[-1]) < -.4 else ": it will crackle; lower \"loudness\"")); q = re.findall(r"silence_start: ([\d.]+)", r)
        if q: print(f"        silence from {', '.join(f'{float(x):.1f}' for x in q)} s: is it meant?")
    if a.sheet:
        cols = min(10, len(thumbs)); thumbs = [cv2.copyMakeBorder(x, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=(20, 20, 20)) for x in thumbs]; rows = [thumbs[i:i + cols] for i in range(0, len(thumbs), cols)]; rows[-1] += [np.zeros_like(thumbs[0])] * (cols - len(rows[-1])); os.makedirs(os.path.dirname(os.path.abspath(a.sheet)), exist_ok=True); cv2.imwrite(a.sheet, np.vstack([np.hstack(r) for r in rows])); print("        " + a.sheet)
    print("\nNothing to repair. Now watch it with sound, from beginning to end." if not bad else f"\n{bad} thing(s) to repair"); sys.exit(bool(bad))


if __name__ == "__main__": main()
