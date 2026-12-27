---
name: illustration-to-game-character
description: Turn one illustration into a living 2.5D character for a game - visual novel, point and click, dating sim, dialogue portrait - in the spirit of Live2D but as an open glTF file. Redraws the picture as separate layers with the hidden parts painted in, rigs them with bones in Blender, and exports idle loops, gestures, blinking, gaze that follows the pointer, mouth shapes for speech, expressions and hair physics, with ready runtimes for the web (three.js, one offline .html) and Godot 4, and transparent frames for engines that only play pictures. The scenery is separate from the character. For any character, any engine and any agent that can run shell commands. Use when asked to make a game character, animated sprite, Live2D-style puppet or VTuber-like model from a picture, bring a portrait to life, or in Spanish "convierte esta ilustracion en un personaje de juego", "estilo live2d", "personaje para novela visual", "que parpadee y siga el cursor".
---

# Illustration -> game character

Everything here is plain files and shell commands. No step depends on a particular agent, and nothing in `tools/` knows about a particular character: the character is a folder of cut-out layers and one text file, `puppet.json`.

```
illustration -> clean master on green -> layers with the hidden parts painted in -> cut-outs, eyes, mouth
             -> puppet.json (bones, layers, clips, expressions) -> Blender -> name.glb + name.json
             -> check.py -> web demo (.html) / Godot 4 project / any engine that reads glTF
             -> scenery: painted background with depth + objects cut out, in its own file
```

**What this gives, and what it does not.** The character breathes, blinks, looks, talks, changes expression and plays gestures on demand, forever, without a video playing. It is seen from the front: the head turns about 10 degrees to each side. It cannot turn its back or walk across a 3D room; for that use `character-turntable-to-blender`. For a fixed cinematic shot use `illustration-to-25d-blender`.

**Clips and parameters are different things.** A clip is a gesture with a beginning and an end (a sip, a greeting) or a loop (breathing). Looking, blinking, talking and the expression are parameters that the game changes at any moment, on top of whatever clip is playing. That is what makes it a character and not an animation.

## 0. Check the computer

```
python3 tools/doctor.py
```

It lists the programs (Blender 5, ffmpeg, uv), the ComfyUI server and the models, with official links for what is missing. `COMFY_URL` selects another server. If `blender` is not a command here, as is usual on a Mac, it prints where Blender is: write that path, in quotes, wherever a command says `blender`. The tools find it by themselves, and `BLENDER=/path` chooses another. Tools that need numpy carry their own dependencies: run them directly or with `uv run -q --script`.

Try everything after the drawing stage with a fox drawn by code, without any AI model, in about 15 seconds:

```
uv run -q --script examples/starter.py /tmp/fox
blender -b --python-exit-code 1 --python tools/blender/puppet.py -- /tmp/fox/puppet.json --out /tmp/fox/export/fox --blend /tmp/fox/export/fox.blend
tools/check.py /tmp/fox/export/fox
python3 tools/web/page.py /tmp/fox/scene.json --puppet /tmp/fox/export/fox --out /tmp/fox/export/fox.html
```

`--python-exit-code 1` goes in every Blender command, before `--python`: without it Blender ends with 0 even if the script fails, and the error passes for a success.

If MiniMax H3 is not available, any picture editor that keeps the position of what it does not change can take its place, and so can a person with a drawing program: from stage 3 on you only need PNG files.

## 1. Project folder

```
<project>/ref/         original.png, master.png, one drawing on green per part
          prompts/     every prompt, one .txt each
          capas/       cut-outs, each with a JSON that keeps its box in the master
          scripts/     the commands: drawings, layers, puppet.json, export
          export/      name.glb, name.json, name.blend, name.html, godot/, scenery.glb
          borradores/  rejected variants
```

Below, `T` is the path to `tools/`. Run from the project folder and write the seeds down: the same prompt, seed and size give the same picture again.

## 2. The master drawing

One drawing of the character alone, complete, on flat green. Everything else is an edit of it.

```
python3 $T/h3.py edit --ref ref/original.png --prompt-file prompts/master.txt --out borradores/master.png --size 1792x2688 --count 3 --seed 11
```

- Look at the illustration first and write the item list: hair, eyes, each garment with how it closes, what each hand holds, which side everything is on. It goes in the prompt almost word for word.
- Leave room. If the head or an elbow is cut by the frame, shrink the picture on a larger green canvas and ask to complete it.
- Decide here what the player will see at the bottom. A character drawn to the knees needs a text box or a table over the cut edge, or a camera that stays above it.
- Choose the size from the screen: the face should have at least the pixels it will cover. 1792x2688 is right for a character as tall as a 1080p screen.

## 3. One drawing per part

Make a list of what will move, then ask for each part alone, **with what was hidden behind the others painted in**:

