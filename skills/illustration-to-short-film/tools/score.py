#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "pillow"]
# ///
"""The sound of a film: reads the plan.json that film.py wrote and leaves in assets/ four tracks that together are the final mix.

  score.py make myfilm              music.wav (the song and what each scene adds to it), steps.wav, effects.wav, ambience.wav: 48 kHz, exactly as long as the film
  score.py list                     every sound that can be asked for, with its parameters: those of sound.py and the ones of this file; and the instruments of "play"
  score.py try boing --out /tmp/boing.wav size=1.5                    one alone
  score.py try marimba --out /tmp/m.wav chords="C Am F G" bpm=96      an instrument

The steps, the transitions, the bursts and whatever moves already have their sound; film.json adds more in "sounds", "ambience", "play" and "music" (see references/sound.md).
Recordings go in with {"file": "assets/sea.mp3", "at": [7.3]}. The same film gives the same samples."""
import argparse, json, math, os, re, sys
import numpy as np
from scipy import signal
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sound as S
from sound import SR, TAU, band, wander, swept, burst, bubble, add, lowpass, rise, span, secs, amp, db
NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
KINDS = {"": (0, 4, 7), "m": (0, 3, 7), "5": (0, 7, 12), "7": (0, 4, 10), "maj7": (0, 4, 11), "m7": (0, 3, 10), "sus4": (0, 5, 7), "sus2": (0, 2, 7), "dim": (0, 3, 6), "aug": (0, 4, 8), "6": (0, 4, 9), "add9": (0, 4, 14)}


def midi(n): m = re.fullmatch(r"([A-Ga-g])([#b]?)(-?\d)", str(n)); return float(n) if not m else NAMES[m[1].upper()] + {"#": 1, "b": -1, "": 0}[m[2]] + 12 * (int(m[3]) + 1)
def hz(m, cents=0.0): return 440 * 2 ** ((m - 69 + cents / 100) / 12)


def chord(name):
    m = re.fullmatch(r"([A-G])([#b]?)(.*)", name)
    if not m or m[3] not in KINDS: raise SystemExit(f"unknown chord {name}; write C, Am, F#m7, G5... with {', '.join(k or 'nothing' for k in KINDS)}")
    r = 60 + NAMES[m[1]] + {"#": 1, "b": -1, "": 0}[m[2]]; r -= 12 if r > 67 else 0; return tuple(r + k for k in KINDS[m[3]])


# ---------------------------------------------------------------- one note of each instrument: r = random numbers, f = frequency, d = how long it is held
def ping(d, f, tones, attack=.002): t = secs(span(d)); return sum(a * np.sin(TAU * f * k * t) * np.exp(-t * q) for k, a, q in tones) * np.minimum(1, t / attack)
def marimba(r, f, d=.5): x = ping(max(d, .5), f, ((1, 1, 9), (3.93, .35, 30))); return x + .1 * r.normal(size=len(x)) * np.exp(-secs(len(x)) * 260)
def steel(r, f, d=.9): t = secs(span(max(d, .9))); return (np.sin(TAU * f * t + .5 * np.sin(TAU * 5.5 * t)) * np.exp(-t * 5) + .55 * np.sin(TAU * 2.003 * f * t) * np.exp(-t * 7) + .3 * np.sin(TAU * 3.01 * f * t) * np.exp(-t * 13)) * np.minimum(1, t / .006)
def musicbox(r, f, d=1.6): return ping(max(d, 1.6), f, ((1, 1, 4), (2.01, .4, 7), (5.4, .22, 22)), .0015)
def piano(r, f, d=1.2): x = ping(max(d, 1.2) + .4, f, tuple((k * (1 + .0004 * k * k), .8 ** k / k ** .5, 2.2 + 1.1 * k) for k in range(1, 9)), .004); return lowpass(x, 2600) * rise((len(x) / SR - secs(len(x))) / .2)
def pluck(r, f, d=2.0, soft=.55):
    n = max(2, int(SR / f - .5)); b = signal.lfilter([soft, 1 - soft], 1, r.uniform(-1, 1, n)); a = np.zeros(n + 2); a[0] = 1; a[n] = a[n + 1] = -.498; return signal.lfilter([1], a, np.r_[b, np.zeros(span(max(d, .8)) - n)])
