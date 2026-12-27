---
name: illustration-to-animated-portrait
description: Turn one illustration, or a reference of a character, into an animated portrait - a video that loops without a seam, or one that follows a song - by rebuilding the picture in Blender as layers with depth. The character breathes, blinks and looks around, hair and cloth move in the wind, and elements of the picture come alive - candles, steam, water, neon, snow, petals, animals, plants. The agent first shows the user a numbered plan of what will move and waits for approval. Music is optional - the user's own song, or a new one made with ACE Music v1 Flash. For any agent that can run shell commands. Use when asked for an animated or living portrait, a live wallpaper, a cinemagraph, a looping picture, a visualizer or a lo-fi style video from a drawing, or in Spanish "retrato animado", "dale vida a esta ilustracion", "que respire y parpadee", "imagen animada con musica", "fondo animado en bucle".
---

# Illustration -> animated portrait

Everything here is plain files and shell commands. No step depends on a particular agent, and nothing in `tools/` knows about a particular character: a portrait is a folder of cut-out layers and one text file, `portrait.json`.

```
illustration or character -> plan with numbered elements -> THE USER APPROVES IT
             -> layers with the hidden parts painted in -> cut-outs
             -> music: none / the user's song / a new one -> beats, bars, sections
             -> portrait.json -> Blender -> look, correct -> video (.mp4, .gif, .webm) + editable .blend
```

**What this gives.** A portrait that stays the drawing it was. At rest the scene matches the picture; then it breathes, blinks and the air moves. The camera slides a few pixels and the background moves behind the character, because it really is behind.

**What it does not.** It is seen from the front, and the head turns a few degrees at most. A character that flies or walks to the camera is `illustration-to-25d-blender`; one that answers to the player is `illustration-to-game-character`; one that turns its back is `character-turntable-to-blender`. It is made for drawings and characters, not for photographs of real people.

## 0. Check the computer

```
python3 tools/doctor.py
```

It lists the programs (Blender 5, ffmpeg, uv), the ComfyUI server and the models, with official links for what is missing. If `blender` is not a command here, as is usual on a Mac, it prints where Blender is: write that path, in quotes, wherever a command says `blender`. The tools find it by themselves, and `BLENDER=/path` chooses another. Tools that need numpy carry their own dependencies: run them directly or with `uv run -q --script`.

Try everything but the drawings with a fox made by code, in about a minute and without any AI model:

```
uv run -q --script examples/starter.py /tmp/fox
blender -b --factory-startup --python-exit-code 1 --python tools/blender/portrait.py -- /tmp/fox/portrait.json --out /tmp/fox/renders/fox.blend
python3 tools/render.py /tmp/fox/renders/fox.blend --out /tmp/fox/renders/fox.mp4 --draft
tools/check.py /tmp/fox/renders/fox.mp4 --plan /tmp/fox/plan.json
```

`--python-exit-code 1` goes in every Blender command, before `--python`: without it Blender ends with 0 even if the script fails, and the error passes for a success.

The same fox with a song: `tools/music.py listen /tmp/fox/song.wav --out /tmp/fox/song`, and then the same commands with `portrait_music.json`.

## 1. Project folder

```
<project>/ref/         original.png, the drawings on green, one per part
          prompts/     every prompt, one .txt each, also that of the music
          capas/       cut-outs, each with a JSON that keeps its box in the drawing
          musica/      the song and what music.py heard in it
          plan.json    what will move, plan.jpg and plan.md for the user
          portrait.json
          renders/     name.blend, name.json, name.mp4
          borradores/  rejected variants and looks
```

Below, `T` is the path to `tools/`. Run from the project folder and write the seeds down.

