"""The movement of a portrait as numbers: one value per frame, without Blender. portrait.py turns them into keys.

Everything closes: with loop=True the value of the frame after the last one equals the first, whatever the periods asked for.

A value in portrait.json is a number, or a mapping whose entries are added together:
  base    number
  swing   [[amplitude, seconds, phase 0..1], ...]        a soft wave; the period is adjusted a little so that a whole number fits
  wave    [[amplitude, whole cycles, phase], ...]        the same, counted in cycles
  noise   [[amplitude, seconds, seed], ...]              irregular, about one change every so many seconds: flames, wind
  twitch  [[amplitude, every, length, seed], ...]        now and then, a quick shake: an ear, the tip of a tail
  keys    [[second, value], ...]                         soft steps ("ease": false = straight lines)
  follow  [[signal, amount, lag], ...]                   breath, blink, and with music: beat, bar, sway, lean, hit, low, mid, high, energy, section, voice
"""
import math
import numpy as np

TAU = 2 * math.pi
MUSIC = ("beat", "bar", "sway", "lean", "hit", "low", "mid", "high", "energy", "section", "voice")


def ease(u): return u * u * (3 - 2 * u)


class Motion:
    def __init__(self, seconds, fps, loop=True, music=None, breath=None, seed=1):
        self.N = max(1, round(seconds * fps)); self.fps = fps; self.T = self.N / fps; self.loop = loop; self.seed = seed
        self.t = np.arange(self.N + 1) / fps; self.signals = {k: np.zeros(self.N + 1) for k in MUSIC}; self.beats = self.bars = None
        if music: self._music(music)
        self._breath(breath or {})

    # ---------------------------------------------------------------- signals
    def _pulses(self, times, level, attack, decay):
        """A quick rise before each moment and a slow fall after it."""
        out = np.zeros(self.N + 1); shifts = (0, -self.T, self.T) if self.loop else (0,)
        for m, v in zip(times, level):
            for s in shifts:
                d = self.t - (m + s); i = (d > -attack) & (d < decay * 5)
                if i.any(): out[i] = np.maximum(out[i], v * np.where(d[i] < 0, ease(np.clip(1 + d[i] / attack, 0, 1)), np.exp(-np.maximum(d[i], 0) / decay)))
        return out

    def _music(self, m):
        s = self.signals; start = m.get("start", 0); rate = m["rate"]; at = self.t + start
        self.beats = np.asarray(m["beats"], float) - start; self.bars = np.asarray(m["bars"], float) - start
        inside = lambda q: q[(q > -.5) & (q < self.T - (1e-3 if self.loop else -.5))]
        b, r = inside(self.beats), inside(self.bars)
        s["beat"] = self._pulses(b, np.ones(len(b)), .07, .16); s["bar"] = self._pulses(r, np.ones(len(r)), .12, .4)
        h = np.asarray([(q - start, v) for q, v in m["hits"]] or np.zeros((0, 2)), float); s["hit"] = self._pulses(h[:, 0], h[:, 1], .04, .22) if len(h) else s["hit"]
        if len(self.beats) > 1:
            n = np.arange(len(self.beats)); step = np.median(np.diff(self.beats)); ph = np.interp(self.t, self.beats, n); lo, hi = self.t < self.beats[0], self.t > self.beats[-1]
            ph[lo] = (self.t[lo] - self.beats[0]) / step; ph[hi] = n[-1] + (self.t[hi] - self.beats[-1]) / step
            first = np.argmin(np.abs(self.beats - self.bars[0])) if len(self.bars) else 0; per = m.get("meter", 4)
            turn = lambda beats: np.sin(TAU * ph_ / beats)                  # one swing every so many beats
            if self.loop:                                                # the grid has to fit in the loop a whole number of times
                whole = max(1, round(ph[-1] - ph[0])); ph = ph[0] + (ph - ph[0]) * whole / (ph[-1] - ph[0]); fit = lambda beats: whole / max(1, round(whole / beats))
            else: fit = lambda beats: beats
            ph_ = ph - first; s["sway"] = turn(fit(2)); s["lean"] = turn(fit(2 * per))
        for k in ("low", "mid", "high", "energy", "voice"):
            if m.get(k): s[k] = self._close(np.interp(at, np.arange(len(m[k])) / rate, m[k]))
        if m.get("sections"):
            q = np.array([[x["from"], x["level"]] for x in m["sections"]], float); i = np.clip(np.searchsorted(q[:, 0], at, "right") - 1, 0, len(q) - 1); raw = q[i, 1]; w = max(1, round(self.fps * .8)) | 1
            s["section"] = self._close(np.convolve(np.pad(raw, w // 2, mode="edge"), np.ones(w) / w, "valid"))

    def _close(self, v):
        """The last half second of a loop leans towards its first value."""
        if not self.loop: return v
        n = min(self.N, round(.5 * self.fps)); v = v.copy(); u = ease(np.linspace(0, 1, n + 1)); v[-n - 1:] = v[-n - 1:] * (1 - u) + v[0] * u; return v

    def _breath(self, b):
        """0 = lungs empty, 1 = full. In a bit faster than out, a short rest, and no two alike. With music, a breath takes a whole number of beats."""
        p = b.get("period", 4.0); n = max(1, round(self.T / p)); edges = np.linspace(0, self.T, n + 1)
        if self.beats is not None and len(self.beats) > 4 and b.get("on_beat", True):
            step = np.median(np.diff(self.beats)); k = min((1, 2, 3, 4, 6, 8, 12, 16), key=lambda q: abs(math.log(q * step / p))); first = int(np.argmin(np.abs(self.beats - (self.bars[0] if len(self.bars) else 0))))
            e = self.beats[first % k::k]; e = e[(e > .4 * p) & (e < self.T - .4 * p)]; edges = np.concatenate([[0], e, [self.T]])
        r = np.random.default_rng(self.seed + 7); out = np.zeros(self.N + 1); self.breaths = edges
        for a, z in zip(edges[:-1], edges[1:]):
            i = (self.t >= a) & (self.t <= z); u = (self.t[i] - a) / (z - a); size = 1 - b.get("vary", .12) * r.random()
            out[i] = size * np.where(u < .42, ease(np.clip(u / .42, 0, 1)), 1 - ease(np.clip((u - .42) / .5, 0, 1)))
        self.signals["breath"] = out

    # ---------------------------------------------------------------- values
    def cycles(self, seconds): return max(1, round(self.T / seconds))

    def noise(self, seconds, seed=0):
        """Smooth, irregular, closed. About -1..1."""
        c = max(1, self.T / seconds); r = np.random.default_rng(int(seed) * 7919 + 13); out = np.zeros(self.N + 1); total = 0
        for k in (.5, .8, 1, 1.35, 1.9, 2.7):
            n = max(1, round(c * k)); a = 1 / (1 + abs(math.log2(k)) * 1.2); out += a * np.sin(TAU * (n * self.t / self.T + r.random())); total += a * a
        return np.clip(out / math.sqrt(total) * .85, -1.6, 1.6)

    def moments(self, every, seed, margin=.5):
        """Irregular moments, `every` = seconds or [shortest, longest], away from the ends."""
        lo, hi = every if isinstance(every, (list, tuple)) else (every * .6, every * 1.4); r = np.random.default_rng(int(seed) * 104729 + 5); out, x = [], margin + r.random() * lo
        while x < self.T - margin: out.append(x); x += lo + r.random() * (hi - lo)
        return out or ([self.T * .5] if self.T > 2 * margin else []), r

    def signal(self, name, lag=0):
        if name not in self.signals: raise SystemExit(f"there is no signal '{name}'; the signals are breath, blink (with blinks that have a shape), {', '.join(MUSIC)}")
        v = self.signals[name]
        if not lag: return v
        q = self.t - lag; return np.interp(q % self.T if self.loop else q, self.t, v)

    def value(self, spec):
        t, T = self.t, self.T
        if isinstance(spec, (int, float)): return np.full(self.N + 1, float(spec))
        if not isinstance(spec, dict): raise SystemExit(f"this is not a value: {spec}")
        bad = set(spec) - {"base", "swing", "wave", "noise", "twitch", "keys", "ease", "step", "follow"}
        if bad: raise SystemExit(f"unknown word in a value: {', '.join(sorted(bad))} in {spec}")
        v = np.full(self.N + 1, float(spec.get("base", 0)))
        for w in spec.get("swing", []): v += w[0] * np.sin(TAU * (self.cycles(w[1]) * t / T + (w[2] if len(w) > 2 else 0)))
        for w in spec.get("wave", []):
            if w[1] != int(w[1]): raise SystemExit(f"wave {w}: the number of cycles must be whole, or the loop jumps; use swing to write seconds")
            v += w[0] * np.sin(TAU * (w[1] * t / T + (w[2] if len(w) > 2 else 0)))
        for w in spec.get("noise", []): v += w[0] * self.noise(w[1], w[2] if len(w) > 2 else 0)
        for w in spec.get("twitch", []):
            size, every, length, seed = (list(w) + [1.0, 0])[:4] if len(w) < 4 else w; times, r = self.moments(every, seed + 31, margin=length + .1)
            for m in times:
                d = (t - m) / length; i = (d >= 0) & (d <= 1); v[i] += size * (.7 + .3 * r.random()) * np.sin(TAU * 2 * d[i]) * (1 - d[i]) ** 2 * 1.4
        if "keys" in spec:
            K = np.asarray(spec["keys"], float)
            if len(K) == 1: v += K[0, 1]
            else:
                i = np.clip(np.searchsorted(K[:, 0], t, "right") - 1, 0, len(K) - 2); u = np.clip((t - K[i, 0]) / np.maximum(K[i + 1, 0] - K[i, 0], 1e-6), 0, 1)
                v += np.where(t >= K[-1, 0], K[-1, 1], K[i, 1]) if spec.get("step") else K[i, 1] + (K[i + 1, 1] - K[i, 1]) * (ease(u) if spec.get("ease", True) else u)
        for f in spec.get("follow", []): v += f[1] * self.signal(f[0], f[2] if len(f) > 2 else 0)
        return v

    def clock(self, seconds, speed=None):
        """Counter for things that repeat every `seconds`: grows from 0 to a whole number. speed (a value) makes it run faster or slower."""
        n = self.cycles(seconds)
        if speed is None: return n * self.t / self.T, n
        s = np.maximum(self.value(speed), 0); s = s if s.max() > 0 else np.ones_like(s); c = np.concatenate([[0], np.cumsum((s[1:] + s[:-1]) / 2)]) / self.fps / seconds; n = max(1, round(c[-1])); return c * n / max(c[-1], 1e-9), n

    # ---------------------------------------------------------------- eyes
    def blinks(self, b, index=0):
        """Eyelids 0..1 and the moments chosen. b: every [2.2, 5.5], at [seconds] instead, double .15, close/hold/open, amount 1."""
        c, h, o = b.get("close", .07), b.get("hold", .04), b.get("open", .15); out = np.zeros(self.N + 1); long = c + h + o
        if "at" in b: times, r = list(b["at"]), np.random.default_rng(0)
        else: times, r = self.moments(b.get("every", [2.2, 5.5]), b.get("seed", self.seed) + index * 17, margin=.6)
        more = [m + long + .1 for m in times if "at" not in b and r.random() < b.get("double", .15) and m + 2 * long + .3 < self.T]
        for m in times + more:
            d = self.t - m; out = np.maximum(out, np.where(d < 0, 0, np.where(d < c, d / c, np.where(d < c + h, 1, np.clip(1 - (d - c - h) / o, 0, 1)))))
        return out * b.get("amount", 1), sorted(times + more)

    def gaze(self, g, blinks=()):
        """Small jumps of the eyes: they rest somewhere, jump, and come back to the drawing at both ends. Returns x, y in -1..1."""
        times, r = self.moments(g.get("every", [2.5, 5]), g.get("seed", self.seed) + 3, margin=.8); x = np.zeros(self.N + 1); y = np.zeros(self.N + 1); now = (0., 0.); jump = .09
        blinks = np.asarray(list(blinks))
        for i, m in enumerate(times):
            if len(blinks) and np.abs(blinks - m).min() < .5: m = blinks[np.abs(blinks - m).argmin()] + .06      # people look elsewhere while they blink
            new = (0., 0.) if i == len(times) - 1 or i % 2 else (r.uniform(-1, 1), r.uniform(-.7, .7)); u = ease(np.clip((self.t - m) / jump, 0, 1))
            for arr, a, z in ((x, now[0], new[0]), (y, now[1], new[1])): k = self.t >= m; arr[k] = a + (z - a) * u[k]
            now = new
        return x, y
