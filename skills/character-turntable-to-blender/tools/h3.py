#!/usr/bin/env python3
"""MiniMax H3 through a local ComfyUI: full-body keyframe and 360-degree turntable.

  h3.py keyframe  --ref original.png --prompt-file key.txt --out ref/keyframe.png [--size 1536x2688] [--seed N]
  h3.py turntable --first ref/front.png [--last ref/front.png] [--guide 0.5=ref/back.png ...] \
                  --prompt-file spin.txt --out video/turntable.mp4 [--size 768x1344] [--frames 124] [--steps 20]
  h3.py turntable --mode r2v --ref a.png [--ref b.png] --prompt-file spin.txt --out video/turntable.mp4

Extra pictures in `keyframe` (--ref repeated) are <Picture 1>, <Picture 2>... in the prompt.
--dry-run prints the graph instead of running it.
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy as c


def size(s):
    w, h = map(int, s.lower().split("x"))
    if w % 32 or h % 32:
        raise SystemExit("H3 needs width and height in multiples of 32")
    return w, h


def text(a):
    return open(a.prompt_file, encoding="utf-8").read().strip() if a.prompt_file else a.prompt


def keyframe(a):
    w, h = size(a.size)
    g = c.Graph()
    g.add("u", "UNETLoader", unet_name=c.pick("UNETLoader", "unet_name", "minimax_h3_image"), weight_dtype="default")
    g.add("cl", "CLIPLoader", clip_name=c.pick("CLIPLoader", "clip_name", "qwen3vl_32b_minimax_h3"), type="minimax", device="default")
    g.add("v", "VAELoader", vae_name=c.pick("VAELoader", "vae_name", "minimax_h3_image_vae_fp16", "minimax_h3_image_vae"))
    cond = dict(clip=["cl", 0], vae=["v", 0], prompt=text(a), width=w, height=h)
    for i, r in enumerate(a.ref, 1):
        g.add(f"i{i}", "LoadImage", image=c.upload(r))
        cond[f"images.image_{i}"] = [f"i{i}", 0]
    g.add("c", "MiniMaxH3ImageConditioning", **cond)
    g.add("z", "ConditioningZeroOut", conditioning=["c", 0])
    for k in range(a.count):
        g.add(f"k{k}", "KSampler", model=["u", 0], positive=["c", 0], negative=["z", 0], latent_image=["c", 1], seed=a.seed + k,
              steps=a.steps or 6, cfg=1.0, sampler_name="euler", scheduler="simple", denoise=1.0)
        g.add(f"d{k}", "VAEDecode", samples=[f"k{k}", 0], vae=["v", 0])
        g.add(f"s{k}", "SaveImage", images=[f"d{k}", 0], filename_prefix="turntable/keyframe")
    if a.dry_run:
        return print(json.dumps(g, indent=1))
    o = c.run(g)
    root, ext = os.path.splitext(a.out)
    for k in range(a.count):
        print(c.fetch(c.files(o, f"s{k}")[0], a.out if a.count == 1 else f"{root}_{a.seed + k}{ext}"))


def turntable(a):
    w, h = size(a.size)
    n = a.frames + (5 - a.frames % 17) % 17          # H3 frame grid: 17k + 5
    g = c.Graph()
    kind = "ref2va" if a.mode == "r2v" else "fl2va"
    m = g.add("u", "UNETLoader", unet_name=c.pick("UNETLoader", "unet_name", "minimax_h3_" + kind), weight_dtype="default")
    if a.lora:
        m = g.add("l", "LoraLoaderModelOnly", model=m, lora_name=c.pick("LoraLoaderModelOnly", "lora_name", (a.lora.lower(), "h3", "ref2v" if a.mode == "r2v" else "fl2v"), (a.lora.lower(), "h3"), a.lora.lower()), strength_model=a.lora_strength)
    g.add("cl", "CLIPLoader", clip_name=c.pick("CLIPLoader", "clip_name", "qwen3vl_32b_minimax_h3"), type="minimax", device="default")
    g.add("v", "VAELoader", vae_name=c.pick("VAELoader", "vae_name", "minimax_h3_video_vae_int8", "minimax_h3_video_vae"))
    cond = dict(clip=["cl", 0], vae=["v", 0], prompt=text(a), width=w, height=h, length=n)
    if a.mode == "r2v":
        for i, r in enumerate(a.ref):
            g.add(f"r{i}", "LoadImage", image=c.upload(r))
            cond[f"ref_images.ref_image_{i}"] = [f"r{i}", 0]
        g.add("c", "MiniMaxH3ReferenceToVideo", ref_image_size="max", **cond)
    else:
        for k in ("first", "last"):
            if getattr(a, k):
                g.add(k, "LoadImage", image=c.upload(getattr(a, k), f"tt_{k}_" + os.path.basename(getattr(a, k))))
                cond[k + "_frame"] = [k, 0]
        g.add("c", "MiniMaxH3ImageToVideo", **cond)
    pos = ["c", 0]
    for i, s in enumerate(a.guide):
        at, path = s.split("=", 1)
        g.add(f"g{i}", "LoadImage", image=c.upload(path, f"tt_g{i}_" + os.path.basename(path)))
        g.add(f"gs{i}", "ImageScale", image=[f"g{i}", 0], upscale_method="lanczos", width=w, height=h, crop="center")
        idx = round(float(at) * (n - 1)) if float(at) <= 1 else int(at)
        pos = g.add(f"ag{i}", "MiniMaxH3AddGuide", positive=pos, latent=["c", 1], frame_idx=idx, vae=["v", 0], image=[f"gs{i}", 0])
    g.add("gd", "BasicGuider", model=m, conditioning=pos)
    g.add("sa", "KSamplerSelect", sampler_name=a.sampler)
    g.add("sg", "BasicScheduler", model=m, scheduler="simple", steps=a.steps or 20, denoise=1.0)
    g.add("n", "RandomNoise", noise_seed=a.seed)
    g.add("k", "SamplerCustomAdvanced", noise=["n", 0], guider=["gd", 0], sampler=["sa", 0], sigmas=["sg", 0], latent_image=["c", 1])
    g.add("d", "VAEDecode", samples=["k", 0], vae=["v", 0])
    g.add("cv", "CreateVideo", images=["d", 0], fps=24)
    g.add("s", "SaveVideo", video=["cv", 0], filename_prefix="turntable/spin", format="mp4", codec="h264")
    if a.dry_run:
        return print(json.dumps(g, indent=1))
    print(c.fetch(c.files(c.run(g), "s")[0], a.out))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    for name in ("keyframe", "turntable"):
        q = s.add_parser(name)
        q.add_argument("--ref", action="append", default=[])
        q.add_argument("--prompt", default="")
        q.add_argument("--prompt-file")
        q.add_argument("--out", required=True)
        q.add_argument("--seed", type=int, default=42)
        q.add_argument("--steps", type=int)
        q.add_argument("--dry-run", action="store_true")
        q.add_argument("--size", default="1536x2688" if name == "keyframe" else "768x1344")
        if name == "keyframe":
            q.add_argument("--count", type=int, default=1, help="variants with consecutive seeds")
        else:
            q.add_argument("--mode", choices=("flf", "r2v"), default="flf")
            q.add_argument("--first"); q.add_argument("--last")
            q.add_argument("--guide", action="append", default=[], help="FRACTION_OR_FRAME=image")
            q.add_argument("--frames", type=int, default=124)
            q.add_argument("--sampler", default="res_multistep")
            q.add_argument("--lora", help="part of the file name of a speed-up LoRA, e.g. 4step (then --steps 6 --sampler euler)"); q.add_argument("--lora-strength", type=float, default=1.0)
    a = p.parse_args()
    globals()[a.cmd](a)
