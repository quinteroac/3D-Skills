#!/usr/bin/env python3
"""Puppet + scenery + dialogue -> one .html file that opens with a double click, without a server or a connection (standard library only).

  page.py scene.json --puppet export/name --out export/name.html [--background export/scenery.glb]

export/name.glb and .json come from blender/puppet.py. The format of scene.json is in references/engines.md.
demo.min.js is puppet.js + demo.js + three.js already packed. After changing them, pack them again:
  cd <empty folder> && npm init -y && npm i three@0.188.0 esbuild@0.28.2
  NODE_PATH=node_modules npx esbuild <skill>/tools/web/demo.js --bundle --minify --format=iife --legal-comments=eof --outfile=<skill>/tools/web/demo.min.js"""
import argparse, base64, html, json, os
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
p.add_argument("scene"); p.add_argument("--puppet", required=True); p.add_argument("--background"); p.add_argument("--out", required=True); a = p.parse_args()
here = os.path.dirname(os.path.abspath(__file__)); rd = lambda f: open(f, encoding="utf-8").read(); S = json.loads(rd(a.scene)); safe = lambda j: j.replace("</", "<\\/")
b64 = lambda i, f: f'<script type="application/octet-stream" id="{i}">{base64.b64encode(open(f, "rb").read()).decode()}</script>'
d = [f'<script type="application/json" id="scene-json">{safe(json.dumps(S, ensure_ascii=False))}</script>', f'<script type="application/json" id="puppet-json">{safe(json.dumps(json.loads(rd(a.puppet + ".json")), ensure_ascii=False))}</script>', b64("puppet-glb", a.puppet + ".glb")]
if a.background: d.append(b64("background-glb", a.background))
t = rd(here + "/page.html"); parts = {"lang": S.get("lang", "en"), "title": html.escape(S.get("title", "Puppet")), "loading": html.escape(S.get("text", {}).get("loading", "Loading...")), "data": "\n".join(d), "script": rd(here + "/demo.min.js").replace("</script", "<\\/script")}
for k, v in parts.items(): a_, b_ = t.split("{{" + k + "}}", 1); t = a_ + v + b_
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); open(a.out, "w", encoding="utf-8").write(t); print(a.out, f"{os.path.getsize(a.out) / 2**20:.1f} MB")
