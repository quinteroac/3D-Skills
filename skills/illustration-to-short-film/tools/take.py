#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "librosa", "soundfile"]
# ///
"""Puts a song at the tempo of the film. A take of ACE Music never keeps exactly to the tempo asked for, and in 30 s the steps would leave it.

  take.py rank musica/*.flac --bpm 96                                                 which take has the clearest beat, its real tempo and where the first beat falls
  take.py fit musica/paseo_7.flac --bpm 96 --seconds 30 --out musica/paseo.flac        the same song, exactly at 96, from its first beat. [--from 2.8] begins at another beat

fit changes the speed as a record player does (1 % of tempo = 17 cents of pitch), which leaves the sound intact. It writes <out>.json with the cents: score.py tunes to them the instruments that it adds."""
import argparse, json, os, warnings
from concurrent.futures import ProcessPoolExecutor
import numpy as np
warnings.filterwarnings("ignore")


def pulse(f, bpm, spread=.045):
    """clarity, tempo and first beat: the grid of beats on which the notes begin, and not between them"""
    import librosa
    y, s = librosa.load(f, sr=22050); o = librosa.onset.onset_strength(y=y, sr=s, hop_length=256); t = np.arange(len(o)) * 256 / s; b = (-9, bpm, 0)

    def search(b, tempos, step):
        for q in tempos:
            P = 60 / q
            for ph in np.arange(0, P, step): g = np.arange(ph, t[-1], P); v = np.interp(g, t, o).mean() - .5 * np.interp(g + P / 2, t, o).mean(); b = max(b, (v, q, ph))
        return b

    b = search(b, np.arange(bpm * (1 - spread), bpm * (1 + spread), .15), .016); b = search(b, np.arange(b[1] - .15, b[1] + .151, .03), .006); bar = 4 * 60 / b[1]; loud = [20 * np.log10(np.sqrt((y[int((b[2] + i * bar) * s):int((b[2] + (i + 1) * bar) * s)] ** 2).mean()) + 1e-6) for i in range(int((len(y) / s - b[2]) / bar))]
    return dict(file=f, seconds=len(y) / s, clear=float(b[0] / o.mean()), bpm=float(b[1]), first=float(b[2]), loud=[round(float(x)) for x in loud])


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="do", required=True)
    c = s.add_parser("rank"); c.add_argument("songs", nargs="+"); c.add_argument("--bpm", type=float, required=True); c = s.add_parser("fit"); c.add_argument("song"); c.add_argument("--bpm", type=float, required=True); c.add_argument("--out", required=True); c.add_argument("--seconds", type=float); c.add_argument("--from", dest="start", type=float); a = p.parse_args()
    if a.do == "rank":
        from functools import partial
        with ProcessPoolExecutor(4) as ex: R = sorted(ex.map(partial(pulse, bpm=a.bpm), a.songs), key=lambda r: -r["clear"])
        for r in R: print(f"{r['file']}  {r['seconds']:.1f} s  beat clear {r['clear']:.2f}  {r['bpm']:.2f} bpm  first beat at {r['first']:.3f} s  loudness of each bar {r['loud']}")
        print("Compare them with each other: the takes of the cat of the example gave from 3 to 5.5. Listen to them too: the clearest is not always the nicest."); return
    import soundfile as sf
    from scipy import signal
    r = pulse(a.song, a.bpm); P = 60 / r["bpm"]; t0 = r["first"] if a.start is None else r["first"] + round((a.start - r["first"]) / P) * P; y, s = sf.read(a.song, always_2d=True); k = r["bpm"] / a.bpm; lead = .006; y = y[max(0, int((t0 - lead) * s)):]; y = y[:, :2] if y.shape[1] > 1 else np.repeat(y, 2, 1)      # 6 ms before the beat: the attack stays whole
    pos = np.arange(int(len(y) * k)) / k; from scipy.interpolate import CubicSpline; y = CubicSpline(np.arange(len(y)), y, axis=0)(pos[pos < len(y) - 1]) if abs(k - 1) > 1e-6 else y
    if s != 48000: from math import gcd; g = gcd(48000, s); y = signal.resample_poly(y, 48000 // g, s // g, axis=0)
    if a.seconds: n = int(a.seconds * 48000); short = n - len(y); y = np.vstack([y, np.zeros((max(0, short), 2))])[:n]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); sf.write(a.out, np.clip(y, -1, 1), 48000); cents = -1200 * np.log2(k); json.dump(dict(source=os.path.basename(a.song), bpm=a.bpm, was=round(r["bpm"], 2), first=round(t0, 3), cents=round(cents, 1)), open(os.path.splitext(a.out)[0] + ".json", "w"))
    print(f"{a.out}: {len(y) / 48000:.2f} s at {a.bpm:g} bpm (it was at {r['bpm']:.2f}; {cents:+.0f} cents), from second {t0:.3f}" + (f". The song ends {short / 48000:.1f} s before the film: silence was added" if a.seconds and short > 4800 else ""))


if __name__ == "__main__": main()