| Layer, back to front | Why it is separate |
|---|---|
| back hair | swings behind the body |
| body, without head hair or arms | breathes |
| head without hair, mouth or brows | turns; the eyes are behind its holes |
| eyes: white, iris, lid, lash | look and blink (stage 4) |
| mouth, brows, laughing eyes | expressions and speech (stage 4) |
| front hair and locks | swing in front of the face |
| each arm; forearm apart from upper arm if the elbow bends | gestures |
| props and companions, with their own head, tail... | their own life |

```
python3 $T/h3.py edit --ref ref/master.png --prompt-file prompts/back_hair.txt --out borradores/back_hair.png --size 1792x2688 --count 2 --seed 51
```

Four things that decide whether this works:

- **Say that it stays in place.** "Everything that remains stays exactly in the same position and size, pixel by pixel." H3 obeys, so layers fit without aligning anything.
- **Small parts: enlarge the area first.** Alone on a big canvas, a cat's head gets enlarged and centred. Cut the area with `zoom.py cut`, edit that, and give `key.py` or `patch.py` the box it printed (`--place`, `--canvas`). The face always goes this way: more resolution and exact position.
- **Ambiguous parts: show which one.** "The left arm" may come back with two sleeves. Draw a loose outline with `mask.py --keep`, use that as `<Picture 1>` and the master as `<Picture 2>` for the style.
- **Look at every result next to the master** (`sheet.py`), at full size where the parts meet.

Prompts for each kind of part: [references/prompts.md](references/prompts.md).

## 4. Cut-outs, eyes and mouth

```
$T/key.py   ref/back_hair.png capas/back_hair.png                         green out, clean edge, JSON with the box
$T/zoom.py  cut ref/face.png ref/face_zoom.png --box .28,.13,.75,.44 --size 1536x1536      -> prints the exact box
$T/eyes.py  --open ref/face_zoom.png --empty ref/no_iris.png --closed ref/closed.png --plain ref/plain.png \
            --out capas/eyes --place <box> --canvas 1792x2688 --names l,r --face ref/face_plain.png
$T/key.py   capas/eyes/face_green.png capas/face.png --holes capas/eyes/face_holes.png
$T/mouth.py ref/face_zoom.png capas/mouth.png --box .46,.70,.60,.76 --place <box> --canvas 1792x2688
$T/patch.py ref/plain.png ref/face_zoom.png capas/brow_l.png --box .10,.36,.42,.45 --biggest --place <box> --canvas 1792x2688
```

- **Eyes** need four edits of the enlarged face: as drawn, without irises, closed, and `plain` (without mouth and brows). `eyes.py` turns them into eyeball, complete iris, lid and lash for each eye, and writes the curves of the blend shape `blink`. It may also write `front_<name>`, the strands of hair that cross an eye: look at it, and if it is hair put it in `layers` after the lids and lashes, with the bone of the head and without `blink`. A speck of skin is a false alarm: leave it out.
- **The mouth** is one layer that changes shape, not one drawing per vowel. `mouth.py` measures the closed mouth of the drawing and builds a mesh with the blend shapes `mouth_open`, `mouth_smile`, `mouth_sad`, `mouth_wide` and `mouth_round`, which add up. At rest it is the line of the drawing. Do not ask the image model for a mouth per vowel: each one comes back with its own lips, teeth and shine, and jumping between them looks like another person's mouth.
- **Brows and laughing eyes** are patches: only what changes between two versions of the face. Give the lids and lashes of the open eye the bone of the open eyes, so that they leave with it.
- Front hair is easier to compute than to draw: `front.py` keeps the pixels of the whole drawing that are hair and not clothes.
- `mask.py --drop` erases leftovers from a cut-out: loose strands, the crown of the back hair if it peeks over the front one.
- Put all the commands in one script. Cutting everything again takes seconds, and you will do it several times.

## 5. puppet.json

Bones, layers from back to front, clips and runtime parameters, in pixels of the master. Read positions with `$T/grid.py ref/master.png borradores/grid.jpg --px`. Complete format with a small example: [references/puppet.md](references/puppet.md). It is comfortable to write it with a short Python script, as `examples/oficinista-gato/scripts/crear_puppet.py` does.

- **Depth.** `relief` turns flat layers into a shallow volume, and the same relief for everything on the head keeps the face together when it turns.
- **Loops** use `wave` with a whole number of cycles, so they always close. Give each part a different phase: chest first, then head, then hair.
- **Gestures** use `keys` and start and end at 0, so any clip can follow any other.
- A clip should hold a variant group or a mouth shape only if the gesture needs it. Otherwise it gets in the way of speech and expressions while it plays.
- The hair swings by springs at run time. The waves in the loop are only the wind.

```
blender -b --python-exit-code 1 --python $T/blender/puppet.py -- puppet.json --out export/name --blend export/name.blend
$T/check.py export/name
```

