#!/usr/bin/env -S uv run -q --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow"]
# ///
"""The animation plan that the user approves before anything is drawn or animated:  plan.py plan.json --out plan

Writes plan.jpg (the picture with every element numbered) and plan.md (the table, the settings and what has to be invented). Write the texts of plan.json in the user's language:

  {"title": "...", "image": "ref/original.png",
   "settings": [["Length", "12 s, loop"], ["Format", "..."], ["Music", "..."]],
   "columns":  ["#", "What", "Movement", "Strength", "With music"],
   "rows":     [{"box": [x0, y0, x1, y1], "cells": ["Candle", "flame, and its light on the face", "soft", "grows with the bass"]}],
   "invented": ["what is hidden in the drawing and has to be made up"], "labels": {"settings": "Settings", "invented": "To be invented"},
   "approved": null}

box = where it is, in fractions of the picture (read them with grid.py). check.py uses the same boxes to see that every row of the plan really moves in the video;
"moves": false marks a row that must stay still. "approved" keeps what the user said, once they have said it."""
import argparse, json, os
from PIL import Image, ImageDraw, ImageFont
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument("plan"); p.add_argument("--out", required=True); p.add_argument("--width", type=int, default=1100); a = p.parse_args()
J = json.load(open(a.plan, encoding="utf-8")); im = Image.open(os.path.join(os.path.dirname(os.path.abspath(a.plan)), J["image"])).convert("RGB"); im = im.resize((a.width, round(im.height * a.width / im.width)), Image.LANCZOS); W, H = im.size
HUES = ["#ff5a5f", "#ffb400", "#00c2a8", "#4d8dff", "#c264ff", "#ff7ac6", "#7ed321", "#ff8a3d", "#29d0ff", "#b8a1ff"]; d = ImageDraw.Draw(im, "RGBA"); f = ImageFont.load_default(max(20, W // 32)); r = W // 34; used = []
for i, q in enumerate(J["rows"]):
    if len(q["cells"]) != len(J["columns"]) - 1: raise SystemExit(f"row {i + 1} has {len(q['cells'])} cells and there are {len(J['columns']) - 1} columns after the number")
    x0, y0, x1, y1 = [v * s for v, s in zip(q["box"], (W, H, W, H))]; c = HUES[i % len(HUES)]; d.rounded_rectangle([x0, y0, x1, y1], 14, outline="#000000a0", width=7); d.rounded_rectangle([x0 + 1, y0 + 1, x1 - 1, y1 - 1], 13, outline=c, width=4)
    spots = [(x, y) for y in (y0, y1) for x in (x0, x1)] + [((x0 + x1) / 2, y0), ((x0 + x1) / 2, y1)]; spots = [(min(max(x, r + 3), W - r - 3), min(max(y, r + 3), H - r - 3)) for x, y in spots]
    x, y = max(spots, key=lambda s: min([((s[0] - u) ** 2 + (s[1] - v) ** 2) ** .5 for u, v in used] or [9e9]) if spots.index(s) or used else 9e9) if any(((spots[0][0] - u) ** 2 + (spots[0][1] - v) ** 2) ** .5 < 2.2 * r for u, v in used) else spots[0]
    used.append((x, y)); d.ellipse([x - r, y - r, x + r, y + r], fill=c, outline="black", width=3); d.text((x, y), str(i + 1), fill="black", font=f, anchor="mm")
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); im.save(a.out + ".jpg", quality=90); cell = lambda s: str(s).replace("|", "/").replace("\n", " "); L = J.get("labels", {})
row = lambda q: "| " + " | ".join(map(cell, q)) + " |"; md = [f"# {J.get('title', 'Animation plan')}", "", f"![]({os.path.basename(a.out)}.jpg)", "", row(J["columns"]), "|" + "---|" * len(J["columns"])] + [row([i + 1, *q["cells"]]) for i, q in enumerate(J["rows"])]
if J.get("settings"): md += ["", f"**{L.get('settings', 'Settings')}**", ""] + [f"- {k}: {v}" for k, v in J["settings"]]
if J.get("invented"): md += ["", f"**{L.get('invented', 'To be invented')}**", ""] + [f"- {q}" for q in J["invented"]]
open(a.out + ".md", "w", encoding="utf-8").write("\n".join(md) + "\n"); print(f"{a.out}.jpg {a.out}.md  {len(J['rows'])} rows, " + (f"approved: {J['approved']}" if J.get("approved") else "NOT approved yet: show both to the user and wait for the answer"))
