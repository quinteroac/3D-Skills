#!/usr/bin/env python3
"""Records a page made with page.py as a video, following a list of what the player does (needs Chrome and ffmpeg).

  film.py page.html scripts/film.json --out export/name.mp4 [--size 1280x720] [--scale 1.5] [--fps 30] [--jobs 4] [--gpu] [--from 0 --to 5]

film.json:  {"seconds": 30, "do": [{"t": 1, "mouse": [0.8, 0.2]}, {"t": 4, "click": "#box"}, {"t": 7, "click": "Yes"}, {"t": 12, "touch": "hand"}, {"t": 15, "run": "puppet.play('sip')"}]}
  mouse   where the pointer is at that second, as fractions of the page; it travels there from the previous place
  click   a CSS selector, or the text of a button. It must already be on the page "lead" seconds before (0.7): that is when the pointer sets off
  touch   a bone of the puppet        run   any JavaScript
The page runs on a clock of its own, one step per picture, so the video is smooth and always the same however slow the computer is. --size is the page and
--scale multiplies its pixels: 1280x720 with 1.5 = 1080p. It has no sound."""
import argparse, base64, concurrent.futures as cf, json, os, shutil, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chrome import Chrome
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = p.add_argument; A("page"); A("script"); A("--out", required=True); A("--size", default="1280x720"); A("--scale", type=float, default=1.5); A("--fps", type=int, default=30); A("--jobs", type=int, default=4); A("--gpu", action="store_true"); A("--from", dest="a", type=float, default=0); A("--to", type=float)
A("--no-cursor", action="store_true"); A("--crf", type=int, default=17); a = p.parse_args(); F = json.load(open(a.script, encoding="utf-8")); W, H = map(int, a.size.split("x")); N0, N1 = round(a.a * a.fps), round((a.to or F["seconds"]) * a.fps)
CLOCK = """(() => { let T = 0, id = 0, seed = 7; const timers = new Map(); let frames = [];
  performance.now = () => T; Math.random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  window.setTimeout = (f, ms = 0, ...a) => { timers.set(++id, [T + Math.max(0, ms), f, a]); return id; }; window.clearTimeout = i => timers.delete(i);
  window.requestAnimationFrame = f => { frames.push([++id, f]); return id; }; window.cancelAnimationFrame = i => { frames = frames.filter(q => q[0] !== i); };
  window.__go = t => { for (;;) { const n = [...timers].filter(q => q[1][0] <= t).sort((a, b) => a[1][0] - b[1][0] || a[0] - b[0])[0]; if (!n) break; timers.delete(n[0]); T = Math.max(T, n[1][0]); n[1][1](...n[1][2]); }
    T = t; for (const q of document.getAnimations()) { q.pause(); q.currentTime = T; } const now = frames; frames = []; for (const q of now) q[1](T); }; })();"""
