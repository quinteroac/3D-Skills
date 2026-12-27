#!/usr/bin/env python3
"""MiniMax H3 through a local ComfyUI: video with sound from an illustration, and picture edits (expressions, clean plates).

  h3.py video --first ref/original.png [--last ref/end.png] [--guide 0.6=ref/mid.png ...] --prompt-file prompts/video.txt \
              --out video/h3.mp4 [--size 768x1376] [--frames 124] [--lora 4step --steps 6 --sampler euler] [--seed N] [--count N]
  h3.py edit  --ref ref/original.png [--ref other.png] --prompt-file prompts/plate.txt --out ref/plate.png [--size 1536x2752] [--count N]

--ref repeated = <Picture 1>, <Picture 2>... in the prompt. --count N makes N variants with consecutive seeds (name_SEED.ext).
--dry-run prints the graph instead of running it. Sizes must be multiples of 32; frames are rounded up to 17k+5 (124 = 5.2 s).
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy as c


def size(s):
    w, h = map(int, s.lower().split("x"))
    if w % 32 or h % 32: raise SystemExit("H3 needs width and height in multiples of 32")
    return w, h


def text(a): return open(a.prompt_file, encoding="utf-8").read().strip() if a.prompt_file else a.prompt


def names(a):
    root, ext = os.path.splitext(a.out)
    return [a.out] if a.count == 1 else [f"{root}_{a.seed + k}{ext}" for k in range(a.count)]


def edit(a):
    w, h = size(a.size); g = c.Graph()
    g.add("u", "UNETLoader", unet_name=c.pick("UNETLoader", "unet_name", "minimax_h3_image"), weight_dtype="default")
    g.add("cl", "CLIPLoader", clip_name=c.pick("CLIPLoader", "clip_name", "qwen3vl_32b_minimax_h3"), type="minimax", device="default")
    g.add("v", "VAELoader", vae_name=c.pick("VAELoader", "vae_name", "minimax_h3_image_vae_fp16", "minimax_h3_image_vae"))
    cond = dict(clip=["cl", 0], vae=["v", 0], prompt=text(a), width=w, height=h)
    for i, r in enumerate(a.ref, 1):
        g.add(f"i{i}", "LoadImage", image=c.upload(r)); cond[f"images.image_{i}"] = [f"i{i}", 0]
    g.add("c", "MiniMaxH3ImageConditioning", **cond)
    g.add("z", "ConditioningZeroOut", conditioning=["c", 0])
    for k in range(a.count):
        g.add(f"k{k}", "KSampler", model=["u", 0], positive=["c", 0], negative=["z", 0], latent_image=["c", 1], seed=a.seed + k,
              steps=a.steps or 6, cfg=1.0, sampler_name="euler", scheduler="simple", denoise=1.0)
        g.add(f"d{k}", "VAEDecode", samples=[f"k{k}", 0], vae=["v", 0])
        g.add(f"s{k}", "SaveImage", images=[f"d{k}", 0], filename_prefix="25d/edit")
    if a.dry_run: return print(json.dumps(g, indent=1))
    o = c.run(g)
    for k, n in enumerate(names(a)): print(c.fetch(c.files(o, f"s{k}")[0], n))


def video(a):
    w, h = size(a.size); n = a.frames + (5 - a.frames % 17) % 17          # H3 frame grid: 17k + 5
    g = c.Graph()
    m = g.add("u", "UNETLoader", unet_name=c.pick("UNETLoader", "unet_name", "minimax_h3_fl2va"), weight_dtype="default")
    if a.lora:
        m = g.add("l", "LoraLoaderModelOnly", model=m, lora_name=c.pick("LoraLoaderModelOnly", "lora_name", (a.lora.lower(), "h3", "fl2v"), (a.lora.lower(), "h3")), strength_model=a.lora_strength)
    g.add("cl", "CLIPLoader", clip_name=c.pick("CLIPLoader", "clip_name", "qwen3vl_32b_minimax_h3"), type="minimax", device="default")
    g.add("v", "VAELoader", vae_name=c.pick("VAELoader", "vae_name", "minimax_h3_video_vae_int8", "minimax_h3_video_vae"))
    g.add("av", "VAELoader", vae_name=c.pick("VAELoader", "vae_name", "minimax_h3_audio_vae"))
    cond = dict(clip=["cl", 0], vae=["v", 0], prompt=text(a), width=w, height=h, length=n)
    scaled = lambda key, path: (g.add(key + "0", "LoadImage", image=c.upload(path)),
                                g.add(key, "ImageScale", image=[key + "0", 0], upscale_method="lanczos", width=w, height=h, crop="center"))[1]
    for k in ("first", "last"):
        if getattr(a, k): cond[k + "_frame"] = scaled(k, getattr(a, k))
    g.add("c", "MiniMaxH3ImageToVideo", **cond); pos = ["c", 0]
    for i, s in enumerate(a.guide):
        at, path = s.split("=", 1)
        pos = g.add(f"ag{i}", "MiniMaxH3AddGuide", positive=pos, latent=["c", 1], vae=["v", 0], image=scaled(f"gs{i}", path),
                    frame_idx=round(float(at) * (n - 1)) if float(at) <= 1 else int(at))
    g.add("gd", "BasicGuider", model=m, conditioning=pos)
    g.add("sa", "KSamplerSelect", sampler_name=a.sampler)
    g.add("sg", "BasicScheduler", model=m, scheduler="simple", steps=a.steps or 20, denoise=1.0)
    for k in range(a.count):
        g.add(f"n{k}", "RandomNoise", noise_seed=a.seed + k)
        g.add(f"k{k}", "SamplerCustomAdvanced", noise=[f"n{k}", 0], guider=["gd", 0], sampler=["sa", 0], sigmas=["sg", 0], latent_image=["c", 1])
        g.add(f"sp{k}", "LTXVSeparateAVLatent", av_latent=[f"k{k}", 0])
        g.add(f"d{k}", "VAEDecode", samples=[f"sp{k}", 0], vae=["v", 0])
        g.add(f"ad{k}", "VAEDecodeAudio", samples=[f"sp{k}", 1], vae=["av", 0])
        g.add(f"cv{k}", "CreateVideo", images=[f"d{k}", 0], audio=[f"ad{k}", 0], fps=24)
        g.add(f"s{k}", "SaveVideo", video=[f"cv{k}", 0], filename_prefix="25d/h3", format="mp4", codec="h264")
    if a.dry_run: return print(json.dumps(g, indent=1))
    o = c.run(g)
    for k, f in enumerate(names(a)): print(c.fetch(c.files(o, f"s{k}")[0], f))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    for name in ("video", "edit"):
        q = s.add_parser(name)
        q.add_argument("--prompt", default=""); q.add_argument("--prompt-file"); q.add_argument("--out", required=True)
        q.add_argument("--seed", type=int, default=42); q.add_argument("--steps", type=int); q.add_argument("--count", type=int, default=1)
        q.add_argument("--dry-run", action="store_true"); q.add_argument("--size", default="768x1376" if name == "video" else "1536x2752")
        if name == "edit": q.add_argument("--ref", action="append", default=[])
        else:
            q.add_argument("--first"); q.add_argument("--last"); q.add_argument("--guide", action="append", default=[], help="FRACTION_OR_FRAME=image")
            q.add_argument("--frames", type=int, default=124); q.add_argument("--sampler", default="res_multistep")
            q.add_argument("--lora", help="part of the file name of a speed-up LoRA, e.g. 4step"); q.add_argument("--lora-strength", type=float, default=1.0)
    a = p.parse_args(); globals()[a.cmd](a)