def bass(r, f, d=.5): t = secs(span(max(d, .3) + .1)); x = np.tanh(1.4 * (np.sin(TAU * f * t) + .35 * np.sin(TAU * 2 * f * t) * np.exp(-t * 5) + .12 * np.sin(TAU * 3 * f * t) * np.exp(-t * 9))) * np.exp(-t * 2.6); return x * np.minimum(1, t / .006) * rise((len(t) / SR - t) / .08)
def pad(r, f, d=2.0): t = secs(span(d + .5)); return sum(np.sin(TAU * f * k * t + .8 * np.sin(TAU * f * k * t)) for k in (.9965, 1.0035)) * rise(t / .35) * rise((d + .5 - t) / .5) * .5
def strings(r, f, d=2.0): t = secs(span(d + .4)); x = sum(signal.sawtooth(TAU * f * (k + .003 * np.sin(TAU * (5 + i * .3) * t + i)) * t) for i, k in enumerate((.997, 1, 1.004))); return lowpass(x, 2600) * rise(t / .3) * rise((d + .4 - t) / .4) * (.8 + .2 * np.sin(TAU * 7.5 * t))
def whistle(r, f, d=.5): t = secs(span(d + .1)); return (np.sin(TAU * (f * t + .004 * f * np.sin(TAU * 5.6 * t) / 5.6 * rise((t - .12) / .2))) + .02 * band(r, len(t), 1500, 5000)) * rise(t / .05) * rise((d + .1 - t) / .1)
def organ(r, f, d=1.0): t = secs(span(d + .1)); return sum(a * np.sin(TAU * f * k * t) for k, a in ((.5, .5), (1, 1), (2, .5), (3, .25), (4, .18))) * rise(t / .02) * rise((d + .1 - t) / .1)
def square(r, f, d=.3): t = secs(span(d)); return lowpass(np.sign(np.sin(TAU * f * t)) * np.exp(-t * 6), 7000) * rise(t / .002) * rise((d - t) / .01)
TONES = {f.__name__: f for f in (marimba, steel, musicbox, piano, pluck, bass, pad, strings, whistle, organ, square)}


# ---------------------------------------------------------------- effects that sound.py does not have
def notes(r, pitch=1.0, notes="C4 E4 G4 C5", on="pluck", spread=.017, size=1.0):
    """notes one after another: a strummed chord (spread .017), a run that climbs (.05). on = any instrument; they are in tune with the song"""
    q = notes.split() if isinstance(notes, str) else notes; y = np.zeros(span(2.6 * size + spread * len(q))); [add(y, k * spread * SR, TONES[on](r, hz(midi(m), notes_cents[0]) * pitch, 2.4 * size)) for k, m in enumerate(q)]; return y


notes_cents = [0.0]


def step(r, on="stone", pitch=1.0, size=1.0):
    """a footstep. on = stone, wood, metal, wet, snow, gravel, grass, sand, moon"""
    if on == "sand": u = secs(span(.2)); return band(r, len(u), 1300, 5200, -1) * np.sin(np.clip(u / .15, 0, 1) * np.pi) ** 1.3 * .3 + np.sin(TAU * 85 * pitch * u) * np.exp(-u * 40) * .6
    if on == "moon": u = secs(span(.42)); return np.sin(TAU * (74 * u + 7 * np.exp(-u * 16)) * pitch) * np.exp(-u * 13) * .85 + band(r, len(u), 500, 1800) * np.exp(-u * 20) * .1
    return S.step(r, on, pitch, size)


def key(r, pitch=1.0, size=1.0):
    """one key of a keyboard"""
    n = span(.11); t = secs(n); x = band(r, n, 1900 * pitch, 6500) * np.exp(-t * 260) + .55 * np.sin(TAU * 190 * pitch * t) * np.exp(-t * 95) * size; return x + .4 * np.roll(band(r, n, 2600 * pitch, 8000) * np.exp(-t * 330), span(.052)) * (t > .052)