FILM = """(() => { const S = %s, me = { x: innerWidth * .5, y: innerHeight * .45 }; let from = null, to = null; const todo = S.do.map((q, i) => ({ ...q, i, lead: q.lead ?? .7 })).sort((a, b) => a.t - b.t);
  const c = document.createElement('div'); c.innerHTML = '<svg width="30" height="36" viewBox="0 0 20 24"><path d="M2 1.5v18l4.6-4.3 3 7 3.2-1.4-3-6.8h6.4z" fill="#fff" stroke="#1d1b2e" stroke-width="1.6" stroke-linejoin="round"/></svg>'; c.style.cssText = 'position:fixed;left:-3px;top:-2px;z-index:99;pointer-events:none;filter:drop-shadow(0 2px 3px rgb(0 0 0/.35));transform-origin:3px 2px'; if (%s) document.body.append(c);
  const find = w => { let e = null; try { e = document.querySelector(w); } catch {} e ||= [...document.querySelectorAll('button')].find(b => b.textContent.trim() === w); if (!e) throw Error('nothing to click: ' + w); return e; };
  const place = q => { if (q.mouse) return { x: q.mouse[0] * innerWidth, y: q.mouse[1] * innerHeight }; if (q.click) { const r = find(q.click).getBoundingClientRect(); return { x: r.x + r.width * (q.at?.[0] ?? .5), y: r.y + r.height * (q.at?.[1] ?? .6) }; }
    const v = puppet.bones[q.touch].getWorldPosition(puppet.group.position.clone()).project(stage.camera); return { x: (v.x + 1) / 2 * innerWidth, y: (1 - v.y) / 2 * innerHeight }; };
  let pressed = -9; const send = (type, x, y) => { const e = document.elementFromPoint(x, y) || document.body; e.dispatchEvent(new (type === 'click' ? MouseEvent : PointerEvent)(type, { clientX: x, clientY: y, bubbles: true, cancelable: true, view: window })); };
  window.__film = t => { __go(t * 1000);
    const moves = todo.filter(q => !q.run), next = moves.find(q => !q.done); if (next) { const start = next.mouse ? (moves[moves.indexOf(next) - 1]?.t ?? 0) : Math.max(next.t - next.lead, moves[moves.indexOf(next) - 1]?.t ?? 0);
      if (t >= start) { if (to?.i !== next.i) { from = { ...me }; to = { i: next.i, ...place(next), start }; } const u = Math.min(1, (t - start) / Math.max(.01, next.t - start)), k = u * u * (3 - 2 * u); me.x = from.x + (to.x - from.x) * k; me.y = from.y + (to.y - from.y) * k; } }
    send('pointermove', me.x, me.y);
    for (const q of todo) if (!q.done && t >= q.t - 1e-6) { q.done = true; if (q.run) (0, eval)(q.run); else if (!q.mouse) { pressed = t; send('click', me.x, me.y); } }
    c.style.transform = `translate(${me.x}px,${me.y}px) scale(${t - pressed < .16 ? .82 : 1})`; }; })()"""


def work(job):
    i0, i1, tmp = job
    with Chrome(W, H, a.gpu, a.scale) as tab:
        tab("Page.addScriptToEvaluateOnNewDocument", source=CLOCK); tab("Page.navigate", url="file://" + os.path.abspath(a.page)); t0 = time.time()
        while not tab.js("!!window.puppet && !document.querySelector('#loading')"):
            if time.time() - t0 > 90: raise SystemExit("the page did not finish loading")
            time.sleep(.05)
        tab.js("document.fonts.ready.then(() => 1)"); tab.js(FILM % (json.dumps(F), "false" if a.no_cursor else "true")); tab.js("window.__draw = stage.renderer.render; stage.renderer.render = (s, c) => { s.updateMatrixWorld(); c.updateMatrixWorld(); }")      # what comes before this part is played without drawing it
        for i in range(0, i0, 200): tab.js(f"for (let i = {i}; i < {min(i + 200, i0)}; i++) __film(i / {a.fps})")
        tab.js("stage.renderer.render = window.__draw")
        for i in range(i0, i1):
            tab.js(f"__film({i} / {a.fps})"); open(f"{tmp}/{i - N0:05d}.jpg", "wb").write(base64.b64decode(tab("Page.captureScreenshot", format="jpeg", quality=97, optimizeForSpeed=True)["data"]))
        return tab.log


tmp = tempfile.mkdtemp(prefix="film_"); t0 = time.time()
try:
    n = max(1, min(a.jobs, N1 - N0)); cut = [N0 + (N1 - N0) * k // n for k in range(n + 1)]
    with cf.ThreadPoolExecutor(n) as ex: logs = [x for q in ex.map(work, [(cut[k], cut[k + 1], tmp) for k in range(n)]) for x in q]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(a.fps), "-i", tmp + "/%05d.jpg", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2:out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow", "-crf", str(a.crf), "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", a.out], check=True)
finally: shutil.rmtree(tmp, ignore_errors=True)
for x in dict.fromkeys(logs): print(x)
print(f"{a.out}  {(N1 - N0) / a.fps:.1f} s  {os.path.getsize(a.out) / 2**20:.1f} MB  made in {time.time() - t0:.0f} s"); sys.exit(any(not x.startswith("warning") for x in logs))
