"""What loop.py and cutouts.py share: taking a drawing off its green, the paper margin round it, and the list of cut-outs (capas.json)."""
import json, os
import cv2, numpy as np
cv2.setNumThreads(2)
hexa = lambda s: np.array([int(s.lstrip("#")[i:i + 2], 16) for i in (4, 2, 0)], np.float32) / 255      # "#rrggbb" -> BGR


def big(f, k): return f if k == 1 else cv2.resize(f, None, fx=k, fy=k, interpolation=cv2.INTER_LANCZOS4).clip(0, 1)
def soft(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def key(f, scale=1.0, line=None, fill=None, lift=0.0, ink=None):
    """picture (uint8 BGR, or BGRA already cut out) -> colour and transparency, both 0..1. line + fill: two inks for a doodle; lift: clearer colours; ink: a softer black"""
    f = f.astype(np.float32) / 255
    if f.ndim == 3 and f.shape[2] == 4: f = big(f, scale); return f[..., :3], f[..., 3]
    f = big(f, scale); e = np.concatenate([f[:6].reshape(-1, 3), f[-6:].reshape(-1, 3), f[:, :6].reshape(-1, 3), f[:, -6:].reshape(-1, 3)]); bg = np.median(e, 0); ex = lambda c: c[..., 1] - np.maximum(c[..., 0], c[..., 2]); e0 = float(ex(bg))
    if min(bg[0], bg[2]) - bg[1] > .3: n = lambda q: None if not q else "#" + "".join(f"{round(255 * (1 - v)):02x}" for v in hexa(q)[::-1]); u = ((1 - f) * 255).round().astype(np.uint8); c, a = key(u, 1, n(line), n(fill)); c = 1 - c; return (_ink(c, lift, ink), a)      # on magenta, for drawings that have green in them: the negative of magenta is green
    if e0 < .2: raise SystemExit(f"the border is neither green nor magenta (BGR {bg.round(2)}): draw it again on #00FF00, or use --whole for a full picture")
    t = np.clip(ex(f) / e0, 0, 1); a = soft((1 - t - .32) / .42); c = np.clip((f - bg * t[..., None]) / np.maximum(1 - t, .3)[..., None], 0, 1) if not fill else f.copy(); edge = cv2.dilate((a < .5).astype(np.uint8), np.ones((9, 9))) > 0; b, g, r = cv2.split(c)
    g = np.where(edge, np.minimum(g, (np.maximum(r, b) + (r + b) / 2) / 2), np.minimum(g, np.maximum(r, b) + .5 * (1 - t))); c = np.dstack([b, g, r])      # no green rim; greens inside the drawing stay
    if fill:
        y = np.minimum(np.minimum(c[..., 1], np.maximum(r, b)), (r + b) / 2 + .02); L = b * .2 + y * .4 + r * .4; k = soft((L - .2) / .34)[..., None]; c = hexa(line or "#23201f") * (1 - k) + (hexa(fill) + np.clip((L - .70) * .55, -.07, .07)[..., None]) * k
    return _ink(c, lift, ink), a


def _ink(c, lift, ink):
    L = c.mean(2, keepdims=True)
    if ink: q = np.clip((L - .12) / .5, 0, 1); c = np.where(L < .62, hexa(ink) * (1 - q) + c * q, c)
    if lift: c = c + (1 - c) * lift * np.clip((L - .2) / .25, 0, 1)
    return c.clip(0, 1)


def paper(c, a, margin=6, color="#fefcfe"):
    """a margin of paper round the drawing, as a sticker: it separates it from what is behind"""
    if not margin: return np.dstack([bleed(c, a), a])
    h = cv2.GaussianBlur(cv2.dilate(a, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * margin + 1,) * 2)), (0, 0), max(1, margin / 3.5)) * .94; A = a + h * (1 - a); return np.dstack([(c * a[..., None] + hexa(color) * (h * (1 - a))[..., None]) / np.maximum(A, 1e-4)[..., None], A])


def bleed(c, a):
    """the colour of the drawing goes on under what is transparent, so nothing shows at the edges"""
    k = cv2.GaussianBlur(a, (0, 0), 4); q = cv2.GaussianBlur(c * a[..., None], (0, 0), 4) / np.maximum(k, 1e-3)[..., None]; return np.where((a < .6)[..., None], q * (1 - a[..., None]) + c * a[..., None], c).clip(0, 1)


def specks(a, least):
    """without the loose dots smaller than `least` px, all at once"""
    n, lab, st, _ = cv2.connectedComponentsWithStats((a > .3).astype(np.uint8)); small = st[:, 4] < least; small[0] = False; a[small[lab]] = 0; return a


def save(path, im, quality=93): os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True); cv2.imwrite(path, (im * 255).round().clip(0, 255).astype(np.uint8), [cv2.IMWRITE_WEBP_QUALITY, quality])


def note(folder, **new):
    """writes in <folder>/capas.json what each cut-out measures"""
    J = os.path.join(folder, "capas.json"); d = json.load(open(J)) if os.path.exists(J) else {}; d.update(new); os.makedirs(folder, exist_ok=True); json.dump(d, open(J, "w"), indent=1)


def over(im, bg):
    if im.dtype == np.uint8: im = im.astype(np.float32) / 255
    if im.ndim == 2: im = np.dstack([im] * 3)
    return im if im.shape[2] == 3 else im[..., :3] * im[..., 3:] + bg * (1 - im[..., 3:])
