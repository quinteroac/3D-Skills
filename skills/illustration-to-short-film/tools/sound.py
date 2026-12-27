#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy", "scipy", "pillow"]
# ///
"""Sound made by code, in time with the picture: effects and ambiences written with numbers, no recordings and no AI model.

  sound.py hear video/h3.mp4 --out analisis/golpes.json                  when things sound in a video: hits, beat, loudness (+ .png to look at)
  sound.py make sonido.json --out renders/sonido.wav [--stems DIR]       the score -> stereo WAV, 48 kHz, as long as the picture (+ .png)
  sound.py list                                                          every effect and ambience, with its own parameters
  sound.py try wings --out /tmp/wings.wav size=1.4 pitch=.8              one alone

The score is a JSON file; everything is in references/sound.md. The smallest one:
  {"frames": 124, "fps": 24, "space": "cathedral", "sounds": [{"sound": "wind", "level": -4}, {"sound": "wings", "at": [40, 62]}]}

The same score and seed give the same samples, and changing one sound does not touch the others. With "loop": true the end joins the beginning without a seam."""
import argparse, inspect, json, math, os, subprocess, sys, wave
import numpy as np
from scipy import fft, signal
from scipy.ndimage import maximum_filter1d, minimum_filter1d

SR, TAU = 48000, 2 * np.pi
db = lambda x: 20 * np.log10(np.maximum(x, 1e-9)); amp = lambda d: 10 ** (np.asarray(d, float) / 20); span = lambda s: max(8, int(round(s * SR))); secs = lambda n: np.arange(n) / SR
rise = lambda x: .5 - .5 * np.cos(np.pi * np.clip(x, 0, 1)); rms = lambda x: float(np.sqrt(np.mean(np.square(x)))) + 1e-12


# ---------------------------------------------------------------- pieces that the sounds are made of
def band(r, n, lo, hi, tilt=0.0, slope=2):
    """Noise between two frequencies with soft edges, loudness 1. Its end joins its beginning. tilt in dB per octave."""
    m = fft.next_fast_len(n, True) if n > 1 << 16 and not getattr(r, "loop", False) else n; f = np.fft.rfftfreq(m, 1 / SR); f[0] = f[1]
    g = (f / 1000) ** (tilt / 6.02) / np.sqrt((1 + (f / hi) ** (2 * slope)) * (1 + (lo / f) ** (2 * slope))); g[0] = 0
    x = np.fft.irfft(g * (r.normal(size=len(f)) + 1j * r.normal(size=len(f))), m)[:n]; return x / rms(x)


def wander(r, n, every, sharp=1.0):
    """A curve from -1 to 1 that changes about once every so many seconds, also without a seam."""
    k = max(3, round(n / SR / every)); v = r.uniform(-1, 1, k); v = np.append(v, v[0] if getattr(r, "loop", False) else r.uniform(-1, 1)); t = np.arange(n) / n * k; i = t.astype(int); return v[i] + (v[i + 1] - v[i]) * rise((t - i) * sharp)