**A finished illustration** is used as it is. **A reference of a character** (a sheet, a sketch, another skill's character) becomes a portrait first: see "The portrait itself" in [references/prompts.md](references/prompts.md).

## 2. The plan, and the approval

Do this before drawing or animating anything. Look at the picture at full size and ask of every part: could this move? What would it do if the picture were a window?

- **Always:** breathing (chest, shoulders, clothes, whatever the hands hold) and blinking. They are the main thing. They must be noticed.
- **Usually:** hair and loose cloth in the air, small looks.
- **The head stays almost still.** It follows the breath by a few pixels. Propose more only if the user asks for it or the music calls for it.
- **The elements of this picture**, each with its own technique:

| In the picture | How it moves | In `portrait.json` |
|---|---|---|
| tail, ears, earrings, ribbon, a pet | bones, twitches, springs | `tracks`, `springs` |
| skirt, curtain, plants, flags | a wave from the fixed end to the loose one | `wind` |
| petals, leaves, snow, rain, dust, sparks, stars, hearts, any small PNG | particles | `particles` |
| candle, lamp, fire, neon, moon, jewel, window | flame, halo, light on the character, a passing gleam | `flame`, `glow`, `light`, `brightness`, `shine` |
| cup, incense, breath in the cold | rising steam | `steam` |
| water, reflections, heat, a drawn flame | the picture itself ondulates | `ripple` |
| clouds, a landscape behind a window | the layer passes by | `scroll` |
| something that must be drawn in several positions | drawings that take turns | `flipbook` |

Write `plan.json` in the user's language: one row per element with what it does, how strongly, and what changes with music; the length, the format and the music; and what is hidden in the drawing and has to be invented. For new music, describe the piece there. Then:

```
$T/grid.py ref/original.png borradores/grid.jpg          read the boxes here
$T/plan.py plan.json --out plan
```

**Show the user `plan.jpg` and the table of `plan.md`, and wait.** They can remove rows, add them or change them. Do not go on until they say yes; write what they said in `"approved"`. If they change something later, change the plan too: `check.py` uses it at the end.

## 3. Layers

Only what the plan moves needs a layer. A portrait that breathes, blinks and has moving hair needs about ten: background, back hair, body, face, the eyes, front hair, and one for each element.

```
python3 $T/h3.py edit --ref ref/original.png --prompt-file prompts/master.txt --out ref/master.png --size 1792x2688 --count 2 --seed 11
$T/key.py  ref/back_hair.png capas/back_hair.png
$T/zoom.py cut ref/face.png ref/face_zoom.png --box .28,.13,.75,.44 --size 1536x1536
$T/eyes.py --open ref/face_zoom.png --empty ref/no_iris.png --closed ref/closed.png --plain ref/plain.png --out capas/eyes --place <box> --canvas 1792x2688 --names l,r --face ref/face_plain.png
```

- Each part is drawn alone on green, in its place, **with what was hidden behind the others painted in**. Prompts: [references/prompts.md](references/prompts.md).
- The background is drawn without the character and without the elements that move: paint what is behind them.
- `geometry.py` gives the background a depth map, optional: the ground comes near and the sky goes far when the camera slides.
- Small parts are drawn enlarged, with `zoom.py cut`. The eyes always.
- `mouth.py`, if the mouth has to open or smile. `front.py`, `patch.py` and `mask.py` cut the difficult pieces; each explains itself with `--help`.
- A character already made with `illustration-to-game-character` brings its layers, bones, hair physics and blinks: `"puppet": "puppet.json"`. Then you only add the background and the elements.

Look at every cut-out over grey before going on. If the picture has snow, rain or steam painted over the character, draw it clean first, and keep the original pixels wherever there was nothing to remove.

## 4. Music, if there is any

```
$T/music.py listen musica/song.mp3 --out musica/song                                                  the user's song
python3 $T/compose.py --caption-file prompts/music.txt --seconds 60 --bpm 84 --out musica/song.mp3    a new one, with ACE Music
$T/music.py loop musica/song.mp3 musica/loop.wav --bars 8                                             a piece that repeats
```

Do it before animating: a new song may end earlier than asked, and the portrait takes its length from the music. Look at the picture that `listen` writes: the white lines must fall on the strong beats. If not, `--bpm` and `--first-bar` correct it. What each signal is and how much to use: [references/music.md](references/music.md).

### The sound of the place

With or without music, a portrait can sound: rain on the window, the candle, a cat bell, wind. `sound.py` makes it with code, without recordings, and it closes with the loop. Write it in `portrait.json`, and `render.py` does the rest:

```json
"sound": {"space": "room", "loudness": -24, "sounds": [
  {"sound": "rain", "on": "window"}, {"sound": "fire", "level": -5, "pan": -0.4},
  {"sound": "cloth", "level": -9, "at": "breaths"}, {"sound": "bell", "size": 0.3, "level": -12, "at": [7.4]}]}
```

`$T/sound.py list` says everything there is, and [references/sound.md](references/sound.md) how to write it. Put it in the plan, as one more setting, so that the user approves it too.

## 5. portrait.json

Copy `examples/starter.py`'s output or `examples/cafe-y-gato/scripts/crear_retrato.py` and replace the numbers. Everything that can be written, with values that worked: [references/portrait.md](references/portrait.md). Read positions with `$T/grid.py ref/original.png borradores/grid.jpg --px`.

```
blender -b --factory-startup --python-exit-code 1 --python $T/blender/portrait.py -- portrait.json --out renders/name.blend
```

Seconds. Every loop closes by itself: periods are written in seconds and adjusted so that a whole number fits.

## 6. Look and correct

```
blender -b --factory-startup --python-exit-code 1 --python $T/blender/portrait.py -- portrait.json --bare borradores/bare.png
python3 $T/render.py renders/name.blend --out borradores/look.jpg --at 0,1.7,2.6,6        breathe out, breathe in, a blink...
python3 $T/render.py renders/name.blend --out borradores/draft.mp4 --draft
$T/check.py borradores/draft.mp4 --scene renders/name.json --plan plan.json --bare borradores/bare.png --reference ref/original.png
```

`portrait.py` prints when the blinks happen. In this order:

1. **At rest it is the drawing.** `bare.png` next to the original: same face, no gaps, no edges.
2. **Breath.** Compare second 0 with the middle of the first breath. Shoulders and chest rise, what the hands hold goes with them, the head hardly does. If you have to look for it, it is too little; if the character seems to jump, too much.
3. **Blink**, frame by frame: `sheet.py draft.mp4 blink.jpg --every 1 --from 36 --to 46`. No white under the lid, no second lash.
4. **Every row of the plan** in its place: steam from the cup, light on the side of the candle, the tail joined to the body.
5. **Nothing crosses the face** by accident: a petal on a cheek looks like a stain. Give the particles another area, or put them behind.
6. **With music**, watch the draft with sound. The movement belongs to the beat, but the breath still rules.

## 7. Render and deliver

```
python3 $T/render.py renders/name.blend --out renders/name.mp4 --height 1920 --gif
$T/check.py renders/name.mp4 --plan plan.json
```

`check.py` reads `name.json` next to the video; for a video with another name, `--scene renders/name.json`. Other shapes and lengths from the same scene: `--frame 1080x1920` (vertical, over a blurred copy, or `--fill crop`), `--repeat 5` (the loop five times), `--webm`, `--from 10 --to 25`. Give the user the video, the `.blend` and what was invented. A loaded ComfyUI model takes the memory that Blender needs: `render.py` asks ComfyUI to let it go when it is idle, looks at every frame and renders the blank ones again. With `--keep DIR`, a render that stops half way goes on where it was.

## Done when

- [ ] The user approved the plan, and every row of it moves.
- [ ] `check.py` ends in PASS.
- [ ] Watched twice in a row, nobody can tell where the loop begins.
- [ ] Breath and blinks are noticed first; the head does not nod.
- [ ] With music: sound and picture last the same, and the song begins and ends as it should.
- [ ] With sound: nothing calls more attention than the picture, and the loop has no click.
- [ ] The user knows what was invented, and that the music is generated if it is.

Problems and their fixes: [references/troubleshooting.md](references/troubleshooting.md).

## Example

`examples/cafe-y-gato/`: an office worker with a coffee and a cat, on a park bench. Its `plan.json` shows how a plan is written; `"approved"` is empty there because nobody had to approve an example. Her layers and bones come from the example of `illustration-to-game-character`, at 60 %; the plan, the steam, the petals, the wind and the light are of this skill, and the song was made with ACE Music. It builds without AI:

```
bash examples/cafe-y-gato/scripts/render.sh /tmp/cafe
```
