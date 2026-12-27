"""Renders that can be trusted, for the frames.py of each skill:  safe.still("frames/0001.png")

When the video memory runs out EEVEE does not fail: it writes a frame of one flat colour and goes on. A process that
is stopped half way leaves half a file. So every frame is written with another name, looked at, and only then gets its own: what is there is good.
A flat frame is rendered again, twice, giving the other processes time to finish. If it stays flat and the shot was not fading, it stops and says so."""
import os, sys, time
import bpy
import numpy as np

last = {"light": None}                                                    # how bright the frame before was: a fade to black is not a failure


def look(path):
    """(difference between its lightest and darkest pixels, average brightness), from 0 to 1. Transparent pixels count as such."""
    im = bpy.data.images.load(os.path.abspath(path), check_existing=False)
    try: w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a)
    finally: bpy.data.images.remove(im)
    a = a.reshape(-1, 4)[::7]; return float((a.max(0) - a.min(0)).max()), float((a[:, :3].mean(1) * a[:, 3]).mean())


def still(path, blank_ok=False, tries=3):
    """Renders the current frame of the scene to path"""
    r = bpy.context.scene.render; part = f"{os.path.splitext(path)[0]}.part.png"; os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    for i in range(tries):
        r.filepath = os.path.abspath(part); bpy.ops.render.render(write_still=True); span, light = look(part)
        if span > .012 or blank_ok or last["light"] is not None and (last["light"] < .03 or last["light"] > .97): last["light"] = light; os.replace(part, path); return
        if i + 1 < tries: print(f"{os.path.basename(path)} came out flat: again", flush=True); time.sleep(4 * (i + 1))
    os.remove(part); print(f"\n{os.path.basename(path)} is one flat colour after {tries} tries. The video memory is full (python3 tools/comfy.py free, or fewer processes at once), or nothing is in front of the camera in that frame. If it has to be flat: --blank-ok", file=sys.stderr, flush=True); raise SystemExit(1)
