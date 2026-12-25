# 3D-Skills

Four agent skills that start from one picture of a character and end in Blender, in a video or in a game. Any agent that can read a `SKILL.md` and run shell commands can use them.

| Skill | From | To |
|---|---|---|
| [`character-turntable-to-blender`](skills/character-turntable-to-blender/SKILL.md) | a character | a 360-degree turntable video, then a clean rigged 3D model with cloth and hair physics |
| [`illustration-to-25d-blender`](skills/illustration-to-25d-blender/SKILL.md) | an illustration | an animated shot as a video, then the same shot rebuilt in Blender in 2.5D: drawings for the character, code for the things, the light and the sound |
| [`illustration-to-game-character`](skills/illustration-to-game-character/SKILL.md) | an illustration | a living character for visual novels and point and click games: it breathes, blinks, looks at the pointer, talks and changes expression. glTF, with runtimes for the web and Godot 4 |
| [`illustration-to-animated-portrait`](skills/illustration-to-animated-portrait/SKILL.md) | an illustration or a character | an animated portrait that loops without a seam or follows a song: breath, blinks, wind, and the elements of the picture that you approve in a plan. Video, GIF and `.blend` |

**Which one?** If the character must walk around or turn its back, the first. If you want a fixed cinematic shot, the second. If it must react to the player, seen from the front, the third. If the picture should stay as it is and come alive, with or without music, the fourth.

### character-turntable-to-blender

The generated video on grey, the Blender model on blue.

![Four views of a character: the generated video next to the Blender model](docs/character-turntable-to-blender.jpg)

### illustration-to-25d-blender

In each pair, the generated video and the Blender scene that follows it.

![Four moments of a winged character flying to the camera, video next to Blender](docs/illustration-to-25d-blender.jpg)

A place without a character works too. Here the lantern, its light, the neon, the steam and the rain are Blender code, moved by what was measured in the generated video. The creaks, the rain and the buzz are code as well.

![Six moments of a ramen stall at night, the generated video above and the Blender scene below](docs/illustration-to-25d-blender-set.jpg)

### illustration-to-game-character

The web demo that the skill exports: one `.html` file that works offline.

![Four moments of the demo: dialogue, a laugh, a sip of coffee and petting the cat](docs/illustration-to-game-character.jpg)

### illustration-to-animated-portrait

The plan that you approve, with every element numbered, and three moments of the loop.

![The numbered plan next to three moments of the portrait: breathing in, a blink and a look aside](docs/illustration-to-animated-portrait.jpg)

Rain, a candle, wind or a bell can sound under it, made by code and closed with the loop. New songs are made with [ACE Music](https://acemusic.ai) v1 Flash. Your own music works too, and so does silence.

## Install

```bash
git clone https://github.com/quinteroac/3D-Skills ~/.agents/3D-Skills
mkdir -p ~/.claude/skills
ln -s ~/.agents/3D-Skills/skills/* ~/.claude/skills/
```

The links are for Claude Code. Other agents can read the `SKILL.md` files from the clone directly.

## Requirements

- [Blender](https://www.blender.org/download/) 5, `ffmpeg`, Python 3.10 or newer and [`uv`](https://docs.astral.sh/uv/). The tools that need Python packages fetch them through `uv`.
- For the AI stages, [ComfyUI](https://github.com/comfyanonymous/ComfyUI) with MiniMax H3. `COMFY_URL` selects another server. Another image editor or video model can take its place; each skill says from which stage it is no longer needed.
- Only for new songs in the animated portrait, [ACE Music v1 Flash](https://huggingface.co/Comfy-Org/ACE-Music-V1-Flash) in ComfyUI, 6.9 GB. It has its own licence.
- Google Chrome to photograph and film the web demo, and Godot 4 only if you want that project.

Each skill checks the computer and gives the links for whatever is missing:

```bash
python3 skills/illustration-to-game-character/tools/doctor.py
```

Made and tested on Linux with an NVIDIA RTX 5060 Ti of 16 GB.

## Use

Make a folder with the picture in `ref/original.png` and ask your agent:

> Follow `skills/illustration-to-game-character/SKILL.md` with `projects/my-character`. Her gestures are a wave and a sip of tea, and the game is a visual novel in Godot.

## What is inside each skill

| Path | Purpose |
|---|---|
| `SKILL.md` | the workflow, stage by stage |
| `references/` | file formats, prompts, engines, and a table of symptoms, causes and fixes |
| `tools/` | command line tools; none of them knows about a particular character |
| `examples/starter.py` | a small character or scene drawn by code: checks the computer in seconds, without any AI model |
| `examples/<name>/` | a finished example with its prompts, drawings and scripts (names and comments in Spanish) |

### Tools that several skills share

Each skill works on its own, so it has its own copy of tools such as `key.py` or `eyes.py`. After editing one, take the change to the other skills:

```bash
python3 sync_tools.py            # says which copies differ
python3 sync_tools.py --write    # copies the one you edited over the others
```

## Thanks

The way to build things, light and sound with code, and to look and listen to the result with tools, was learnt from [nano-code2video](https://github.com/NVlabs/nanolize/tree/main/nano-code2video) by NVIDIA (Apache 2.0). The code here was written for these skills.

## License

MIT for the code and the text. The characters and the song in `examples/` and `docs/` are there to reproduce the examples and are not covered by it.
