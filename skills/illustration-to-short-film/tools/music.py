#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "librosa", "soundfile", "pillow"]
# ///
"""Listens to a song and writes down what a portrait can follow, or cuts a piece that repeats without a seam:

  music.py listen musica/song.mp3 --out analisis/song [--bpm 84] [--meter 4] [--first-bar 0.52] [--voice musica/vocals.wav]
  music.py loop   musica/song.mp3 musica/loop.wav --bars 8 [--from 12.5] [--analysis analisis/song.json] [--fps 30]

listen writes <out>.json (beats, bars, hits, sections and the loudness of bass, middle, treble and everything) and <out>.png, to look at: bars in white, beats in grey, sections in colour.
The number of beats per minute is an estimate, and it can be half or double; the beats themselves are what the portrait uses. If the picture or your ear says otherwise, give --bpm;
if the strong beat is misplaced, --first-bar with the second where a bar begins. --voice: the isolated voice, only if the character sings.
loop looks for the best place to start (or uses --from), cuts whole bars, blends the join with what sounded before the cut, and adjusts the length to whole video frames (less than 0.2 %).
It prints how the join compares with the other bar lines; listen to it twice in a row all the same."""
import argparse, json, math, os, warnings
import numpy as np
warnings.filterwarnings("ignore"); p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="do", required=True)
c = s.add_parser("listen"); c.add_argument("song"); c.add_argument("--out", required=True); c.add_argument("--bpm", type=float); c.add_argument("--meter", type=int, default=4); c.add_argument("--first-bar", type=float); c.add_argument("--voice")
c = s.add_parser("loop"); c.add_argument("song"); c.add_argument("out"); c.add_argument("--bars", type=int, default=8); c.add_argument("--from", dest="start", type=float); c.add_argument("--analysis"); c.add_argument("--fps", type=float, default=30); c.add_argument("--blend", type=float, default=.06); a = p.parse_args()
import librosa, soundfile
from scipy import signal
SR, HOP, RATE = 22050, 512, 50


