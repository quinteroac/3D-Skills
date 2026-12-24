#!/usr/bin/env python3
"""Pictures of fixed moments of a page made with page.py, with Chrome or Chromium without a window (standard library only).

  shot.py page.html drafts/look.png "t=1&look=.8,.2" "t=1.6&clip=sip" [--size 1280x720] [--gpu]
  shot.py page.html drafts/sip.png --clip sip --from 0 --to 4.6 --every .2            a row of moments of one clip

One state gives look.png, several give look_00.png, look_01.png... In a state: t = seconds, clip, look=x,y, expr=name, set=group:name,
shape=name:value, springs=0, wind=0, cam=-1..1, ui=0 (without the dialogue; the default here, ui=1 shows it). Add "live" to watch the page run by itself for t
seconds instead of a fixed moment. Errors of the page are printed and end with code 1."""
import argparse, base64, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chrome import Chrome
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("page"); p.add_argument("out"); p.add_argument("states", nargs="*"); p.add_argument("--size", default="1280x720"); p.add_argument("--gpu", action="store_true")
p.add_argument("--clip"); p.add_argument("--from", dest="a", type=float, default=0); p.add_argument("--to", type=float, default=2); p.add_argument("--every", type=float, default=.25); p.add_argument("--more", default="", help="added to every state"); a = p.parse_intermixed_args()
if a.clip: a.states += [f"t={a.a + i * a.every:.3f}&clip={a.clip}" for i in range(int((a.to - a.a) / a.every + 1e-6) + 1)]
W, H = map(int, a.size.split("x")); bad = 0
with Chrome(W, H, a.gpu) as tab:
    js = tab.js; root, ext = os.path.splitext(a.out); os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); url = a.page if "://" in a.page else "file://" + os.path.abspath(a.page)
    for i, st in enumerate(a.states or ["t=1"]):
        live = "live" in st.split("&"); q = dict(x.split("=", 1) for x in st.split("&") if "=" in x); st = "&".join(x for x in [st, a.more] + ([] if "ui=" in st + a.more or live else ["ui=0"]) if x); tab("Page.navigate", url="about:blank"); tab("Page.navigate", url=url + ("" if live else "#" + st)); t0 = time.time()
        while (js("document.title") not in ("ready", "error") if not live else js("!window.puppet")):
            if time.time() - t0 > 90: print("the page did not finish"); bad = 1; break
            time.sleep(.05)
        if live: time.sleep(float(q.get("t", 1)))
        if js("document.title") == "error": bad = 1; print("page error:", js("document.querySelector('#loading')?.textContent"))
        n = a.out if len(a.states) < 2 else f"{root}_{i:02d}{ext}"; open(n, "wb").write(base64.b64decode(tab("Page.captureScreenshot", format="png")["data"])); print(n, "", st)
    for x in dict.fromkeys(tab.log): print(x); bad |= not x.startswith("warning")
sys.exit(int(bool(bad)))