`check.py` must end in PASS: loops that close, gestures that start and end at rest, names that exist, sizes. Good numbers for one character: 2 MB, 30 layers, 55 bones, 9 000 triangles, 70 MB of video memory, or 18 MB with texture compression.

## 6. Look at it

```
python3 $T/web/page.py scripts/scene.json --puppet export/name --background export/scenery.glb --out export/name.html
python3 $T/web/shot.py export/name.html borradores/look.png "t=1&look=1,.6" "t=1&look=-1,-.8" "t=1&expr=smile" "t=1&shape=blink:.5"
python3 $T/web/shot.py export/name.html borradores/sip.png --clip sip --to 4.6 --every .5
python3 $T/sheet.py borradores/sip_*.png borradores/sip.jpg --cols 5
```

`shot.py` photographs exact moments with Chrome and prints the errors of the page. Check, and correct in `puppet.json`:

1. every expression and the mouth at several openings, close up (`shot.py ... "t=1&shape=mouth_open:.5,mouth_round:.8"`), and a sentence being said, picture by picture;
2. the head at its four extremes: nothing opens between face, hair and neck;
3. blink at .5 and 1: no white rim, no second lash line;
4. each gesture every half second: hands reach what they should (the cup reaches the lips), elbows do not break;
5. the page on a wide and on a tall screen (`--size 412x892`), with the text box: it must not cover the part that acts.

Then open the .html and use it: it follows the pointer, talks, and has a panel to try everything.

To show it to someone as a video, write what the player does in a short list and record it (1080p, 30 pictures per second, no sound):

```
python3 $T/web/film.py export/name.html scripts/film.json --out export/name.mp4 --gpu
```

The page runs on its own clock, so the video is smooth whatever the speed of the computer. Without `--gpu` it draws with the processor: slower, same result. Format of the list: at the top of `film.py`; example: `examples/oficinista-gato/scripts/video.json`.

## 7. Scenery

The scenery is another file. The character does not depend on it, and both can be changed on their own.

```
python3 $T/geometry.py ref/garden.png --out capas/garden --decimation 8 --edge 0
$T/scenery.py --mesh capas/garden.glb --card capas/bench.png=2.95 --out export/scenery.glb
```

Ask for the empty place, and separately for each object near the character (bench, table) alone on green in the same framing. The place becomes a mesh with real depth and the objects become cards at a distance in metres. A thin object such as a bench must be a card: its gaps come out broken in a depth mesh. So must a flower bed or a bush with an irregular outline, or it smears when the camera moves. What is green cannot be cut from green: ask for the place without the bush and keep the difference, `$T/patch.py ref/garden_far.png ref/garden.png capas/bush.png --box ... --grow 2 --feather 2`. Read the distance of a card from the mesh, at the point where the object touches the ground. Small camera moves (`"move": [0.09, 0.03]`) are enough to feel the depth.

## 8. Into the game

| Engine | How | Tested |
|---|---|---|
| Web | `tools/web/puppet.js` with three.js, or the .html as it is | yes, three.js 0.188 |
| Godot 4 | `$T/godot/project.py` makes a project; `puppet.gd` is the runtime | yes, 4.8 |
| Unity, Unreal, others with glTF | clips, bones and blend shapes are standard; port `puppet.js` (110 lines) for gaze, speech and springs | no |
| Ren'Py and others that play pictures or video | `$T/blender/frames.py` renders each clip with transparency | the frames, not the engine |
| Live2D, Spine | import the PNG layers and rig them there; their project files cannot be written from here | no |

What the game calls, in both runtimes: `look`, `expression`, `say`, `play`, `set variant`. API, `scene.json` and notes for each engine: [references/engines.md](references/engines.md).

If something looks wrong, go to [references/troubleshooting.md](references/troubleshooting.md): it lists what really happened, with its cause.

## Example

`examples/oficinista-gato/` is a complete character: an office worker with a cup of coffee and a cat on her lap. It has the prompts, the cut layers, the scripts and the dialogue. `scripts/dibujos.sh` and `scripts/capas.sh` show every command of stages 2 to 4 with its seeds and boxes (they need the drawings of the project, which are not included); the export builds without AI in five seconds:

```
bash examples/oficinista-gato/scripts/exportar.sh
```

## Rules for a good result

- Fix the drawing, not the rig. A bad edge or a missing piece never improves with more bones.
- Do not redesign the character by accident: compare every layer with the item list.
- Few bones that move well are better than many. Add one only when you see the need in a photograph.
- Small movements. Breathing is 4 pixels in a drawing of 2 700; the head sways less than one degree.
- Measure what can be measured (`check.py`) and look at what cannot (`shot.py`), at the size at which it will be played.
- Record prompts, seeds, chosen variants and failures in the project's own notes.
