#!/usr/bin/env python3
"""What is ready on this computer and what is missing:  doctor.py [--links]     (standard library only)

Checks the programs, the ComfyUI server (COMFY_URL), the nodes and the model files each stage uses. Missing files are printed
with their official download link and the models/ subfolder they belong to; --links prints all of them.
"""
import os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import find_blender
HF = "https://huggingface.co/Comfy-Org/"
H3, H3I, PX = HF + "MiniMax-H3/resolve/main/", HF + "MiniMax-H3-Image/resolve/main/", HF + "Pixal3D/resolve/main/"
#        stage       loader node, field, name contains (all of them), link (the last folder in the link = subfolder of models/)
MODELS = [("keyframe", "UNETLoader", "unet_name", "minimax_h3_image", H3I + "diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors"),
          ("keyframe", "VAELoader", "vae_name", "minimax_h3_image_vae", H3I + "vae/minimax_h3_image_vae_fp16.safetensors"),
          ("keyframe+video", "CLIPLoader", "clip_name", "qwen3vl_32b_minimax_h3", H3 + "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"),
          ("video", "UNETLoader", "unet_name", "minimax_h3_fl2va", H3 + "diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors"),
          ("video", "VAELoader", "vae_name", "minimax_h3_video_vae", H3 + "vae/minimax_h3_video_vae_int8_convrot.safetensors"),
          ("video, optional: 4-step speed-up", "LoraLoaderModelOnly", "lora_name", ("minimax_h3", "4step", "fl2v"), H3 + "loras/minimax_h3_fl2v_turbo_4step_v1.0_768p_comfyui_bf16.safetensors"),
          ("video --mode r2v, optional", "UNETLoader", "unet_name", "minimax_h3_ref2va", H3 + "diffusion_models/minimax_h3_ref2va_pruned_int8_convrot.safetensors"),
          ("views", "LoadBackgroundRemovalModel", "bg_removal_name", "birefnet", HF + "BiRefNet/resolve/main/background_removal/birefnet.safetensors"),
          ("mesh", "UNETLoader", "unet_name", "pixal3d_multiview", PX + "diffusion_models/pixal3d_multiview_int8_convrot.safetensors"),
          ("mesh", "CLIPVisionLoader", "clip_name", "dino_v3_l_naf", PX + "clip_vision/dino_v3_L_naf_fp32.safetensors"),
          ("mesh", "VAELoader", "vae_name", "trellis_2_shape", PX + "vae/trellis_2_shape_vae_bf16.safetensors"),
          ("mesh", "VAELoader", "vae_name", "trellis_2_texture", PX + "vae/trellis_2_texture_vae_bf16.safetensors"),
          ("mesh --single, optional", "UNETLoader", "unet_name", "trellis_2", HF + "TRELLIS.2/resolve/main/diffusion_models/trellis_2_int8_convrot.safetensors")]
NODES = {"keyframe": ["MiniMaxH3ImageConditioning"], "video": ["MiniMaxH3ImageToVideo", "MiniMaxH3AddGuide", "SaveVideo"], "views": ["RemoveBackground"],
         "mesh": ["Pixal3DMultiViewConditioning", "Trellis2ShapeStage", "Trellis2TextureStage", "RemeshMesh", "PaintMesh", "SaveGLB"]}
if "-h" in sys.argv or "--help" in sys.argv: raise SystemExit(__doc__)
bad = 0
def say(ok, what, more=""):
    global bad; bad += not ok; print(("ok      " if ok else "MISSING ") + what + (f"   {more}" if more else ""))


say(sys.version_info >= (3, 10), f"python3 {sys.version.split()[0]}", "" if sys.version_info >= (3, 10) else "3.10 or newer")
for exe, why in (("blender", "model, physics, renders (5.x; tested with 5.3)"), ("ffmpeg", "frames and videos"), ("uv", "runs the numpy tools with their own dependencies")):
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
            except (SystemExit, Exception): say(False, f"node {n}", f"stage {stage}: update ComfyUI")
for stage, node, field, part, link in MODELS:
    have = []
    if up:
        try: have = [x for x in comfy.options(node, field) if all(q in x.lower() for q in ((part,) if isinstance(part, str) else part))]
        except (SystemExit, Exception): pass
        if have: print(f"ok      {stage}: {have[0]}")
        elif "optional" in stage: print(f"absent  {stage}: {part if isinstance(part, str) else ' + '.join(part)}")
        else: say(False, f"{stage}: {part if isinstance(part, str) else ' + '.join(part)}")
    else: print(f"?       {stage}: {part if isinstance(part, str) else ' + '.join(part)}")
    if not have or "--links" in sys.argv: print(f"          models/{link.split('/')[-2]}/  <-  {link}")
print("\nReady." if not bad else f"\n{bad} thing(s) missing."); sys.exit(bool(bad))
