#!/usr/bin/env python3
"""What is ready on this computer and what is missing:  doctor.py [--links]     (standard library only)

Checks the programs, the ComfyUI server (COMFY_URL), the nodes and the model files of each stage. Missing files are printed with
their official download link and the models/ subfolder they belong to; --links prints all of them.
"""
import os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import find_blender
HF = "https://huggingface.co/Comfy-Org/"; H3, H3I = HF + "MiniMax-H3/resolve/main/", HF + "MiniMax-H3-Image/resolve/main/"
#        stage, loader node, field, name contains (all of them), link (its last folder = subfolder of models/)
MODELS = [("edit", "CLIPLoader", "clip_name", ("qwen3vl_32b_minimax_h3",), H3 + "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"),
          ("edit", "UNETLoader", "unet_name", ("minimax_h3_image",), H3I + "diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors"),
          ("edit", "VAELoader", "vae_name", ("minimax_h3_image_vae",), H3I + "vae/minimax_h3_image_vae_fp16.safetensors"),
          ("scenery, optional", "LoadMoGeModel", "model_name", ("moge_2",), HF + "MoGe/resolve/main/geometry_estimation/moge_2_vitl_normal_fp16.safetensors")]
NODES = {"edit": ["MiniMaxH3ImageConditioning"], "scenery (optional)": ["MoGeInference", "MoGePointMapToMesh", "SaveGLB"], "layers (optional)": ["SeeThrough_GenerateLayers"]}
if "-h" in sys.argv or "--help" in sys.argv: raise SystemExit(__doc__)
bad = 0


def say(ok, what, more=""):
    global bad; bad += not ok; print(("ok      " if ok else "MISSING ") + what + (f"   {more}" if more else ""))


say(sys.version_info >= (3, 10), f"python3 {sys.version.split()[0]}", "" if sys.version_info >= (3, 10) else "3.10 or newer")
for exe, why in (("blender", "bones, clips and the .glb (5.x; tested with 5.3)"), ("ffmpeg", "contact sheets"), ("ffprobe", "comes with ffmpeg"), ("uv", "runs the numpy tools with their own dependencies")):
    v = find_blender.about() if exe == "blender" else ""; p = v if exe == "blender" else shutil.which(exe)
    say(bool(p), exe, v or ("" if p else why))
sys.path.append(os.path.dirname(os.path.abspath(__file__)) + "/web"); import chrome
for names, why in ((chrome.NAMES, "pictures of the page with web/shot.py; the page itself opens in any browser"), (("godot", "godot4", "Godot", "/Applications/Godot.app/Contents/MacOS/Godot"), "only to open the Godot project; 4.4 or newer")):
    p = next((shutil.which(x) for x in names if shutil.which(x)), None); print(f"ok      {os.path.basename(p)}" if p else f"absent  {names[0]} (optional)   {why}")
import comfy
try: v = comfy._get("/system_stats"); up = True
except Exception as e: up = False; say(False, f"ComfyUI at {comfy.BASE}", f"{e}. Start it, or set COMFY_URL")
if up:
    d = v["devices"][0]; say(True, f"ComfyUI {v['system']['comfyui_version']} at {comfy.BASE}", f"{d['vram_total'] / 2**30:.0f} GB VRAM")
    for stage, names in NODES.items():
        for n in names:
            try: comfy.node_info(n)
            except (SystemExit, Exception): (print(f"absent  node {n}   stage {stage}") if "optional" in stage else say(False, f"node {n}", f"stage {stage}: update ComfyUI"))
for stage, node, field, parts, link in MODELS:
    have = []
    if up:
        try: have = [x for x in comfy.options(node, field) if all(q in x.lower() for q in parts)]
        except (SystemExit, Exception): pass
    label = f"{stage}: {have[0] if have else ' + '.join(parts)}"
    if have: print("ok      " + label)
    elif not up: print("?       " + label)
    elif "optional" in stage: print("absent  " + label)
    else: say(False, label)
    if not have or "--links" in sys.argv: print(f"          models/{link.split('/')[-2]}/  <-  {link}")
print("\nReady." if not bad else f"\n{bad} thing(s) missing."); sys.exit(bool(bad))