def swept(r, n, centre, width):
    """Noise whose pitch moves: centre = one frequency per sample (or a short curve), width = octaves."""
    N, H = 1024, 256; c = np.interp(np.linspace(0, 1, n // H + 5), np.linspace(0, 1, len(centre)), np.log2(centre)); x = r.normal(size=n + 4 * N); w = np.hanning(N + 1)[:N]; f = np.log2(np.maximum(np.fft.rfftfreq(N, 1 / SR), 20)); y = np.zeros(n + 4 * N)
    for i in range(len(c)): y[i * H:i * H + N] += np.fft.irfft(np.fft.rfft(x[i * H:i * H + N] * w) * np.exp(-.5 * ((f - c[i]) / width) ** 2), N) * w
    y = y[N // 2:N // 2 + n]; return y / rms(y)


def loose(r, n, centre, width):
    """swept noise that also closes in a loop"""
    if not getattr(r, "loop", False): return swept(r, n, centre, width)
    m = SR // 4; x = swept(r, n + m, np.append(centre, centre[:max(1, len(centre) * m // n)]), width); f = np.sqrt(np.linspace(0, 1, m)); x[:m] = x[:m] * f + x[n:n + m] * f[::-1]; return x[:n]


def ring(r, n, modes, vary=.01):
    """Something struck: (frequency, how long it rings in ms, strength) for each of its tones."""
    t = secs(n); return sum(a * r.uniform(.8, 1.2) * np.sin(TAU * f * r.uniform(1 - vary, 1 + vary) * t + r.uniform(-1, 1)) * np.exp(-t * 1000 / (d * r.uniform(.88, 1.12))) for f, d, a in modes) * rise(t / .0003)


def burst(r, n, lo, hi, ms, attack=.0004): t = secs(n); x = band(r, n, lo, hi) * np.exp(-t * 1000 / ms) * rise(t / attack); return x / (np.abs(x).max() + 1e-9)


def bubble(r, f, ms, up=.5):
    """A drop that closes over a bit of air: a short tone that climbs."""
    n = span(ms * .006); t = secs(n); return np.sin(TAU * np.cumsum(f * (1 + up * t * 1000 / (ms * 6))) / SR) * np.exp(-t * 1000 / ms) * rise(t / .0008)


def add(y, at, x, k=1.0, loop=False):
    """Adds x to y from sample `at`; in a loop, what does not fit goes on at the beginning."""
    n = y.shape[-1]; at = int(round(at))
    if loop:
        for a in range(0, len(x), n): i = (at + a) % n; p = x[a:a + n]; c = min(len(p), n - i); y[i:i + c] += p[:c] * k; y[:len(p) - c] += p[c:] * k
        return y
    a, b = max(0, at), min(n, at + len(x))
    if b > a: y[a:b] += x[a - at:b - at] * k
    return y


def shower(r, n, rate, one, amount=None):
    """Many small sounds at random moments: rate per second, one(rng) makes each of them, amount = curve 0..1 of how many are left in."""
    y = np.zeros(n)
    for at in np.sort(r.integers(0, n, r.poisson(rate * n / SR))):
        x = one(r)
        if amount is None or r.random() < amount[at]: add(y, at, x, loop=getattr(r, "loop", False))
    return y


def lowpass(x, hz, order=2): return signal.sosfilt(signal.butter(order, min(hz, SR * .45), fs=SR, output="sos"), x)
def pair(r, make): return np.stack([make(r), make(r)])      # left and right, alike but not equal


# ---------------------------------------------------------------- effects: one moment. r = random numbers; what follows can be changed in the score
MODES = {"wood": [(96, 30, 1), (188, 24, .8), (415, 13, .55), (830, 8, .35), (1490, 5, .2)], "stone": [(88, 13, 1), (212, 9, .7), (660, 5, .35), (1750, 3, .25)], "metal": [(212, 190, .5), (487, 260, .8), (921, 210, .7), (1433, 160, .55), (2210, 120, .45), (3370, 80, .3), (5120, 50, .2)],
         "glass": [(1180, 60, .5), (2240, 90, .8), (3710, 70, .7), (5260, 50, .5), (7430, 30, .3)], "soft": [(62, 40, 1), (118, 26, .6), (190, 14, .3)]}


def step(r, on="stone", pitch=1.0, size=1.0):
    """a footstep. on = stone, wood, metal, wet, snow, gravel, grass"""
    n = span(.36 * size); t = secs(n); y = np.zeros(n); toe = r.uniform(.09, .115) * size; soft = on in ("snow", "grass", "gravel"); m = {"wood": [(170, 26, 1), (345, 20, .9), (610, 12, .5)], "metal": [(310, 60, .5), (640, 80, .6), (1130, 50, .5), (2050, 30, .3)]}.get(on)
    for at, k, hi in ((0, 1, 1), (toe, .38, 1.33)):                      # the heel knocks, and then the sole comes down
        x = band(r, n, 440 * pitch * hi, 2500 * pitch * hi, -2.8) * rise(t / .0034) * np.exp(-t / .010) + burst(r, n, 1500, 9000, 2.2, .0002) * .1 + .15 * np.sin(TAU * 130 * pitch * t * (1 + .5 * np.exp(-t / .01))) * np.exp(-t / .022); add(y, at * SR, (x + (ring(r, n, [(f * pitch * hi, d, a) for f, d, a in m], .06) * .5 if m else 0)) * (.12 if soft else 1), k)
    if not soft: y += band(r, n, 1200, 7000, -2) * .045 * np.exp(-((t - toe) / (.05 * size)) ** 2)      # and it drags a little
    if on == "wet": y += band(r, n, 900, 6500) * .16 * np.exp(-t / .07) * rise(t / .012); [add(y, span(r.uniform(.02, .22)), bubble(r, r.uniform(600, 2400), r.uniform(5, 14)), r.uniform(.08, .3)) for _ in range(9)]
    if soft: d = {"snow": (500, 5200, 520, 1.1), "grass": (900, 7000, 240, 1.6), "gravel": (500, 6500, 420, 2.6)}[on]; g = np.exp(-((t - .06 * size) / (.055 * size)) ** 2) + .5 * np.exp(-((t - .16 * size) / (.04 * size)) ** 2); y += shower(r, n, d[2], lambda q: burst(q, 400, d[0], d[1], d[3]) * q.exponential(.4), g)
    return y


def impact(r, of="stone", pitch=1.0, size=1.0):
    """a blow or a fall. of = stone, wood, metal, glass (it breaks), soft"""
    n = span((.7 + .9 * (of in ("metal", "glass"))) * size); t = secs(n); boom = np.sin(TAU * np.cumsum(48 + 75 * np.exp(-t / .025)) * pitch / SR) * np.exp(-t / (.11 * size)) * rise(t / .001); m = [(f * pitch / size ** .5, d * size * 1.6, a) for f, d, a in MODES[of]]
    y = boom * {"glass": .15, "metal": .5}.get(of, 1.0) + ring(r, n, m, .03) * .8 + burst(r, n, 90, 900, 55 * size, .0006) * {"glass": .1, "soft": .9}.get(of, 1.1) + burst(r, n, 500, 6000, 12 * size) * (.15 if of == "soft" else .8)
    if of in ("stone", "wood"): y += shower(r, n, 130, lambda q: burst(q, 1500, q.uniform(200, 900), q.uniform(2500, 6000), q.uniform(2, 9)) * q.exponential(.2), np.exp(-t / (.2 * size)))
    if of == "glass": y += shower(r, n, 210, lambda q: ring(q, 5000, [(q.uniform(2200, 9500), q.uniform(6, 34), 1), (q.uniform(3000, 11000), 9, .6)]) * q.exponential(.3), np.exp(-t / (.34 * size)))
    return y


def wings(r, pitch=1.0, size=1.0, feathers=1.0):
    """one beat of big wings: the push of air and the feathers. size 1 = as large as a person, .3 = a pigeon"""
    k = size ** .5; n = span(.4 * k); t = secs(n) / k; down = rise(t / .03) * np.exp(-np.maximum(t - .04, 0) / .035); up = np.exp(-((t - .21) / .03) ** 2); am = np.exp(.7 * wander(r, n, .011)); return band(r, n, 80 * pitch / k, 500 * pitch / k, -2) * down * 1.3 + (band(r, n, 350 * pitch / k ** .5, 3000, -3) * down + band(r, n, 600, 4500, -3) * up * .45) * am * .9 * feathers      # the beat down slaps the air, the way up only rustles


def whoosh(r, pitch=1.0, size=1.0, bright=1.0):
    """something quick that passes: a sword, a cape, a camera move. size = how long and how heavy"""
    n = span(.55 * size); t = np.linspace(0, 1, n); e = np.exp(-((t - .45) / .19) ** 2) * rise(t / .1) * rise((1 - t) / .1); return swept(r, n, np.array([260, 620, 1500, 1050, 520, 300]) * pitch * bright ** .7 / size ** .4, .6) * e + .25 * band(r, n, 2500, 9000) * e ** 2 * bright


def splash(r, pitch=1.0, size=1.0):
    """something falls into the water, or bursts and wets everything"""
    k = size ** .5; n = span(1.6 * k); t = secs(n); slap = rise(t / .004) * np.exp(-t / (.046 * k)); crown = rise((t - .02) / .08) * np.exp(-np.maximum(t - .08, 0) / (.2 * k)); y = band(r, n, 180 * pitch, 2500 * pitch, -2) * slap * 1.0 + band(r, n, 850 * pitch, 8000, -2) * crown * (.7 + .3 * wander(r, n, .015))
    for i in range(3): add(y, span(r.uniform(.04, .3) * k), bubble(r, r.uniform(180, 560) * pitch / k, r.uniform(15, 38) * k, .7), r.uniform(.2, .5))      # the hole in the water closes
    fall = rise((t - .1) / .15) * np.exp(-t / (.29 * k)); return y + shower(r, n, 240 * k, lambda q: bubble(q, math.exp(q.uniform(math.log(500), math.log(4000))) * pitch, q.uniform(2, 9), .3) * q.exponential(.25), fall)


def drop(r, pitch=1.0, size=1.0):
    """one drop into still water"""
    n = span(.22); y = burst(r, n, 2500, 9000, .7) * .16; f = r.uniform(780, 1250) * pitch / size ** .5; add(y, span(.012), bubble(r, f, 21 * size ** .5, .55)); add(y, span(.055), bubble(r, f * 1.42, 11, .4), .3); return y


def creak(r, pitch=1.0, size=1.0):
    """wood, rope or a hinge that carries a weight. size = how long"""
    n = span(.9 * size); u = np.linspace(0, 1, n); f0 = (120 + 130 * np.sin(math.pi * u ** r.uniform(.6, 1.5)) ** 1.5 + 40 * wander(r, n, .2 * size)) * pitch * r.uniform(.85, 1.2); jit = 1 + .05 * wander(r, n, .008); ph = np.cumsum(f0 * jit) / SR; x = np.zeros(n); hit = np.flatnonzero(np.diff(np.floor(ph)) > 0); x[hit] = r.uniform(.6, 1, len(hit)); y = np.zeros(n)
    for f, d, a in ((480, 5, .8), (930, 5, 1), (1450, 4, .9), (2300, 3, .6), (3400, 2.5, .35)): g = f * pitch * r.uniform(.94, 1.06) / SR; q = math.exp(-1000 / d / SR); y += a * signal.lfilter([1, 0, -1], [1, -2 * q * math.cos(TAU * g), q * q], x) * (1 - q) ** .5      # it sticks and slips so fast that it sings, inside a piece of wood
    return y * rise(u / .2) * rise((1 - u) / .3) * (.7 + .3 * wander(r, n, .09)) + ring(r, n, MODES["wood"], .03) * .05


def cloth(r, pitch=1.0, size=1.0):
    """clothes, a cape, a curtain that moves once"""
    n = span(.8 * size); u = np.linspace(0, 1, n); e = np.exp(-((u - .3) / .17) ** 2) + .65 * np.exp(-((u - .68) / .14) ** 2); am = np.exp(1.1 * wander(r, n, .045) + .5 * wander(r, n, .012)); return (band(r, n, 250 * pitch, 2200 * pitch, -2) * .5 + band(r, n, 1500 * pitch, 7500 * pitch, -2) * am) * e


def tick(r, pitch=1.0, size=1.0):
    """a clock, a latch, a small mechanism"""
    n = span(.2 * size); f = 1900 * pitch; b = 370 * pitch; one = lambda k: ring(r, n, [(f * k, 5, .6), (f * 1.83 * k, 5, 1), (f * 2.9 * k, 4, 1), (f * 4.1 * k, 3, .45)], .01) + burst(r, n, 1500, 9000, 1.5, .0001) * .7 + ring(r, n, [(b, 22, .5), (b * 1.9, 16, .4), (b * 3.1, 9, .3)], .02) * .34; y = one(1); add(y, span(.0155 * size), one(1.1), .27); return y      # the tooth falls and rests, inside a wooden box


def bell(r, pitch=1.0, size=2.0):
    """a bell. size .3 = a door or a cat, 1 = a hand bell, 6 = a church"""
    f = 760 * pitch / size ** .75; n = span(min(9, 2.4 * size ** .55)); one = lambda d: ring(r, n, [(f * q * (1 + d), 900 * size ** .55 / q ** 1.05, a) for q, a in ((.5, .45), (1, .8), (1.19, .65), (1.5, .4), (2, 1), (2.51, .3), (2.67, .3), (3.01, .4), (4.08, .3), (5.2, .15))], .0005); return one(0) + .7 * one(.0021 / size ** .3) + burst(r, n, 500, 4000, 6) * .5 + ring(r, n, [(f * q, 30, .4) for q in (6.4, 7.9, 9.6)], .02)      # two almost equal copies: the slow beating of cast metal


def thunder(r, pitch=1.0, size=1.0, near=.5):
    """a storm. near = 1 with the crack of the lightning, 0 only the roll"""
    n = span(6.5 * size); t = secs(n); c = np.sort(r.uniform(.05, 3.6 * size, 11)); e = sum(r.uniform(.25, 1) * rise((t - q) / .06) * np.exp(-np.maximum(t - q, 0) / r.uniform(.18, .6)) for q in c) * np.exp(-t / (2.1 * size)); y = band(r, n, 26, 110 * pitch, -2) * e * 1.2 + band(r, n, 70, 420 * pitch, -4) * e * (.65 + .35 * wander(r, n, .05))
    crack = sum(k * np.roll(burst(r, n, 200, 5000, d), span(q)) * (t >= q) for q, k, d in ((0, 1, 45), (.07, .8, 90), (.17, .5, 160))); return y + near * 1.5 * crack + near * .35 * band(r, n, 300, 2500, -3) * np.exp(-t / .5)


def zap(r, pitch=1.0, size=1.0):
    """an electric spark, a neon that fails"""
    n = span(.3 * size); t = secs(n); g = (wander(r, n, .012, 6) > -.1) * np.exp(-t / (.11 * size)); g = np.convolve(g, np.ones(48) / 48, "same"); return (signal.sawtooth(TAU * 100 * pitch * t) * .5 + band(r, n, 1800, 9500) * .6) * g + burst(r, n, 900, 9000, 2.5)


def heart(r, pitch=1.0, size=1.0):
    """one heartbeat, two thumps"""
    n = span(.55); y = np.zeros(n); t = secs(n); th = lambda f, d: np.sin(TAU * np.cumsum(f * (1 + .5 * np.exp(-t / .02))) / SR) * np.exp(-t / d) * rise(t / .006); add(y, 0, th(52 * pitch, .06)); add(y, span(.21 * size), th(63 * pitch, .045), .65); return y


def gleam(r, pitch=1.0, size=1.0):
    """light on metal, magic, a detail that shines"""
    n = span(1.6 * size); y = np.zeros(n); [add(y, i * .035 * size * SR + r.uniform(0, 300), ring(r, n, [(f * pitch, 420 * size, 1), (f * pitch * 2.76, 160 * size, .3)], .002), .8 ** i) for i, f in enumerate((2093, 2637, 3136, 4186, 5274, 6272))]; return y + .03 * band(r, n, 6000, 14000) * np.exp(-secs(n) / (.5 * size))


def pop(r, pitch=1.0, size=1.0):
    """a cork, a bubble, a cartoon jump"""
    return np.pad(bubble(r, 330 * pitch / size, 26 * size, 1.4), (0, 400)) + np.pad(burst(r, 300, 800, 5000, 1.2), (0, span(26 * size * .006) + 100)) * .3


# ---------------------------------------------------------------- ambiences: as long as asked, in stereo
def wind(r, n, pitch=1.0, gust=.6, howl=.4):
    """gust = how much it comes and goes, howl = how much it whistles in the cracks"""
    g = np.exp(gust * (1.0 * wander(r, n, 2.2) + .5 * wander(r, n, .7) + .18 * wander(r, n, .17))); low = pair(r, lambda q: band(q, n, 35 * pitch, 260 * pitch, -2)); mid = pair(r, lambda q: band(q, n, 180 * pitch, 900 * pitch, -3)); air = pair(r, lambda q: band(q, n, 900, 3500, -3)); y = low * g ** .7 + .55 * mid * g ** 1.3 + .08 * air * g ** 1.6
    for f in (390, 610):                                                 # a whistle climbs with the gust: that is what makes it wind and not the sea
        w = loose(r, n, f * pitch * g[:: max(1, n // 400)] ** .5, .07); y = y + howl * 1.9 * w * np.clip(.35 + .8 * wander(r, n, 1.7), 0, 1) * g ** 1.7
    return y


def rain(r, n, pitch=1.0, on="street", density=1.0):
    """on = street, roof, window, leaves, umbrella"""
    lo, hi, body, wash = {"street": (900, 9000, 0, 1), "roof": (300, 4200, 1, .6), "window": (700, 6500, .6, .45), "leaves": (1300, 7500, .15, .8), "umbrella": (240, 3600, .9, .35)}[on]
    def side(q): d = lambda s: burst(s, 220, lo, hi, s.uniform(.5, 1.8)) * s.exponential(.5) + (ring(s, 220, [(s.uniform(260, 900) * pitch, 2.4, body)]) if body else 0); return shower(q, n, 420 * density, d) * .55 + band(q, n, lo, hi, -1.5) * .19 * wash * density ** .5 + shower(q, n, 9 * density, lambda s: bubble(s, s.uniform(600, 2300) * pitch, s.uniform(4, 11)) * s.exponential(.5)) * .5
    return pair(r, side) * (1 + .12 * wander(r, n, 1.3))


def fire(r, n, pitch=1.0, crackle=1.0, roar=1.0):
    """a candle: roar .1, crackle .2; a bonfire: 1, 1"""
    busy = np.clip(.4 + .75 * wander(r, n, .3), .06, 1); snap = lambda s: burst(s, 700, s.uniform(1200, 3500) * pitch, s.uniform(6000, 13000), s.uniform(.25, 1.6), .0001) * min(9, .15 + s.pareto(1.15) * .4); flutter = 1 + .25 * wander(r, n, .08) + .3 * wander(r, n, .5)
    y = pair(r, lambda q: shower(q, n, 12 * crackle, snap, busy)) + shower(r, n, 10 * crackle, snap, busy); return np.tanh(y / 3) * 3 + pair(r, lambda q: band(q, n, 40, 150 * pitch, -3) * .10 * roar + band(q, n, 1500, 9000) * .008 * crackle) * flutter


def sea(r, n, pitch=1.0, period=6.0, near=.5):
    """waves on a beach. period = seconds between waves, near = foam at your feet"""
    k = max(1, round(n / SR / period)); y = np.zeros((2, n))
    for i in range(k):                                                   # it swells, breaks low and wide, and the foam goes back
        c = (i + .45 + r.uniform(-.1, .1)) / k; u = ((np.arange(n) / n - c + .5) % 1 - .5) * n / SR; a = r.uniform(.6, 1); swell = np.where(u < 0, np.exp(-(u / 1.1) ** 2), np.exp(-u / 1.1)); foam = rise((u + .15) / .7) * np.exp(-np.maximum(u - .5, 0) / 1.5) * (u > -.15); y += a * pair(r, lambda q: band(q, n, 45 * pitch, 600 * pitch, -3)) * swell + a * .55 * pair(r, lambda q: band(q, n, 350 * pitch, 3500, -4)) * foam + a * near * .3 * pair(r, lambda q: band(q, n, 1500, 9000, -2)) * foam ** 1.5
    return y + .2 * pair(r, lambda q: band(q, n, 45, 500, -3))


def stream(r, n, pitch=1.0, size=1.0):
    """a brook, a fountain, a gutter. size = how much water"""
    return pair(r, lambda q: band(q, n, 420, 5500 * pitch, -2) * 1.0 * size ** .5 * (1 + .16 * wander(q, n, .03) + .12 * wander(q, n, .3)) + shower(q, n, 420 * size, lambda s: bubble(s, math.exp(s.uniform(math.log(600), math.log(4200))) * pitch, s.uniform(2, 8), .2) * s.exponential(.4)))


def simmer(r, n, pitch=1.0, size=1.0):
    """a pot, a soup, a hot spring"""
    return lowpass(pair(r, lambda q: shower(q, n, 42 * size, lambda s: bubble(s, s.uniform(160, 620) * pitch, s.uniform(9, 26), .5) * s.exponential(.55))), 1700) + .05 * pair(r, lambda q: band(q, n, 1800, 6500)) * (1 + .4 * wander(r, n, .4))


def steam(r, n, pitch=1.0):
    """vapour that escapes"""
    return pair(r, lambda q: band(q, n, 2500 * pitch, 11000, 1, slope=1.2)) * (1 + .06 * wander(r, n, .8)) + .12 * band(r, n, 300, 1500)


def hum(r, n, pitch=1.0, hz=50.0, buzz=.5):
    """a neon, a transformer, a fridge. hz = 50 or 60, as in the place; buzz = how harsh"""
    f = round(hz * pitch * n / SR) * SR / n; t = secs(n); y = sum(a * np.sin(TAU * f * k * t + r.uniform(0, 6)) for k, a in ((1, .5), (2, 1), (3, .25), (4, .5), (6, .3 * buzz + .05), (8, .25 * buzz), (10, .22 * buzz), (14, .16 * buzz), (18, .12 * buzz))); return np.stack([y, y]) * (1 + .1 * wander(r, n, .3)) + buzz * .10 * pair(r, lambda q: band(q, n, 1500, 6500)) * np.abs(np.sin(TAU * f * t))


def city(r, n, pitch=1.0, cars=.6, horns=.3):
    """traffic far away. cars = how many pass nearer, horns = how many of them complain"""
    y = .6 * pair(r, lambda q: band(q, n, 40, 160 * pitch, -2) + .45 * band(q, n, 300, 1400, -2)); w = np.arange(n) / n; T = n / SR
    for i in range(max(1, round(cars * T)) if cars else 0):              # tyres on the road, and an engine whose pitch falls as it passes
        d = ((w - r.random() + .5) % 1 - .5) * T; v = r.choice((-1, 1)); side = rise(v * d / 3 + .5); near = r.uniform(.25, 1) / (1 + (d / .55) ** 2); f = r.uniform(75, 130) * pitch * (1 - .07 * np.tanh(d / .5)); ph = TAU * np.cumsum(f) / SR; engine = sum(np.sin(ph * k + r.uniform(0, 6)) / k ** .7 for k in range(1, 16)); y += near * (.7 * band(r, n, 600, 2600, -1) + .45 * engine * (1 + .4 * band(r, n, 8, 60))) * np.stack([np.sqrt(1 - side), np.sqrt(side)])
    for i in range(r.poisson(horns * T / 3) if horns else 0): m = span(r.uniform(.25, .7)); t = secs(m); h = sum(np.tanh(2 * np.sin(TAU * q * pitch * t)) for q in (415, 522)) * rise(t / .02) * rise((m / SR - t) / .05); p = r.random(); at = r.integers(0, n); k = r.uniform(.12, .3); add(y[0], at, h, k * (1 - p) ** .5, getattr(r, "loop", False)); add(y[1], at, h, k * p ** .5, getattr(r, "loop", False))
    return lowpass(y, 3200)


def night(r, n, pitch=1.0, insects=5):
    """crickets, and a little air"""
    y = .10 * pair(r, lambda q: band(q, n, 60, 500, -2)); t = secs(n); T = n / SR
    for _ in range(int(insects)):                                        # a chirp is three to five strokes of a wing
        f = r.uniform(4000, 4900) * pitch; every = T / max(1, round(T / r.uniform(.45, .8))); k, gap = r.integers(3, 6), r.uniform(.028, .036); u = (t + r.random() * every) % every; g = sum(np.sin(math.pi * np.clip((u - q * gap) / (gap * .72), 0, 1)) ** 1.2 * (.55 + .45 * (q + 1) / k) for q in range(k)); p = r.uniform(.05, .95); x = np.sin(TAU * f * t * 1.0 + .6 * np.cumsum(band(r, n, 2, 60)) / SR * 400); y += (x + .25 * np.sin(2 * TAU * f * t)) * g * r.uniform(.25, 1) * np.array([[math.cos(p * math.pi / 2)], [math.sin(p * math.pi / 2)]])
    return y + .05 * pair(r, lambda q: band(q, n, 3900 * pitch, 5200 * pitch, slope=5)) * (1 + .25 * wander(r, n, 1.1))


def room(r, n, pitch=1.0):
    """the air of a closed place: silence that is not digital"""
    return pair(r, lambda q: band(q, n, 55, 380 * pitch, -2) + .12 * band(q, n, 400, 3000))


def drone(r, n, notes="D2 A2 D3", pitch=1.0, dark=.5):
    """a held chord under the scene. notes = names or MIDI numbers, dark = 0 bright to 1 muffled"""
    y = np.zeros((2, n)); t = secs(n); names = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    for q in (notes.split() if isinstance(notes, str) else notes):
        m = float(q) if not isinstance(q, str) or q.replace(".", "").isdigit() else names[q[0].upper()] + ("#" in q) - ("b" in q[1:]) + 12 * (int(q[-1]) + 1); f = 440 * 2 ** ((m - 69) / 12) * pitch
        for side in (0, 1):
            for det in (-.0021, .0004, .0024): g = round(f * (1 + det + side * .0007) * n / SR) * SR / n; y[side] += sum(np.sin(TAU * g * k * t + r.uniform(0, 6)) / k ** (1.15 + 1.6 * dark) for k in range(1, 9) if g * k < 9000) * (1 + .3 * wander(r, n, 3.1))
    return y


EFFECTS = {f.__name__: f for f in (step, impact, wings, whoosh, splash, drop, creak, cloth, tick, bell, thunder, zap, heart, gleam, pop)}
AMBIENCES = {f.__name__: f for f in (wind, rain, fire, sea, stream, simmer, steam, hum, city, night, room, drone)}
SPACES = {"dry": (.12, .001, 9000, 0), "room": (.45, .006, 5200, .16), "street": (.7, .018, 3600, .16), "forest": (.9, .03, 2600, .12), "hall": (1.7, .02, 4200, .28), "cave": (2.6, .03, 2300, .38), "cathedral": (4.2, .04, 3300, .42)}      # how long it echoes, first reflection, treble, how much


# ---------------------------------------------------------------- loudness, space, mix
def weigh(x): return signal.lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], signal.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x))      # as the ear weighs it, ITU-R BS.1770


def loudness(x):
    """LUFS of a stereo sound"""
    w = weigh(x) ** 2; H, N = int(.1 * SR), min(int(.4 * SR), x.shape[1]); p = np.array([w[:, i:i + N].mean(1).sum() for i in range(0, max(1, x.shape[1] - N + 1), H)]) + 1e-15; L = lambda q: -.691 + 10 * np.log10(q.mean()); a = p[-.691 + 10 * np.log10(p) > -70]
    if not len(a): return -99.
    a = a[-.691 + 10 * np.log10(a) > L(a) - 10]; return float(L(a))


def echo(r, x, space, wet):
    """The same place for all the sounds: a few separate reflections and then a tail that loses its treble. x is stereo."""
    t60, first, treble, w = space; wet = w if wet is None else wet
    if wet <= 0: return x * 0
    n = span(min(t60 * 1.15, 6)); t = secs(n); out = np.zeros_like(x); m = x.mean(0)
    for c in (0, 1):
        h = sum(band(r, n, lo, hi) * np.exp(-6.9 * t / (t60 * k)) for lo, hi, k in ((90, 500, 1.1), (450, treble, 1.0), (treble * .8, 11000, .4))) * rise((t - first) / (first + .012)); h /= np.sqrt((h ** 2).sum()) + 1e-9; h *= .75
        for q, k in zip(np.sort(r.uniform(first * .6, first * 3 + .012, 6)), (.42, .36, .3, .26, .2, .16)): h[span(q)] += k * r.choice((-1, 1))
        k = fft.next_fast_len(x.shape[1] + n) if not getattr(r, "loop", False) else x.shape[1]
        if k < n: h = h[:n // k * k].reshape(-1, k).sum(0) if n >= k else h
        out[c] = np.fft.irfft(np.fft.rfft(.7 * m + .3 * x[c], k) * np.fft.rfft(h, k), k)[:x.shape[1]]
    return out * wet * 1.6


def limit(x, ceiling, loop):
    p = np.abs(x).max(0); w = int(.004 * SR); mode = "wrap" if loop else "nearest"; g = minimum_filter1d(np.minimum(1, ceiling / np.maximum(maximum_filter1d(p, w, mode=mode), 1e-9)), 2 * w + 1, mode=mode); k = np.hanning(2 * w + 1); k /= k.sum(); g = np.convolve(np.pad(g, w, mode="wrap" if loop else "edge"), k, "valid"); return x * g, float(db(g.min()))


def read(path, start=0.0):
    q = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(start), "-i", path, "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if q.returncode or not q.stdout: raise SystemExit(f"{path} has no sound that ffmpeg can read. {q.stderr.decode()[-200:]}")
    return np.frombuffer(q.stdout, np.float32).reshape(-1, 2).T.astype(float)


def write(path, x):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True); r = np.random.default_rng(1); q = np.clip(np.rint(x * 32767 + r.uniform(-.5, .5, x.shape) + r.uniform(-.5, .5, x.shape)), -32768, 32767).astype("<i2")
    with wave.open(path, "wb") as f: f.setnchannels(2); f.setsampwidth(2); f.setframerate(SR); f.writeframes(q.T.tobytes())


USUAL = dict(step=(.52, "room", 4), impact=(1.6, "hall", 5), wings=(.32, "dry", 4), whoosh=(1.1, "room", 4), splash=(2.7, "dry", 5), drop=(.9, "cave", 5), creak=(1.6, "room", 5), cloth=(.9, "dry", 4), tick=(.85, "dry", 5), bell=(2.2, "street", 7), thunder=(9, "street", 8), zap=(.9, "room", 4), heart=(.85, "dry", 5), gleam=(1.9, "hall", 5), pop=(.7, "room", 4),
             wind=(0, "dry", 10), rain=(0, "dry", 6), fire=(0, "dry", 7), sea=(0, "dry", 14), stream=(0, "dry", 6), simmer=(0, "room", 6), steam=(0, "room", 5), hum=(0, "dry", 5), city=(0, "street", 10), night=(0, "dry", 8), room=(0, "dry", 6), drone=(0, "hall", 8))      # one alone: how often it is usually heard, where, and for how long


def alone(name, seconds, space, **own):
    if name not in USUAL: raise SystemExit(f"unknown sound '{name}'; there are {', '.join(USUAL)}")
    every, place, long = USUAL[name]; T = seconds or long; return {"seconds": T, "unit": "seconds", "space": space or place, "sounds": [{"sound": name, **({"at": {"every": every, "from": .15, "to": T - .1}} if every else {}), **own}]}


def generator(seed, *names):
    class R(np.random.Generator): loop = False
    return R(np.random.PCG64(np.random.SeedSequence([seed, *[int.from_bytes(str(n).encode()[-8:], "little") for n in names]])))


def options(f, first): return {k: p.default for k, p in list(inspect.signature(f).parameters.items())[first:]}


# ---------------------------------------------------------------- the score
def make(a):
    J = json.load(open(a.score, encoding="utf-8")); near = os.path.dirname(os.path.abspath(a.score))

    def here(f):
        """a file seen from the score, or from the folder where you are"""
        for q in (os.path.normpath(os.path.join(near, f)), os.path.abspath(f)):
            if os.path.exists(q): return q
        raise SystemExit(f"{f} is not in {near}, nor here")

    fps = J.get("fps", 24); unit = J.get("unit", "frames"); per = fps if unit == "frames" else 1.0; loop = bool(J.get("loop"))
    if unit not in ("frames", "seconds"): raise SystemExit('"unit" is "frames" or "seconds"')
    total = J["frames"] / fps if "frames" in J else J.get("seconds")
    if not total: raise SystemExit('the score needs "frames" (and "fps") or "seconds"')
    n = int(round(total * SR)); tail = 0 if loop else span(1.0); N = n + tail; T = secs(N) * per; seed = J.get("seed", 1); heads = {}; place = J.get("space", "room"); own = J.get("wet"); space = SPACES.get(place) if isinstance(place, str) else tuple(place)
    if space is None: raise SystemExit(f"unknown space '{place}'; there are {', '.join(SPACES)}, or [seconds of echo, seconds to the first reflection, treble in Hz, amount]")
    if J.get("sounds") is None: raise SystemExit('the score needs "sounds"')

    def curve(v, plain=0.0):
        """a number, or {frame: value}, straight from one to the next"""
        if v is None: v = plain
        if not isinstance(v, dict): return float(v)
        k = sorted((float(f), float(q)) for f, q in v.items()); return np.interp(T, [f for f, _ in k], [q for _, q in k])

    def measured(v, what):
        """one of the things that signals.py measured: its kind, its values, and how long a frame lasts here"""
        M = json.load(open(here(v["signal"]), encoding="utf-8")); u = per / M["fps"] if unit == "frames" else 1 / M["fps"]
        for kind in ("swing", "light", "flow") if "kind" not in v else (v["kind"],):
            if v.get("name") in M.get(kind, {}): return kind, M[kind][v["name"]], u
        raise SystemExit(f"{what}: {v['signal']} has no '{v.get('name')}'; it has {', '.join(f'{k} {n}' for k in ('swing', 'light', 'flow') for n in M.get(k, {}))}")

    def ride(v, what):
        """loudness that follows a light, the speed of a swing or the amount of steam, 0 to 1"""
        kind, q, u = measured(v, what); y = np.array(q["gain"] if kind == "light" else q["amount"] if kind == "flow" else np.abs(np.gradient(np.array(q["angle"])))); lo, hi = np.percentile(y, 2), np.percentile(y, 98); lo = lo if lo < .72 * hi else 0; g = np.clip((y - lo) / max(hi - lo, 1e-9), 0, 1) ** v.get("power", 1); g = v.get("floor", 0) + (1 - v.get("floor", 0)) * g; return np.interp(T, (np.arange(len(g)) + .5) * u, g)

    def times(v, what):
        """[40, 62] | {"every": 22, "from": 33, "to": 124} | {"hits": "golpes.json", "min": .3, "max": 1} | {"beat": "golpes.json"} | {"signal": "senales.json", "name": "farol"} -> [(moment, strength), ...]"""
        if isinstance(v, (int, float)): v = [v]
        if isinstance(v, list): return [(float(q), 1.0) if not isinstance(q, list) else (float(q[0]), float(q[1])) for q in v]
        end = float(v.get("to", total * per)); begin = float(v.get("from", 0))
        if "every" in v: return [(float(q), 1.0) for q in np.arange(begin, end - 1e-6, float(v["every"]))]
        if "signal" in v:                                                # signals.py: both ends of a swing, or a light that goes off (or on)
            kind, q, u = measured(v, what); return [(f * u, 1.0) for f in (q["ends"] if kind == "swing" else [p[1] + 1 if v.get("when") == "on" else p[0] for p in q["off"]]) if begin <= f * u < end]
        H = json.load(open(here(v.get("hits") or v["beat"]), encoding="utf-8")); u = per / H["fps"] if unit == "frames" else 1 / H["fps"]
        if "beat" in v:
            if not H.get("beat"): raise SystemExit(f"{what}: {v['beat']} has no regular beat; use \"hits\", or write the frames")
            return [(float(q), 1.0) for q in np.arange(H["beat"]["from"], H["frames"], H["beat"]["every"]) * u if begin <= q < end]
        return [(h["frame"] * u, h["strength"] if v.get("dynamics", True) else 1.0) for h in H["hits"] if v.get("min", 0) <= h["strength"] <= v.get("max", 1) and begin <= h["frame"] * u < end]

    dry, sent, table, stems = np.zeros((2, N)), np.zeros((2, N)), [], {}
    for i, s in enumerate(J["sounds"]):
        s = dict(s); name = s.pop("sound", None); label = s.pop("name", None) or f"{name} {i + 1}" if name else "?"; f = EFFECTS.get(name) or AMBIENCES.get(name); one = name in EFFECTS
        if f is None and "file" not in s: raise SystemExit(f"unknown sound '{name}'; effects: {', '.join(EFFECTS)}. Ambiences: {', '.join(AMBIENCES)}. Or \"file\": \"a.wav\"")
        file = s.pop("file", None); label = label if name else os.path.basename(file); lev, rid, pan, wet, at, fr, to, fade, fol, vary = (s.pop(k, d) for k, d in (("level", 0), ("ride", None), ("pan", 0), ("wet", None), ("at", None), ("from", 0), ("to", None), ("fade", None), ("follow", None), ("vary", .06)))
        r = generator(seed, i if J.get("by_order") else label, name); r.loop = loop; known = options(f, 1 if one else 2) if f else {}; bad = [k for k in s if k not in known]
        if bad: raise SystemExit(f"{label}: '{bad[0]}' is not one of its parameters: {', '.join([*known, 'level', 'pan', 'wet', 'at' if one else 'from, to, fade', 'ride', 'follow'])}")
        G = amp(curve(lev)) * (ride(rid, label) if rid else 1); P_ = curve(pan); far = None
        if fol:                                                          # a head measured by pins.py: it sounds where it is seen, and stronger as it comes nearer
            if fol not in heads: heads[fol] = json.load(open(here(fol), encoding="utf-8"))
            h = heads[fol]; fr_ = np.arange(len(h["u"])) * (per / fps if unit == "seconds" else 1); near = np.array(h["dist"]) / max(h["dist"]); P_ = P_ + np.interp(T, fr_, (np.array(h["u"]) - .5) * 1.5); G = G * amp(.55 * db(np.interp(T, fr_, near))); far = np.interp(T, fr_, near)
        y = np.zeros((2, N)); marks = []
        if one or (file and at is not None):
            if at is None: raise SystemExit(f"{label}: say when: \"at\": [frames], or {{\"hits\": \"golpes.json\"}}")
            if file: clip = read(here(file)).mean(0)
            mono, side = np.zeros(N), []
            for t, k in times(at, label):
                if file: x = clip
                else: q = dict(s); q["pitch"] = q.get("pitch", 1.0) * (1 + r.uniform(-vary, vary)); x = f(r, **q); w = weigh(np.pad(x, (0, 2400))); x = x * .2 / np.sqrt(max(np.convolve(w ** 2, np.ones(2400) / 2400, "valid").max(), 1e-12)); x = x * np.minimum(1, np.arange(len(x))[::-1] / 240)
                j = int(round(t / per * SR)); add(mono, j, x, (.35 + .65 * k) * r.uniform(1 - vary, 1 + vary), loop); marks.append(t)
            y = np.stack([mono, mono])
            if not marks: print(f"  {label}: no moment to sound at; nothing was added")
        else:
            if file: x = read(here(file)); x = np.pad(x, ((0, 0), (0, max(0, N - x.shape[1]))))[:, :N]
            else: x = f(r, N, **s); x = x * .05 / np.sqrt(np.mean(weigh(x) ** 2) + 1e-15)
            end = total * per if to is None else float(to); a_, b_ = (fade if isinstance(fade, list) else [fade, fade]) if fade is not None else ((0, 0) if loop and to is None and not fr else (.08 * per, .08 * per))
            y = x if loop and to is None and not fr and fade is None else x * rise((T - fr) / max(a_, 1e-6)) * rise((end + (0 if to is not None else tail / SR * per) - T) / max(b_, 1e-6))
        side = np.clip(P_, -1, 1); y = y * np.stack([np.sqrt(1 - side) * np.ones(N), np.sqrt(1 + side) * np.ones(N)]) * G
        if far is not None: y = y * far + lowpass(y, 2600) * (1 - far)   # the air takes the treble of what is far
        dry += y; w = own if wet is None else wet; k = space[3] if w is None else w; sent += y * (k * (1 + (0 if far is None else 1 - far))); stems[label] = y; table.append((label, name or file, marks, fr, to, loudness(y[:, :n])))
    r = generator(seed, "space"); r.loop = loop; mix = dry + echo(r, sent, space, 1.0)
    if J.get("with"):                                                    # the sound of the video, under or over
        W = J["with"] if isinstance(J["with"], dict) else {"file": J["with"]}; x = read(here(W["file"]), W.get("start", 0)); x = np.pad(x, ((0, 0), (0, max(0, N - x.shape[1]))))[:, :N]; q = weigh(x); x = x * .07 / np.sqrt(np.mean(q ** 2) + 1e-15) * amp(curve(W.get("level", 0))); stems["with"] = x; mix = mix + x; table.append(("with", W["file"], [], 0, None, loudness(x[:, :n])))
    mix = signal.sosfilt(signal.butter(2, 24, "highpass", fs=SR, output="sos"), np.concatenate([mix, mix], 1), axis=1)[:, N:] if loop else signal.sosfilt(signal.butter(2, 24, "highpass", fs=SR, output="sos"), mix, axis=1); mix = mix[:, :n]
    if not loop: fi, fo = J.get("fade", [.01, .12]); t = secs(n); mix = mix * rise(t / max(fi, 1e-4)) * rise((total - t) / max(fo, 1e-4))
    had = loudness(mix); want = J.get("loudness", -20)
    if had < -90: raise SystemExit("the score gives silence: no sound was placed inside the picture")
    mix *= amp(want - had); mix, cut = limit(mix, amp(-1.5), loop); write(a.out, mix)
    if a.stems:
        k = amp(want - had)
        for i, (q, y) in enumerate(stems.items(), 1): write(os.path.join(a.stems, f"{i:02d}_{q.replace(' ', '_').replace('/', '_')}.wav"), np.clip(y[:, :n] * k, -1, 1))
    for q, w, m, f0, f1, l in table: print(f"  {q:22} {l + want - had:6.1f} LUFS  " + ("at " + ", ".join(f"{x:g}" for x in np.round(m[:12], 1)) + (" ..." if len(m) > 12 else "") if m else f"from {f0:g} to {f1 if f1 is not None else 'the end'}"))
    pic = os.path.splitext(a.out)[0] + ".png"; draw(mix, pic, fps, [(x, q) for q, _, m, *_ in table for x in m], per); print(f"{a.out}  {n / SR:.3f} s = {n / SR * fps:g} frames at {fps:g}, {loudness(mix):.1f} LUFS, peak {db(np.abs(mix).max()):.1f} dB" + (f", the limiter took {-cut:.1f} dB" if cut < -.1 else "") + (", loop" if loop else "") + f"   {pic}")


# ---------------------------------------------------------------- listening to a video
def spectrum(x, hop, size=2048): n = max(1, x.shape[-1] // hop); y = np.pad(x, (size // 2, size)); return np.abs(np.fft.rfft(np.stack([y[i * hop:i * hop + size] for i in range(n)]) * np.hanning(size), axis=1))


def hear(a):
    x = read(a.video); fps = a.fps or 24.0
    if not a.fps:
        q = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", a.video], capture_output=True, text=True).stdout.strip().split("\n")[0]
        if "/" in q: u, d = map(float, q.strip(",").split("/")); fps = u / d
    m = x.mean(0); hop = SR // 200; S = spectrum(m, hop, 1024); f = np.fft.rfftfreq(1024, 1 / SR); L = np.log1p(200 * S / (np.percentile(S, 99.5) + 1e-9)); flux = np.pad(np.maximum(L[2:] - L[:-2], 0).mean(1), (1, 1)); flux = np.convolve(flux, [.25, .5, .25], "same"); T = len(m) / SR; frames = int(round(T * fps))
    base = np.array([np.median(flux[max(0, i - 60):i + 61]) for i in range(len(flux))]); on = flux - base; pk, _ = signal.find_peaks(on, height=max(3.2 * np.median(np.abs(on - np.median(on))) / .6745, .18 * np.percentile(on, 99.7)), distance=int(a.apart / fps * 200)); pk = [i for i in pk if i > 14]; p = (S ** 2).sum(1); hits = []
    for i in pk:
        j = i; w = p[i:i + 24].sum() + 1e-12; q = S[i:i + 16].sum(0) ** 2
        while j > 1 and on[j - 1] > .35 * on[i] and i - j < 10: j -= 1       # where it begins, not where it is loudest
        hits.append(dict(frame=round(j / 200 * fps, 2), strength=float(on[i]) * math.sqrt(w), hz=int(round(float((q * f).sum() / q.sum()), -1)), low=round(float(q[f < 250].sum() / q.sum()), 2)))
    top = max((h["strength"] for h in hits), default=1)
    for h in hits: h["strength"] = round((h["strength"] / top) ** .5, 2)
    beat = None; t = np.array([h["frame"] for h in hits]); s = np.array([h["strength"] for h in hits])
    if len(t) >= 3:                                                      # is there a pulse under the hits?
        best = (0, 0, 0)
        for every in np.arange(5, min(60, frames / 2.2), .1):
            z = (s * np.exp(1j * TAU * t / every)).sum(); ph = (np.angle(z) / TAU * every) % every; d = np.abs((t - ph + every / 2) % every - every / 2); hit = d < max(1.2, every * .07); slots = np.arange(ph, frames, every); got = sum(np.abs(t - q).min() < max(1.2, every * .07) for q in slots if t.min() - every * .5 < q); had = max(1, sum(t.min() - every * .5 < q for q in slots)); score = s[hit].sum() / s.sum() * (got / had) ** 1.5 * (1 - (d[hit].mean() if hit.any() else 9) / every * 2)
            if hit.sum() >= 3 and score > best[0] * 1.02: best = (score, every, ph, hit)
        if best[0] > .55:
            k = np.round((t[best[3]] - best[2]) / best[1]); e, ph = np.polyfit(k, t[best[3]], 1, w=s[best[3]]) if len(set(k)) > 2 else (best[1], best[2]); first = ph % e; first = next((q for q in np.arange(first, frames, e) if q > t[best[3]].min() - 1.5), first); beat = dict(every=round(float(e), 2), **{"from": round(float(first), 2)}, sure=round(float(best[0]), 2))
    loud = np.array([rms(m[int(i / fps * SR):int((i + 1) / fps * SR) + 1]) for i in range(frames)]); loud = np.clip(loud / (np.percentile(loud, 98) + 1e-9), 0, 1); J = dict(file=os.path.basename(a.video), fps=round(fps, 4), frames=frames, hits=hits, beat=beat, loud=loud.round(3).tolist())
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); json.dump(J, open(a.out, "w"), indent=0); pic = os.path.splitext(a.out)[0] + ".png"; draw(x, pic, fps, [(h["frame"], f"{h['strength']:.2f}") for h in hits], fps, np.arange(beat["from"], frames, beat["every"]) if beat else ())
    print(f"{a.out}  {frames} frames, {len(hits)} hits: " + ", ".join(f"{h['frame']:g} ({h['strength']:.2f})" for h in hits) + (f"\nbeat: every {beat['every']:g} frames from {beat['from']:g}, sure {beat['sure']:.2f}" if beat else "\nno regular beat") + f"   {pic}")


def draw(x, path, fps, marks, per, beats=()):
    """What sounds, from low (bottom) to high (top), with the frames below and a line where something begins."""
    from PIL import Image, ImageDraw, ImageFont
    W, H, top = 1700, 300, 26; m = x.mean(0) if x.ndim > 1 else x; T = len(m) / SR; S = spectrum(m, max(1, len(m) // W), 4096)[:W]; f = np.geomspace(40, 16000, H); k = np.clip(np.searchsorted(np.fft.rfftfreq(4096, 1 / SR), f), 0, S.shape[1] - 1); D = db(S[:, k]).T[::-1]; D = np.clip((D - D.max() + 78) / 78, 0, 1)
    pal = np.array([[12, 14, 24], [44, 40, 100], [150, 50, 110], [240, 130, 60], [255, 240, 170]], float); im = Image.fromarray(np.stack([np.interp(D, np.linspace(0, 1, 5), pal[:, c]) for c in range(3)], -1).astype(np.uint8)); full = Image.new("RGB", (W, H + top + 90), "#0c0e18"); full.paste(im.resize((W, H)), (0, top)); d = ImageDraw.Draw(full); font = ImageFont.load_default(13); X = lambda s: s / T * W
    env = np.abs(m[:len(m) // W * W]).reshape(W, -1).max(1); y0 = top + H + 36; [d.line([(i, y0 - v * 30), (i, y0 + v * 30)], fill="#5aa9e6") for i, v in enumerate(env / (env.max() + 1e-9))]
    for q in beats: d.line([(X(q / fps), top + H), (X(q / fps), top + H + 72)], fill="#ffffff")
    for i, (t, s) in enumerate(marks): q = X(t / per); d.line([(q, top - 4), (q, top + H)], fill="#7dffb0"); d.text((q + 2, 2 + 11 * (i % 2)), str(s)[:14], fill="#7dffb0", font=font)
    step = next(q for q in (6, 12, 24, 48, 120, 240, 480, 1200, 1e9) if T * fps / q < 30); [d.text((X(i * step / fps) + 2, top + H + 74), f"{i * step:g}", fill="#a0a6b8", font=font) for i in range(int(T * fps / step) + 1)]; full.save(path)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="do", required=True)
    c = s.add_parser("hear"); c.add_argument("video"); c.add_argument("--out", required=True); c.add_argument("--fps", type=float); c.add_argument("--apart", type=float, default=2.5, help="least number of frames between two hits")
    c = s.add_parser("make"); c.add_argument("score"); c.add_argument("--out", required=True); c.add_argument("--stems", help="folder for each sound alone")
    s.add_parser("list"); c = s.add_parser("try"); c.add_argument("sound"); c.add_argument("--out", required=True); c.add_argument("--seconds", type=float); c.add_argument("--space"); c.add_argument("set", nargs="*", help="name=value"); a = p.parse_args()
    if a.do == "list":
        for title, d, k in (("Effects, placed with \"at\"", EFFECTS, 1), ("Ambiences, from beginning to end", AMBIENCES, 2)):
            print(title)
            for n, f in d.items(): print(f"  {n:9} {' '.join((f.__doc__ or '').split())}\n            " + ", ".join(f"{q}={v!r}" for q, v in options(f, k).items()))
        print("Spaces\n  " + ", ".join(SPACES)); return
    if a.do == "try":
        import tempfile
        def val(v):
            try: return json.loads(v)
            except ValueError: return v
        sc = alone(a.sound, a.seconds, a.space, **{k: val(v) for k, v in (z.split("=", 1) for z in a.set)})
        with tempfile.TemporaryDirectory() as d: a.score = d + "/s.json"; a.stems = None; json.dump(sc, open(a.score, "w")); return make(a)
    return {"hear": hear, "make": make}[a.do](a)


if __name__ == "__main__": main()