def blip(r, pitch=1.0, size=1.0, up=0.0):
    """a small electronic signal: a window that opens, a message. up = octaves that it climbs (or falls, negative)"""
    n = span(.07 * size); t = secs(n); f = 780 * pitch * 2 ** (up * t / (.07 * size)); ph = TAU * np.cumsum(f) / SR; return lowpass((.5 * np.sign(np.sin(ph)) + .5 * np.sin(ph)) * rise(t / .002) * rise((n / SR - t) / .008), 6500)


def coin(r, pitch=1.0, size=1.0):
    """a coin in a video game"""
    y = np.zeros(span(.7 * size)); add(y, 0, square(r, 988 * pitch, .08)); add(y, span(.075), square(r, 1319 * pitch, .55 * size)); return y


def boing(r, pitch=1.0, size=1.0):
    """a spring, a cartoon jump"""
    n = span(.75 * size); t = secs(n); u = t / (.75 * size); f = 150 * pitch * (1 + .9 * u) * (1 + .33 * np.sin(TAU * (15 - 7 * u) * t) * np.exp(-u * 2.2)); ph = TAU * np.cumsum(f) / SR; return (np.sin(ph) + .5 * np.sin(2 * ph) + .28 * np.sin(3 * ph)) * np.exp(-u * 4.2) * rise(t / .004)


def slide(r, pitch=1.0, size=1.0, up=1.25):
    """a whistle that slides up (or down, with up negative). up = octaves, size = seconds"""
    n = span(size); t = secs(n); u = t / size; f = 330 * pitch * 2 ** (up * np.sin(u * np.pi / 2)); return np.sin(TAU * np.cumsum(f) / SR + .3 * np.sin(TAU * 6 * t)) * np.sin(np.pi * u) ** 1.2


