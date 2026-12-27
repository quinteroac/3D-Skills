#!/usr/bin/env python3
"""What is ready on this computer and what is missing:  doctor.py [--links]     (standard library only)

Checks the programs, the ComfyUI server (COMFY_URL), the nodes and the model files of each stage. Missing files are printed with
their official download link and the models/ subfolder they belong to; --links prints all of them. Music made with ACE Music: https://acemusic.ai
"""
import os, shutil, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
HF = "https://huggingface.co/Comfy-Org/"; H3, H3I = HF + "MiniMax-H3/resolve/main/", HF + "MiniMax-H3-Image/resolve/main/"
#        stage, loader node, field, name contains (all of them), link (its last folder = subfolder of models/)
MODELS = [("drawings and walk", "CLIPLoader", "clip_name", ("qwen3vl_32b_minimax_h3",), H3 + "text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"),
          ("drawings", "UNETLoader", "unet_name", ("minimax_h3_image",), H3I + "diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors"),
          ("drawings", "VAELoader", "vae_name", ("minimax_h3_image_vae",), H3I + "vae/minimax_h3_image_vae_fp16.safetensors"),
          ("the walk", "UNETLoader", "unet_name", ("minimax_h3_fl2va",), H3 + "diffusion_models/minimax_h3_fl2va_pruned_int8_convrot.safetensors"),
          ("the walk", "VAELoader", "vae_name", ("minimax_h3_video_vae",), H3 + "vae/minimax_h3_video_vae_int8_convrot.safetensors"),
          ("the walk", "VAELoader", "vae_name", ("minimax_h3_audio_vae",), H3 + "vae/minimax_h3_audio_vae_fp32.safetensors"),
          ("the walk, optional: in a third of the time", "LoraLoaderModelOnly", "lora_name", ("h3", "4step"), H3 + "loras/minimax_h3_fl2v_turbo_4step_v1.0_768p_comfyui_bf16.safetensors"),
          ("new music, optional", "CheckpointLoaderSimple", "ckpt_name", ("ace_music_v1_flash",), HF + "ACE-Music-V1-Flash/resolve/main/checkpoints/ace_music_v1_flash_int8_convrot.safetensors")]
NODES = {"drawings": ["MiniMaxH3ImageConditioning"], "the walk": ["MiniMaxH3ImageToVideo", "LTXVSeparateAVLatent"], "new music, optional": ["AceMusicFlashGenerateABC", "TextEncodeAceMusicFlash", "EmptyAceMusicFlashLatentAudio"]}
if "-h" in sys.argv or "--help" in sys.argv: print(__doc__); sys.exit()
bad = 0


def say(ok, what, more=""):
    global bad; bad += not ok; print(("ok      " if ok else "MISSING ") + what + (f"   {more}" if more else ""))


for exe, why in (("node", "OpenFilm, which shows and renders the film (npx -y openfilm@latest; Node 22.2 or newer)"), ("npx", "comes with Node"), ("ffmpeg", "videos and sound"), ("ffprobe", "comes with ffmpeg"), ("uv", "runs the numpy tools with their own dependencies")):
    p = shutil.which(exe); v = subprocess.run([p, "--version"], capture_output=True, text=True).stdout.strip() if p and exe == "node" else ""; say(bool(p), exe, v or ("" if p else why))
import comfy
try: v = comfy._get("/system_stats"); up = True
except Exception as e: up = False; say(False, f"ComfyUI at {comfy.BASE}", f"{e}. Start it, or set COMFY_URL. Only new drawings, the walk and new music need it: a film with the drawings already made does not")
if up:
    d = v["devices"][0]; say(True, f"ComfyUI {v['system']['comfyui_version']} at {comfy.BASE}", f"{d['vram_total'] / 2**30:.0f} GB VRAM, {d['vram_free'] / 2**30:.0f} free")
    for stage, names in NODES.items():
        for n in names:
            try: comfy.node_info(n)
            except (SystemExit, Exception): (print(f"absent  node {n}   {stage}") if "optional" in stage else say(False, f"node {n}", f"{stage}: update ComfyUI"))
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
