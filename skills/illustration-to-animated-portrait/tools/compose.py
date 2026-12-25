#!/usr/bin/env python3
"""New music for a portrait, with ACE Music v1 Flash in a local ComfyUI (0.50 or newer). ACE Music: https://acemusic.ai

  compose.py --caption-file prompts/music.txt --out musica/song.flac --seconds 40 [--bpm 84] [--lyrics-file prompts/lyrics.txt] [--seed 7] [--count 2]

caption  = how it sounds, not what it says: genre, mood, beats per minute, key, instruments, how it begins and ends.        lyrics = the words, with [Verse] and [Chorus] on
their own lines; without lyrics the piece is instrumental. Together, at most 4096 characters.
--seconds is a ceiling, up to 600: the piece can end earlier, so make the music first and fit the portrait to it. --bpm fixes the tempo in the plan that the model writes before playing.
Next to every take, name_ace.json keeps the seed, the plan, the score (ABC) and the real length. --plan file.yaml and --abc file.abc play a plan or a score edited by hand.

Licence of the model: ACE Music v1 Flash Community License, https://huggingface.co/ACE-Music/ACE-Music-V1-Flash/blob/main/LICENSE . Commercial use is allowed; above USD 500,000 a year you must tell
the licensor, and offering music generation as a service to others needs another licence. Whoever publishes a tool that uses it must show the link to ACE Music; the videos need no link."""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comfy as c
p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); A = p.add_argument
A("--caption", default=""); A("--caption-file"); A("--lyrics", default=""); A("--lyrics-file"); A("--out", required=True); A("--seconds", type=float, default=40); A("--bpm", type=float); A("--seed", type=int, default=7); A("--count", type=int, default=1); A("--steps", type=int, default=15); A("--plan"); A("--abc"); A("--dry-run", action="store_true"); a = p.parse_args()
read = lambda f: open(f, encoding="utf-8").read().strip(); caption = read(a.caption_file) if a.caption_file else a.caption; lyrics = read(a.lyrics_file) if a.lyrics_file else a.lyrics
if not caption: raise SystemExit("the caption is empty: say how the music sounds")
if len(caption) + len(lyrics) > 4096: raise SystemExit(f"caption and lyrics have {len(caption) + len(lyrics)} characters; the limit is 4096")
root, ext = os.path.splitext(a.out); names = [a.out] if a.count == 1 else [f"{root}_{a.seed + k}{ext}" for k in range(a.count)]; ext = ext.lstrip(".").lower() or "flac"
if ext not in ("flac", "mp3", "opus"): raise SystemExit("write .flac, .mp3 or .opus")


def score(seed, plan):
    """The model writes a plan (tempo, key, metre) and a score."""
    g = c.Graph(); g.add("m", "CheckpointLoaderSimple", ckpt_name=c.pick("CheckpointLoaderSimple", "ckpt_name", "ace_music_v1_flash")); mode = {"plan_mode": "use supplied plan", "plan_mode.plan": plan} if plan else {"plan_mode": "generate"}
    g.add("s", "AceMusicFlashGenerateABC", clip=["m", 1], caption=caption, lyrics=lyrics, duration=a.seconds, seed=seed, max_abc_tokens=8192, **mode); g.add("abc", "PreviewAny", source=["s", 0]); g.add("plan", "PreviewAny", source=["s", 1])
    if a.dry_run: print(json.dumps(g, indent=1)); sys.exit()
    o = c.run(g); return o["abc"]["text"][0], o["plan"]["text"][0]


def play(seed, plan, abc, out):
    g = c.Graph(); g.add("m", "CheckpointLoaderSimple", ckpt_name=c.pick("CheckpointLoaderSimple", "ckpt_name", "ace_music_v1_flash"))
    g.add("t", "TextEncodeAceMusicFlash", clip=["m", 1], caption=caption, lyrics=lyrics, duration=a.seconds, seed=seed, use_abc=False, abc=abc, **{"plan_mode": "use supplied plan", "plan_mode.plan": plan}); g.add("e", "EmptyAceMusicFlashLatentAudio", seconds=["t", 1], batch_size=1); g.add("z", "ConditioningZeroOut", conditioning=["t", 0])
    g.add("k", "KSampler", model=["m", 0], positive=["t", 0], negative=["z", 0], latent_image=["e", 0], seed=seed, steps=a.steps, cfg=1.0, sampler_name="ab3", scheduler="simple", denoise=1.0); g.add("d", "VAEDecodeAudio", samples=["k", 0], vae=["m", 2])
    g.add("o", "SaveAudioAdvanced", audio=["d", 0], filename_prefix="animated-portrait/music", format=ext, **({"format.quality": "V0" if ext == "mp3" else "192k"} if ext != "flac" else {})); g.add("sec", "PreviewAny", source=["t", 1]); o = c.run(g); c.fetch(c.files(o, "o")[0], out); return float(o["sec"]["text"][0])


for k, out in enumerate(names):
    seed = a.seed + k; plan = read(a.plan) if a.plan else ""; abc = read(a.abc) if a.abc else ""
    if not abc or not plan:
        abc2, plan2 = score(seed, plan); plan = plan or plan2
        if a.bpm and not a.plan:                                         # the same plan with the tempo asked for, and the score written again for it
            fixed, n = re.subn(r"(?mi)^(\s*(?:bpm|tempo)\s*:\s*).*$", lambda m: f"{m.group(1)}{a.bpm:g}", plan); plan = fixed if n else f"bpm: {a.bpm:g}\n{plan}"
            if plan != plan2: abc2, _ = score(seed, plan)
        abc = abc or abc2
    secs = play(seed, plan, abc, out); json.dump({"seed": seed, "seconds": secs, "caption": caption, "lyrics": lyrics, "plan": plan, "abc": abc, "model": "ACE Music v1 Flash"}, open(os.path.splitext(out)[0] + "_ace.json", "w"), indent=1, ensure_ascii=False); print(f"{out}  {secs:.1f} s of at most {a.seconds:g}\n" + "\n".join("    " + q for q in plan.strip().splitlines()[:12]))