def soft(v, up, down):
    """Follows the loudness: quick to rise, slow to fall (seconds)."""
    ku, kd = 1 - math.exp(-1 / RATE / up), 1 - math.exp(-1 / RATE / down); out = np.empty_like(v); x = float(np.mean(v[: RATE // 2]))
    for i, q in enumerate(v): x += (q - x) * (ku if q > x else kd); out[i] = x
    return out


def level(y, lo=None, hi=None, up=.02, down=.18):
    if lo or hi: y = signal.sosfiltfilt(signal.butter(4, [lo, hi] if lo and hi else (hi or lo), "bandpass" if lo and hi else ("lowpass" if hi else "highpass"), fs=SR, output="sos"), y)
    n = SR // RATE; m = math.ceil(len(y) / n); r = np.sqrt((np.pad(y, (0, m * n - len(y))).reshape(m, n) ** 2).mean(1)); r = soft(r, up, down); lo_, hi_ = np.percentile(r, 5), np.percentile(r, 97); return np.clip((r - lo_) / max(hi_ - lo_, 1e-6), 0, 1)


def listen(y, bpm=None, meter=4, first=None):
    T = len(y) / SR; env = librosa.onset.onset_strength(y=y, sr=SR, hop_length=HOP); tempo, b = librosa.beat.beat_track(onset_envelope=env, sr=SR, hop_length=HOP, trim=False, tightness=300 if bpm else 100, **({"bpm": bpm} if bpm else {})); b = librosa.frames_to_time(b, sr=SR, hop_length=HOP)
    fine = np.sqrt(np.convolve(y ** 2, np.ones(128) / 128, "same"))[::32]; rise = np.maximum(np.diff(fine, prepend=fine[0]), 0); rise = np.convolve(rise, np.hanning(9) / 4, "same"); fr = SR / 32       # where each beat really begins, to 2 ms
    near = [(np.argmax(w), w.max()) for q in b for w in [rise[max(0, int((q - .07) * fr)):int((q + .07) * fr) + 1]] if len(w) > int(.13 * fr)]; at = [q for q in b if len(rise[max(0, int((q - .07) * fr)):int((q + .07) * fr) + 1]) > int(.13 * fr)]
    if near: d = np.array([max(0, int((q - .07) * fr)) / fr + i / fr - q for q, (i, _) in zip(at, near)]); w = np.array([v for _, v in near]); o = np.argsort(d); b = b + d[o][np.searchsorted(np.cumsum(w[o]), w.sum() / 2)]
    if len(b) > 6: k = np.arange(len(b)); b = np.array([np.polyval(np.polyfit(k[max(0, i - 6):i + 7], b[max(0, i - 6):i + 7], 1), i) for i in k])      # even, but free to drift
    step = float(np.median(np.diff(b))) if len(b) > 1 else 60 / float(np.atleast_1d(tempo)[0]); b = list(b) or [0.]
    while b[0] - step > -.06: b.insert(0, b[0] - step)
    while b[-1] + step < T: b.append(b[-1] + step)
    b = np.maximum(np.array(b), 0); chroma = librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=HOP); fb = np.clip(librosa.time_to_frames(b, sr=SR, hop_length=HOP), 0, chroma.shape[1] - 1)
    if first is None:                                                    # the strong beat: more bass, and the chord changes there
        lowy = signal.sosfiltfilt(signal.butter(4, 160, "lowpass", fs=SR, output="sos"), y); low = librosa.onset.onset_strength(y=lowy, sr=SR, hop_length=HOP, n_mels=16, fmax=300); L = np.array([low[max(0, f - 2):f + 4].max() for f in fb]); Cb = librosa.util.sync(chroma, fb, aggregate=np.median); Cb = Cb[:, -len(b):]
        ch = np.array([0] + [1 - float(Cb[:, i] @ Cb[:, i - 1] / (np.linalg.norm(Cb[:, i]) * np.linalg.norm(Cb[:, i - 1]) + 1e-9)) for i in range(1, len(b))]); z = lambda q: (q - q.mean()) / (q.std() + 1e-9); sc = z(L) * .6 + z(ch); scores = [sc[i::meter].mean() for i in range(meter)]; ph = int(np.argmax(scores))
    else: ph = int(np.argmin(np.abs(b - first))) % meter
    bars = b[ph::meter]; rms = librosa.feature.rms(y=y, hop_length=HOP)[0]; edges = [0.]
    bf = np.unique(np.concatenate([[0], np.clip(librosa.time_to_frames(bars, sr=SR, hop_length=HOP), 0, chroma.shape[1] - 1)])); loudness = lambda q, r: 20 * math.log10(np.sqrt((y[int(q * SR):max(int(r * SR), int(q * SR) + 1)] ** 2).mean()) + 1e-5); bar = step * meter
    if len(bf) > 5:                                                      # many small pieces first, then the most alike neighbours are joined
        db = librosa.amplitude_to_db(rms + 1e-5)[None][:, :chroma.shape[1]]; mf = librosa.feature.mfcc(y=y, sr=SR, hop_length=HOP, n_mfcc=12)[1:, :chroma.shape[1]]; X = np.vstack([chroma * .7, (mf - mf.mean(1, keepdims=True)) / (mf.std(1, keepdims=True) + 1e-6), np.repeat((db - db.mean()) / (db.std() + 1e-6), 5, 0)])
        bt = librosa.frames_to_time(bf, sr=SR, hop_length=HOP); ends = np.append(bf[1:], X.shape[1]); M_ = np.stack([X[:, i:max(j, i + 1)].mean(1) for i, j in zip(bf, ends)], 1); parts = [[i, i + 1] for i in range(M_.shape[1])]; most = int(np.clip(round(T / 12), 1, 12)); far = lambda p_, q_: float(np.linalg.norm(M_[:, p_[0]:p_[1]].mean(1) - M_[:, q_[0]:q_[1]].mean(1)))
        size = lambda q: (T if q[1] >= len(bt) else bt[q[1]]) - bt[q[0]]
        while len(parts) > 1:
            cost = [far(parts[i], parts[i + 1]) * math.sqrt(2 / (1 / size(parts[i]) + 1 / size(parts[i + 1]))) for i in range(len(parts) - 1)]; tiny = [i for i in range(len(parts) - 1) if min(size(parts[i]), size(parts[i + 1])) < 2.2 * bar]; k = min(tiny or range(len(cost)), key=lambda i: cost[i])
            if not tiny and len(parts) <= most and cost[k] > 3.5 * math.sqrt(bar): break
            parts[k:k + 2] = [[parts[k][0], parts[k + 1][1]]]
        edges = [0.] + [float(bt[q[0]]) for q in parts[1:]]
    edges += [T]; loud = [loudness(q, r) for q, r in zip(edges[:-1], edges[1:])]; top = max(loud); span = max(6., top - min(loud))
    on = librosa.onset.onset_detect(onset_envelope=env, sr=SR, hop_length=HOP); v = env[on]; lim = np.percentile(v, 70) if len(v) else 0;
    hits = [[round(float(librosa.frames_to_time(f, sr=SR, hop_length=HOP)) - .02, 3), round(float(min(1, q / (np.percentile(v, 97) + 1e-9))), 2)] for f, q in zip(on, v) if q >= lim]; R = lambda q: [round(float(x), 3) for x in q]
    return {"seconds": round(T, 4), "bpm": round(60 / step, 2), "meter": meter, "beats": R(b), "bars": R(bars), "hits": hits, "sections": [{"from": round(q, 3), "to": round(r, 3), "level": round(1 - (top - l) / span, 2)} for q, r, l in zip(edges[:-1], edges[1:], loud)],
            "rate": RATE, "low": R(level(y, hi=150)), "mid": R(level(y, 250, 2500)), "high": R(level(y, lo=5000, down=.1)), "energy": R(level(y, up=.5, down=1.2))}


def picture(y, J, path):
    from PIL import Image, ImageDraw, ImageFont
    W, H = 1800, 300; im = Image.new("RGB", (W, H), "#14161c"); d = ImageDraw.Draw(im); T = J["seconds"]; x = lambda t: t / T * W; f = ImageFont.load_default(16)
    for i, q in enumerate(J["sections"]): d.rectangle([x(q["from"]), 0, x(q["to"]) - 1, 26], fill=["#3b6ea5", "#a5573b", "#4f8f4a", "#8a5aa8", "#a08a35"][i % 5]); d.text((x(q["from"]) + 5, 4), f"{q['from']:.1f} s  {q['level']:.2f}", fill="white", font=f)
    for t in J["beats"]: d.line([(x(t), 40), (x(t), H - 26)], fill="#3a3f4c")
    for i, t in enumerate(J["bars"]): d.line([(x(t), 30), (x(t), H - 20)], fill="#f0f0f0"); (d.text((x(t) + 3, H - 20), str(i + 1), fill="#c0c0c0", font=f) if len(J["bars"]) < 60 or i % 4 == 0 else None)
    n = max(1, len(y) // W); m = np.abs(y[: n * W]).reshape(-1, n).max(1); m = m / m.max()
    for i, v in enumerate(m): d.line([(i, 160 - v * 85), (i, 160 + v * 85)], fill="#5aa9e6")
    d.line([(x(i / J["rate"]), 245 - v * 170) for i, v in enumerate(J["energy"])], fill="#ffcf5a", width=2); im.save(path)


y, _ = librosa.load(a.song, sr=SR, mono=True)
if a.do == "listen":
    J = {"file": os.path.basename(a.song), **listen(y, a.bpm, a.meter, a.first_bar)}
    if a.voice: v, _ = librosa.load(a.voice, sr=SR, mono=True); J["voice"] = [round(float(q), 3) for q in level(v, 150, 4000, up=.03, down=.07)]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); json.dump(J, open(a.out + ".json", "w")); picture(y, J, a.out + ".png"); print(f"{a.out}.json .png  {J['seconds']:.1f} s, about {J['bpm']:g} beats per minute, {len(J['beats'])} beats, {len(J['bars'])} bars (the first at {J['bars'][0]:.2f} s), {len(J['sections'])} sections: " + ", ".join(f"{q['from']:.1f}-{q['to']:.1f} s level {q['level']:.2f}" for q in J["sections"]))
else:
    J = json.load(open(a.analysis)) if a.analysis else listen(y); bars = np.array(J["bars"]); Y, sr = soundfile.read(a.song, always_2d=True) if a.song.lower().endswith((".wav", ".flac", ".ogg")) else (librosa.load(a.song, sr=None, mono=False)[0].T, librosa.get_samplerate(a.song)); Y = Y.reshape(len(Y), -1)
    if len(bars) <= a.bars: raise SystemExit(f"the song has {len(bars)} bars; ask for fewer than that")
    F = np.vstack([librosa.feature.chroma_cqt(y=y, sr=SR, hop_length=HOP), librosa.util.normalize(librosa.feature.mfcc(y=y, sr=SR, hop_length=HOP, n_mfcc=13), axis=1)]); step = float(np.median(np.diff(bars))); fr = lambda t: int(round(t * SR / HOP)); w = fr(step / 2); dist = lambda t, u: float(np.abs(F[:, fr(t):fr(t) + w] - F[:, fr(u):fr(u) + w]).mean()) if max(fr(t), fr(u)) + w < F.shape[1] else 9.
    opts = [(dist(bars[i], bars[i + a.bars]), i) for i in range(len(bars) - a.bars) if bars[i + a.bars] + .02 < len(y) / SR]
    if a.start is not None: i = int(np.argmin(np.abs(bars[: len(bars) - a.bars] - a.start))); score = dict((q, d) for d, q in opts).get(i, 9.)
    else: score, i = min(opts)
    t0, t1 = bars[i], bars[i + a.bars]; n0, n1 = int(t0 * sr), int(t1 * sr); seg = Y[n0:n1].copy(); x = min(int(a.blend * sr), n0)      # the end turns into what sounded just before the beginning
    if x > 32: u = np.linspace(0, math.pi / 2, x)[:, None]; seg[-x:] = seg[-x:] * np.cos(u) + Y[n0 - x:n0] * np.sin(u)
    frames = round(len(seg) / sr * a.fps); want = round(frames / a.fps * sr); seg = signal.resample(np.vstack([seg] * 3), want * 3, axis=0)[want:2 * want] if want != len(seg) else seg      # three in a row: the filter sees no edge
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); soundfile.write(a.out, seg, sr); typical = np.median([d for d, _ in opts]); print(f"{a.out}  bars {i + 1} to {i + a.bars}, from {t0:.2f} s, {want / sr:.3f} s = {frames} frames at {a.fps:g} (adjusted {abs(want / (n1 - n0) - 1) * 100:.2f} %). Where it joins, the music differs {score:.3f}; usual between bars that far apart {typical:.3f}")
