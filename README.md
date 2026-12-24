# 3D-Skills

Three agent skills that start from one picture of a character and end in Blender, or in a game. Any agent that can read a `SKILL.md` and run shell commands can use them.

| Skill | From | To |
|---|---|---|
| [`character-turntable-to-blender`](skills/character-turntable-to-blender/SKILL.md) | a character | a 360-degree turntable video, then a clean rigged 3D model with cloth and hair physics |
| [`illustration-to-25d-blender`](skills/illustration-to-25d-blender/SKILL.md) | an illustration | an animated shot as a video, then the same shot rebuilt in Blender in 2.5D |
| [`illustration-to-game-character`](skills/illustration-to-game-character/SKILL.md) | an illustration | a living character for visual novels and point and click games: it breathes, blinks, looks at the pointer, talks and changes expression. glTF, with runtimes for the web and Godot 4 |

**Which one?** If the character must walk around or turn its back, the first. If you want a fixed cinematic shot, the second. If it must react to the player, seen from the front, the third.

### character-turntable-to-blender

The generated video on grey, the Blender model on blue.

![Four views of a character: the generated video next to the Blender model](docs/character-turntable-to-blender.jpg)

### illustration-to-25d-blender

In each pair, the generated video and the Blender scene that follows it.

![Four moments of a winged character flying to the camera, video next to Blender](docs/illustration-to-25d-blender.jpg)

### illustration-to-game-character

The web demo that the skill exports: one `.html` file that works offline.

![Four moments of the demo: dialogue, a laugh, a sip of coffee and petting the cat](docs/illustration-to-game-character.jpg)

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

## License

MIT for the code and the text. The characters in `examples/` and `docs/` are there to reproduce the examples and are not covered by it.