def scribble(r, pitch=1.0, size=1.0):
    """a pencil that fills the paper. size = seconds"""
    n = span(size); t = secs(n); w = np.abs(np.sin(TAU * 4.6 * np.cumsum(1 + .25 * wander(r, n, .2)) / SR)) ** .7; return swept(r, n, 2300 * pitch * (1 + .5 * w[:: max(1, n // 400)]), .55) * w * (1 + .5 * wander(r, n, .004, 3)) * rise(t / .03) * rise((size - t) / .05)


def surf(r, pitch=1.0, size=1.5):
    """a wave that comes over everything. size = seconds"""
    n = span(size); u = np.linspace(0, 1, n); e = np.sin(u ** .8 * np.pi) ** 2; y = (band(r, n, 250 * pitch, 1500) + .7 * band(r, n, 1500, 6500) * u) * e; [add(y, r.uniform(.15, .9) * n, bubble(r, r.uniform(700, 2200), r.uniform(5, 14), .6), r.uniform(.1, .35)) for _ in range(int(18 * size))]; return y


def rocket(r, pitch=1.0, size=1.0):
    """something that takes off"""
    n = span(2.1 * size); t = secs(n); u = t / (2.1 * size); return band(r, n, 90 * pitch, 900) * rise(t / .12) * np.exp(-t * 1.3 / size) * (.8 + .2 * np.sin(TAU * 17 * t)) + .1 * np.sin(TAU * np.cumsum(240 * pitch * 2 ** (1.7 * u)) / SR) * np.sin(np.pi * u)


def riser(r, pitch=1.0, size=4.0, up=1.5):
    """strings that climb without rest and stop dead: put it so that it ends where the blow falls. size = seconds, up = octaves"""
    n = span(size); t = secs(n); u = t / size; k = 2 ** (up * u ** 2.2); y = 0
    for i, m in enumerate((69, 70, 73.5, 75, 76.3, 81.2)): y = y + signal.sawtooth(TAU * np.cumsum(hz(m) * pitch * k * (1 + .006 * np.sin(TAU * (5 + .37 * i) * t + i))) / SR) * (.65 + .35 * np.sin(TAU * (9.3 + i * .6) * t + i * 2))
    return lowpass(signal.sosfilt(signal.butter(2, 350, "high", fs=SR, output="sos"), y), 5200) * (.12 + .88 * u ** 1.7) * rise(t / .3) * rise((size - t) / .02)


def braam(r, pitch=1.0, size=1.0):
    """a low blast, the arrival of something enormous"""
    n = span(2.8 * size); t = secs(n); f = 55 * pitch; x = sum(signal.sawtooth(TAU * f * k * (1 + d) * t + i) for i, (k, d) in enumerate(((1, 0), (1, .004), (1.5, -.003), (2, .002)))); return np.tanh(lowpass(x, 900) * 2.2) * np.exp(-t * 1.4 / size) * rise(t / .015) + .5 * np.sin(TAU * f / 2 * t) * np.exp(-t * 1.2)


MOUTH = {"a": (780, 1450, 2550, 1, .02), "e": (480, 2000, 2650, 1, .02), "i": (300, 2300, 2900, .7, .03), "o": (480, 950, 2500, .95, .01), "u": (330, 800, 2300, .8, .01), "s": (480, 2000, 2650, 0, .8), "t": (480, 2000, 2650, 0, .55), "k": (400, 2300, 2900, .5, .3), "m": (280, 1100, 2300, .22, .02), "l": (380, 1300, 2500, .5, .02), "r": (420, 1300, 1700, .45, .04), "h": (600, 1500, 2500, .12, .15), "f": (600, 1500, 2500, .05, .35), " ": (480, 1500, 2500, 0, 0)}


def whisper(r, pitch=1.0, say="te veo", size=1.0):
    """a voice that breathes some syllables. say = a few words, better with many vowels; it is more a presence than a phrase"""
    alike = {"q": "k", "c": "k", "g": "k", "v": "f", "b": "m", "p": "t", "d": "t", "n": "m", "z": "s", "x": "s", "j": "h", "y": "i", "w": "u", "ñ": "m"}; seq = [q for ch in say.lower().translate(str.maketrans("áéíóúü", "aeiouu")) for q in [alike.get(ch, ch)] if q in MOUTH]; hop, nf = 240, 1024; fr = np.fft.rfftfreq(nf, 1 / SR); M = []
    for q in seq or ["h"]: M += [MOUTH[q]] * max(1, int({"t": .035, "k": .035, " ": .07, "s": .09, "f": .07}.get(q, .15 if q in "aeiou" else .07) * size * SR / hop))
    M = np.array(M, float); w = np.hanning(9) / np.hanning(9).sum(); M = np.stack([np.convolve(np.pad(M[:, i], 4, "edge"), w, "valid") for i in range(5)], 1); F = M[:, :3] * pitch; H = sum(g / (1 + ((fr - F[:, [i]]) / bw) ** 2) for i, (g, bw) in enumerate(((.55, 90), (1., 130), (.8, 190)))) * M[:, [3]] + M[:, [4]] * np.exp(-((fr - 5200) / 2300) ** 2)
    x = r.normal(size=(len(M) + 6) * hop); _, _, Z = signal.stft(x, SR, nperseg=nf, noverlap=nf - hop); k = min(Z.shape[1], len(M)); Z = Z[:, :k] * H[:k].T; _, y = signal.istft(Z, SR, nperseg=nf, noverlap=nf - hop); return np.pad(y, (0, 2400))


OWN = {f.__name__: f for f in (step, notes, key, blip, coin, boing, slide, scribble, surf, rocket, riser, braam, whisper)}; EFFECTS = {**S.EFFECTS, **OWN}; AMBIENCES = S.AMBIENCES


# ---------------------------------------------------------------- "play": what an instrument does with the chords. i = eighth since the beginning of the film -> [(note, seconds, loudness, side, delay)]
def part(name, i, c, P, r, new):
    b, e, half = i // 2, i % 2, P / 2; root, third, fifth = c
    if name == "marimba": return [(c[(i // 2) % 3] + 12, .5, .8, .35 * (-1) ** i, 0)] if e or i % 8 == 0 else []
    if name == "steel": q = (0, None, 2, 1, None, 2, 1, None)[i % 8]; return [] if q is None else [(c[q] + 12, .9, .75, .4 * math.sin(i), 0)]
    if name == "musicbox": return [(c[(0, 1, 2, 1)[i % 4]] + 24, 1.6, .7, .45 * math.sin(i * 1.3), 0)]
    if name == "piano": return [(root - 12, P * 1.8, .8, -.1, 0)] * (i % 8 == 0) + [(m, P * .9, .5, .12 * k, 0) for k, m in enumerate(c)] * (i % 4 == 2)
    if name == "pluck": g = (1, 0, .7, .5, 0, .5, .75, .45)[i % 8]; q = (c[0], c[1], c[2], c[0] + 12); q = q if not e else q[::-1]; return [(m + 0, .8, g * .55, -.25, k * .011) for k, m in enumerate(q)] if g else []
    if name == "bass": return [((root, fifth, root + 12, fifth)[b % 4] - 24, P * .85, 1.0, 0, 0)] if not e else []
    if name == "pad": return [(m, new, .5, .35 * (k - 1), 0) for k, m in enumerate(c)] if new else []
    if name == "strings": return [(m + 12, new, .4, .4 * (k - 1), 0) for k, m in enumerate(c)] if new else []
    if name == "organ": return [(m, P * .4, .4, .2, 0) for m in c] if e else []
    if name == "whistle": return [] if e else [(c[int(r.integers(0, 3))] + 12, P * (1.9 if r.random() < .3 else .9), .6, .1, 0)] if r.random() < .8 else []
    if name == "square": return [(c[(0, 2, 1, 2)[i % 4]] + 12, half * .8, .5, .3 * (-1) ** i, 0)]
    raise SystemExit(f"\"play\" has {', '.join([*TONES, *DRUMS])}, and not {name}")


def beatbox(name, i, r):
    e = i % 2
    if name == "drums":
        t = secs(span(.25)); y = np.sin(TAU * np.cumsum(48 + 90 * np.exp(-t * 40)) / SR) * np.exp(-t * 14) if i % 8 in (0, 5) else np.zeros(len(t)); y = y + burst(r, len(t), 900, 5200, 38) * (.55 if i % 8 in (2, 6) else 0); return y + burst(r, len(t), 5000, 12000, 16 if not e else 26, .006) * (.10 if not e else .16)
    if name == "snaps": return burst(r, span(.2), 1500, 5200, 12) * .8 + burst(r, span(.2), 700, 2200, 30, .004) * .25 if i % 4 == 2 else None
    if name == "shaker": n = span(.07); return band(r, n, 5000, 11000) * np.sin(np.linspace(0, np.pi, n)) ** 1.5 * (.3 if e else .18)
    if name == "sleigh": return sum(np.pad(ping(.35, f + r.uniform(-90, 90), ((1, .12, 16 + 3 * k),)), (int(r.uniform(0, 850)), 900))[:span(.35)] for k, f in enumerate((4200, 5100, 6000, 6900, 7800))) * (1 if i % 4 else 1.4) if not e else None
    if name == "kick": t = secs(span(.5)); return np.tanh(np.sin(TAU * np.cumsum(38 + 150 * np.exp(-t * 34)) / SR) * np.exp(-t * 7) * 2.4) if not e else None
DRUMS = ("drums", "snaps", "shaker", "sleigh", "kick")


def band_of(P, n, scenes, tune, cents):
    """what the instruments of each scene add to the song, or all the music if there is none"""
    b = 60 / P["bpm"]; ch = [chord(c) for c in (tune["chords"].split() if isinstance(tune["chords"], str) else tune["chords"])]; every = tune.get("beats", 2) * 2; y = np.zeros((2, n)); end = P["seconds"] if not P.get("ending") or P["ending"]["how"] == "none" else P["ending"]["from"]; places = {"musicbox": .35, "steel": .2, "whistle": .3, "pad": .4, "strings": .35, "marimba": .15}
    for s in scenes:
        a, z = s["from"], min(end, s["from"] + s["length"])
        for q in s["play"]:
            q = {"on": q} if isinstance(q, str) else q; name = q["on"]; r = S.generator(P.get("seed", 1), s["id"], name); x = np.zeros((2, n))
            for i in range(math.ceil(a / b * 2 - 1e-6), math.ceil(z / b * 2 - 1e-6)):
                t = i * b / 2; c = ch[i // every % len(ch)]; first = i % every == 0 or i == math.ceil(a / b * 2 - 1e-6); new = min((every - i % every) * b / 2, z - t) if first else 0
                if name in DRUMS: d = beatbox(name, i, r); hits = [] if d is None else [(d, 1, .15 if name == "shaker" else 0, 0)]
                else: hits = [(TONES[name](r, hz(m, cents), d), g, side, w) for m, d, g, side, w in part(name, i, c, b, r, new)]
                for d, g, side, w in hits: k = g * r.uniform(.92, 1.06); at = (t + w) * SR; [add(x[e], at, d, k * math.sqrt(1 + (side if e else -side))) for e in (0, 1)]
            wet = places.get(name, .08); x = x + S.echo(S.generator(3, name), x, S.SPACES["hall"], wet) if wet else x; w = S.weigh(x[:, int(a * SR):int(z * SR) + 1]); y += x * .035 / (np.sqrt(np.mean(w ** 2)) + 1e-9) * amp({"shaker": -9, "sleigh": -9, "whistle": -1, "bass": 1, "drums": 0, "snaps": -6, "pad": -3, "strings": -4}.get(name, 0) + q.get("level", 0))
    return y


def curve(v, T):
    """a number, or {second: value}"""
    if not isinstance(v, dict): return float(v)
    k = sorted((float(a), float(b)) for a, b in v.items()); return np.interp(T, [a for a, _ in k], [b for _, b in k])


def song(root, m, n, T):
    x = S.read(os.path.join(root, m["file"]), m.get("start", 0)); x = np.pad(x, ((0, 0), (0, max(0, n - x.shape[1]))))[:, :n]
    if m.get("stop"):                                                    # the tape that somebody holds: [second, how long it takes]
        t0, d = m["stop"] if isinstance(m["stop"], list) else (m["stop"], 1.2); u = np.clip((T - t0) / d, 0, 1); pos = np.cumsum(1 - u) ; x = np.stack([np.interp(pos, np.arange(n), c) for c in x]) * (1 - u ** 3)
    if m.get("wobble"): q = np.arange(n) + SR * .002 * m["wobble"] * (np.sin(TAU * .55 * T) + .33 * np.sin(TAU * 3.1 * T + 1)); x = np.stack([np.interp(q, np.arange(n), c) for c in x])
    L = S.loudness(x); return x * amp(-16 - L if L > -90 else 0) * amp(curve(m.get("level", 0), T))


def lay(P, group, n, T, root, table):
    """a group of sounds, each where it goes, in the space of the film"""
    seed = P.get("seed", 1); sp = S.SPACES.get(P["space"]) or sys.exit(f"space is {', '.join(S.SPACES)}"); dry, sent = np.zeros((2, n)), np.zeros((2, n)); out = 0
    for i, s in enumerate(P["sound"][group]):
        s = dict(s); name, file = s.pop("sound", None), s.pop("file", None); s.pop("name", None); at = s.pop("at", None); at = [at] if isinstance(at, (int, float)) else at; one = at is not None; f = (EFFECTS if one else AMBIENCES).get(name)
        if not file and not f: raise SystemExit(f"unknown {'effect' if one else 'ambience'} '{name}'. " + (f"There are {', '.join(EFFECTS)}" if one or name not in EFFECTS else f"It is an effect: say when, with \"at\": [seconds]") + (f". Ambiences: {', '.join(AMBIENCES)}" if not one else ""))
        lev, pan, wet, fr, to, fade, vary = (s.pop(k, d) for k, d in (("level", 0), ("pan", 0), ("wet", None), ("from", 0), ("to", None), ("fade", None), ("vary", .06))); known = S.options(f, 1 if one else 2) if f else {"trim": 0}; bad = [k for k in s if k not in known and not k.startswith("_")]; label = name or os.path.basename(file)
        if bad: raise SystemExit(f"{label}: '{bad[0]}' is not one of its parameters: {', '.join([*known, 'level', 'pan', 'wet', 'vary' if one else 'from, to, fade'])}")
        r = S.generator(seed, group, i, name or label); s = {k: v for k, v in s.items() if k in known}; y = np.zeros((2, n)); T_ = P["seconds"]; P_ = np.clip(curve(pan, T), -1, 1)
        if one:
            clip = S.read(os.path.join(root, file), s.pop("trim", 0)).mean(0) if file else None; mono = np.zeros(n)
            for t in at:
                t, k = t if isinstance(t, list) else (t, 1.0)
                if file: x = clip
                else: q = dict(s); q["pitch"] = q.get("pitch", 1.0) * (1 + (0 if name == "notes" else r.uniform(-vary, vary))); x = f(r, **q)
                w = S.weigh(np.pad(x, (0, 2400))); x = x * .2 / np.sqrt(max(np.convolve(w ** 2, np.ones(2400) / 2400, "valid").max(), 1e-12)); x = x * np.minimum(1, np.arange(len(x))[::-1] / 240); add(mono, int(round(t * SR)), x, k * r.uniform(1 - vary, 1 + vary))
            y = np.stack([mono, mono])
        else:
            to = T_ if to is None else min(to, T_); a, b = int(max(0, fr) * SR), min(n, int(to * SR)); m = b - a
            if m < SR // 4: continue
            x = S.read(os.path.join(root, file), s.pop("trim", 0)) if file else f(r, m, **s)
            if file and x.shape[1] < m: k = min(SR // 2, x.shape[1] // 4); u = np.sqrt(np.linspace(0, 1, k)); z = x[:, :-k].copy(); z[:, :k] = z[:, :k] * u + x[:, -k:] * u[::-1]; x = np.concatenate([x[:, :k] * u[::-1] * 0 + x[:, :k], z[:, k:]] + [z] * (m // z.shape[1] + 1), 1)      # a short recording goes on, joined to itself
            x = x[:, :m]; x = x * .05 / np.sqrt(np.mean(S.weigh(x) ** 2) + 1e-15); fi, fo = fade if isinstance(fade, list) else [fade or .3] * 2; u = secs(m); y[:, a:b] = x * rise(u / max(fi, 1e-3)) * rise((m / SR - u) / max(fo, 1e-3))
        y = y * np.stack([np.sqrt(1 - P_) * np.ones(n), np.sqrt(1 + P_) * np.ones(n)]) * amp(curve(lev, T)); dry += y; sent += y * (sp[3] if wet is None else wet); table.append((group, label + (f" {s['on']}" if "on" in s else ""), len(at) if one else 0, at[0] if one and at else fr)); out += 1
    return dry + S.echo(S.generator(seed, group, "space"), sent, sp, 1.0) if out else dry


BASE = dict(music=0, steps=-13, effects=-7, ambience=-7)                   # how the four tracks sit against a song at -16 LUFS


def make(root):
    J = os.path.join(root, "plan.json")
    if not os.path.exists(J): raise SystemExit(f"{J} is missing: film.py build {root}")
    P = json.load(open(J, encoding="utf-8")); n = int(round(P["seconds"] * SR)); T = secs(n); G, table = {}, []; tune, m = P.get("tune"), P.get("music"); cents = 0.0
    if m and os.path.exists(os.path.splitext(os.path.join(root, m["file"]))[0] + ".json"): cents = json.load(open(os.path.splitext(os.path.join(root, m["file"]))[0] + ".json")).get("cents", 0.0)
    cents = (tune or {}).get("cents", cents); notes_cents[0] = cents; y = song(root, m, n, T) if m else np.zeros((2, n)); played = [s for s in P["scenes"] if s["play"]]
    if m and P.get("ending") and P["ending"]["how"] == "circle" and m.get("cut", False): y = y * rise((P["ending"]["from"] - T) / .05 + 1)
    if played: b = band_of(P, n, played, tune, cents); L = S.loudness(b); y = y + b * (1 if m else amp(-16 - L)) * amp(tune.get("level", 0))
    G["music"] = y
    for g in ("steps", "effects", "ambience"): G[g] = lay(P, g, n, T, root, table)
    G = {g: x * amp(BASE[g] + P["levels"].get(g, 0)) for g, x in G.items()}; hp = signal.butter(2, 24, "highpass", fs=SR, output="sos"); G = {g: signal.sosfilt(hp, x, axis=1) * rise(T / .004) * rise((P["seconds"] - T) / .06) for g, x in G.items()}; mix = sum(G.values()); had = S.loudness(mix)
    if had < -90: raise SystemExit("silence: the film has no music, no steps and no sounds")
    want = P["loudness"] if m or played else min(P["loudness"], -20); k = amp(want - had); lim, cut = S.limit(mix * k, amp(-3), False)      # 3 dB free: compressing the video pushes the peaks up
    flat = np.abs(mix * k).max(0); ratio = np.where(flat > 1e-6, np.abs(lim).max(0) / np.maximum(flat, 1e-6), 1.0); os.makedirs(os.path.join(root, "assets"), exist_ok=True)
    for g, x in G.items(): x = x * k * ratio; S.write(os.path.join(root, "assets", g + ".wav"), x); print(f"  assets/{g + '.wav':13} {S.loudness(x):6.1f} LUFS")
    for g, l, c, t in table: print(f"    {g:9} {l:22}" + (f" {c} times, the first at {t:.2f} s" if c else f" from {t:.2f} s"))
    print(f"together: {S.loudness(lim):.1f} LUFS, peak {db(np.abs(lim).max()):.1f} dB" + (f", the limiter took {-cut:.1f} dB at most" if cut < -.1 else "") + (f"; added instruments tuned {cents:+.0f} cents, as the song" if cents and (played or any(q.get('sound') == 'notes' for q in P['sound']['effects'])) else ""))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="do", required=True); c = s.add_parser("make"); c.add_argument("folder", nargs="?", default="."); s.add_parser("list"); c = s.add_parser("try"); c.add_argument("sound"); c.add_argument("--out", required=True); c.add_argument("set", nargs="*", help="name=value"); a = p.parse_args()
    if a.do == "make": return make(a.folder)
    if a.do == "list":
        for title, d, k in (("Effects, with \"at\": [seconds]", EFFECTS, 1), ("Ambiences, with \"from\" and \"to\"", AMBIENCES, 2)):
            print(title); [print(f"  {q:9} {' '.join((f.__doc__ or '').split())}\n            " + ", ".join(f"{o}={v!r}" for o, v in S.options(f, k).items())) for q, f in d.items()]
        return print("Instruments for \"play\" and for the effect `notes`\n  " + ", ".join(TONES) + "\nRhythm, only for \"play\"\n  " + ", ".join(DRUMS) + "\nChords\n  a note and " + ", ".join(k or "nothing" for k in KINDS) + "\nSpaces\n  " + ", ".join(S.SPACES))

    def val(v):
        try: return json.loads(v)
        except ValueError: return v
    o = {k: val(v) for k, v in (z.split("=", 1) for z in a.set)}; name = a.sound
    if name in EFFECTS: x = EFFECTS[name](S.generator(1, name), **o); x = np.stack([x, x]); x = np.pad(x, ((0, 0), (0, SR // 2)))
    elif name in AMBIENCES: x = AMBIENCES[name](S.generator(1, name), int(o.pop("seconds", 6) * SR), **o)
    elif name in TONES or name in DRUMS: Q = {"bpm": o.get("bpm", 96), "seconds": 8 * 120 / o.get("bpm", 96)}; x = band_of(Q, int(Q["seconds"] * SR) + SR, [{"id": "x", "from": 0, "length": Q["seconds"], "play": [name]}], {"chords": o.get("chords", "C Am F G"), "beats": 4}, 0)
    else: raise SystemExit(f"unknown sound '{name}'; score.py list")
    x = x * amp(-20 - S.loudness(x)); S.write(a.out, S.limit(x, amp(-1.5), False)[0]); print(f"{a.out}  {x.shape[1] / SR:.2f} s")


if __name__ == "__main__": main()
