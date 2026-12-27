#!/usr/bin/env python3
"""What is ready on this computer and what is missing:  doctor.py [--links]     (standard library only)

Checks the programs, the ComfyUI server (COMFY_URL), the nodes and the model files of each stage. Missing files are printed with
their official download link and the models/ subfolder they belong to; --links prints all of them.
"""
import os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import find_blender
HF = "https://huggingface.co/Comfy-Org/"; H3, H3I = HF + "MiniMax-H3/resolve/main/", HF + "MiniMax-H3-Image/resolve/main/"
#        stage, loader node, field, name contains (all of them), link (its last folder = subfolder of models/)
MODELS = [("video", "UNETLoader", "unet_name", ("minimax_h3_fl2va",), H3 + "diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors"),
          ("video+edit", "CLIPLoader", "clip_name", ("qwen3vl_32b_minimax_h3",), H3 + "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"),
          ("video", "VAELoader", "vae_name", ("minimax_h3_video_vae",), H3 + "vae/minimax_h3_video_vae_int8_convrot.safetensors"),
          ("video", "VAELoader", "vae_name", ("minimax_h3_audio_vae",), H3 + "vae/minimax_h3_audio_vae_fp32.safetensors"),
          ("video, optional: 4-step speed-up", "LoraLoaderModelOnly", "lora_name", ("h3", "4step"), H3 + "loras/minimax_h3_fl2v_turbo_4step_v1.0_768p_comfyui_bf16.safetensors"),
          ("edit", "UNETLoader", "unet_name", ("minimax_h3_image",), H3I + "diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors"),
          ("edit", "VAELoader", "vae_name", ("minimax_h3_image_vae",), H3I + "vae/minimax_h3_image_vae_fp16.safetensors"),
          ("geometry", "LoadMoGeModel", "model_name", ("moge_2",), HF + "MoGe/resolve/main/geometry_estimation/moge_2_vitl_normal_fp16.safetensors"),
          ("track", "UNETLoader", "unet_name", ("sam3",), HF + "sam3.1/resolve/main/checkpoints/sam3.1_multiplex_fp16.safetensors")]
NODES = {"video": ["MiniMaxH3ImageToVideo", "MiniMaxH3AddGuide", "LTXVSeparateAVLatent", "SaveVideo"], "edit": ["MiniMaxH3ImageConditioning"],
         "geometry": ["MoGeInference", "MoGePointMapToMesh", "SaveGLB"], "track": ["SAM3_Detect", "SAM3_VideoTrack"], "layers (optional)": ["SeeThrough_GenerateLayers"]}
if "-h" in sys.argv or "--help" in sys.argv: raise SystemExit(__doc__)
bad = 0


def say(ok, what, more=""):
    global bad; bad += not ok; print(("ok      " if ok else "MISSING ") + what + (f"   {more}" if more else ""))


say(sys.version_info >= (3, 10), f"python3 {sys.version.split()[0]}", "" if sys.version_info >= (3, 10) else "3.10 or newer")
for exe, why in (("blender", "2.5D scene and renders (5.x; tested with 5.3)"), ("ffmpeg", "frames and videos"), ("ffprobe", "comes with ffmpeg"), ("uv", "runs the numpy tools with their own dependencies")):
    v = find_blender.about() if exe == "blender" else ""; p = v if exe == "blender" else shutil.which(exe)
    say(bool(p), exe, v or ("" if p else why))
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
