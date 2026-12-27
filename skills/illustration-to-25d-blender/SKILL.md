---
name: illustration-to-25d-blender
description: Turn one illustration into an animated shot twice - first as a video with MiniMax H3 (keyframes, motion, sound), then rebuilt in Blender in 2.5D with that video as the motion reference. Covers clean plates, cut-out layers with the hidden parts painted in, real geometry of the painted background, bones for wings and limbs, drawings that follow the video point by point, objects, lamps, steam and rain made by code that swing and flicker as measured in the video, sound effects and ambiences made by code, joining shots into a film, comparison with the video and final renders. For any character and any agent that can run shell commands. Use when asked to animate an illustration, make a character fly, jump or walk to the camera, build a 2.5D, parallax or motion-comic scene in Blender, recreate a generated video in Blender, or in Spanish "anima esta ilustracion", "video con minimax h3", "replicalo en blender en 2.5D", "que vuele hacia la camara", "ponle efectos de sonido", "une los planos".
---

# Illustration -> H3 video -> the same shot in Blender, in 2.5D

Everything here is plain files and shell commands. No step depends on a particular agent, and nothing in `tools/` knows about a particular character: the character lives in one Python script that you write.

```
illustration -> keyframes -> H3 video -> measurements (head path, beats, poses)
             -> empty background plate -> real geometry
             -> poses on green -> cut-outs -> body / hair / face layers, wings, props
             -> motion of every point of the body, from the video
             -> swing, lights, steam and camera, from the video -> lanterns, neons, rain... made by code
             -> scene script -> compare with the video, frame by frame
             -> sound made by code, on the frames of the picture -> render -> several shots, one film
```

**What 2.5D means here.** Every drawing becomes a relief mesh placed at a real distance from a real camera, in a hall whose geometry was measured from the painting. Seen from the start it is the illustration. When the character moves towards the lens, perspective, occlusion, focus, reflections and motion blur come out of the 3D scene instead of being painted.

**What the video is for.** It decides the motion: where the head is, when the wings beat, which poses the character goes through. Its frames are too small and too soft to use as textures, so the art is drawn again at full size with the picture-edit model.

## 0. Check the computer

```
python3 tools/doctor.py
```

It lists the programs (Blender 5, ffmpeg, uv), the ComfyUI server and the models that each stage needs, with official download links for whatever is missing. `COMFY_URL` selects another server. If `blender` is not a command here, as is usual on a Mac, it prints where Blender is: write that path, in quotes, wherever a command says `blender`. The tools find it by themselves, and `BLENDER=/path` chooses another. The `.py` tools that need numpy carry their own dependencies: run them directly or with `uv run -q --script`.

Check the Blender side with a scene that needs no AI model and builds in seconds:

```
blender -b --factory-startup --python-exit-code 1 --python examples/starter.py -- /tmp/starter
tools/sound.py make /tmp/starter/sound.json --out /tmp/starter/sound.wav
python3 tools/render.py /tmp/starter/starter.blend /tmp/starter/starter.mp4 1 60 360x646 --jobs 2 --audio /tmp/starter/sound.wav --samples 8
```

`--python-exit-code 1` goes in every Blender command, before `--python`: without it Blender ends with 0 even if the script fails, and the error passes for a success.

If MiniMax H3 is not available, any image-to-video model and any image editor can take its place. From stage 3 on you only need an mp4 and pictures.

## 1. Project folder

```
<project>/ref/         original.png, keyframes, fondo.png (empty plate), *_verde.png (drawings on green)
          prompts/     every prompt, one .txt each
          video/       h3.mp4
          analisis/    contact sheets, head path, senales.json and golpes.json, comparisons
          capas/       cut-outs with their JSON boxes, background geometry
          scripts/     escena.py (the whole scene), poses.json (which drawing belongs to which frame), medir.json, sonido.json
          renders/     final videos and stills
          borradores/  rejected variants
```

Below, `T` is the path to `tools/`, and the numbers and names are those of the example. Run from the project folder. Keep the seeds: every picture can then be made again.

## 2. The video

Look at the illustration and write down every visible item of the character: hair, horns, clothes, closures, colours, which side each thing is on. That list goes into every prompt, almost word for word. It is what keeps the costume from changing.

```
python3 $T/h3.py edit --ref ref/original.png --prompt-file prompts/key_final.txt --out borradores/key_final.png --size 1536x2752 --count 3 --seed 11
python3 $T/h3.py edit --ref ref/original.png --prompt-file prompts/key_vuelo.txt --out borradores/key_vuelo.png --size 1536x2752 --count 3 --seed 21
python3 $T/h3.py video --first ref/original.png --last ref/key_final.png --guide 0.67=ref/key_vuelo.png --prompt-file prompts/video.txt \
        --size 768x1376 --frames 124 --lora flashgen --steps 6 --sampler euler --seed 12 --out video/h3.mp4
python3 $T/sheet.py video/h3.mp4 analisis/h3.jpg --every 8 --cols 8
```

- Try the motion first at `--size 480x864`: minutes instead of tens of minutes, and prompt problems show the same.
- **First + last + one guide frame.** With only the first frame the costume drifts as the character comes closer. Draw the end pose and one middle pose as keyframes, check them against the item list, and pin them.
- A guide frame can make the motion stop around it. Move it to where the speed is already right (`0.6-0.7` for an approach), or make the last frame a tighter crop.
- Without a speed-up LoRA drop `--lora` and `--sampler` and use `--steps 20`.

Prompt structure and complete examples: [references/prompts.md](references/prompts.md).

Accept the video only if the contact sheet shows one continuous shot, the same costume from start to end, the expression that was asked for and no pop between frames. This is the reference for everything that follows, so repeat it now and not later.

## 3. Measure the video

```
python3 $T/sheet.py video/h3.mp4 analisis/golpe.jpg --every 3 --from 30 --to 60 --cols 5 --width 400
$T/grid.py ref/original.png analisis/rejilla.jpg
$T/pins.py video/h3.mp4 --at 82 --a .461,.364 --b .607,.382 --out analisis/ojos.json
```

- `pins.py` follows two points of the face (the eyes) and returns, for every frame, the position, size and tilt of the head. **Size gives distance**, and that drives the whole flight. Open the picture it writes and check the crosses.
- `signals.py` measures what is **not** the character: lamps that flicker, things that hang and swing, steam, and the camera. `sound.py hear` finds when things sound. Both give numbers that the scene and the sound use as they are:

  ```
  $T/signals.py video/h3.mp4 scripts/medir.json --out analisis/senales.json
  $T/sound.py hear video/h3.mp4 --out analisis/golpes.json
  ```
- `track.py` follows whole regions (wings, body) with SAM 3 when boxes are more useful than points.
- From the sheets, write the beats in a table: frame, angle of each limb, how much it points to the camera, how much it is turned edge-on. Ten to twenty rows are enough.
- **Choose the poses.** One drawing for the start, one for the end, and one **every 10-14 frames while the pose changes** (hair, skirt and arms count, not only the silhouette). While the character only comes closer one drawing is enough. Too few drawings is what makes the change from one to the next look like a cut: three were not enough for the example, seven are.

## 4. Draw the layers

Background without the character, then every pose alone on green, then its parts:

```
python3 $T/h3.py edit --ref ref/original.png --prompt-file prompts/plate_fondo.txt --out ref/fondo_h3.png --size 1536x2752
$T/tint.py ref/original.png ref/fondo_h3.png ref/fondo.png
python3 $T/h3.py edit --ref ref/original.png --prompt-file prompts/pose_a.txt --out ref/pose_a_verde.png --size 1536x2752
python3 $T/h3.py edit --ref ref/key_vuelo.png --prompt-file prompts/pose_b.txt --out ref/pose_b_verde.png --size 1536x2752
python3 $T/h3.py edit --ref ref/pose_b_verde.png --prompt-file prompts/b_cuerpo.txt --out ref/b_cuerpo_verde.png --size 1536x2752
python3 $T/h3.py edit --ref ref/pose_b_verde.png --prompt-file prompts/b_pelo.txt --out ref/b_pelo_verde.png --size 1536x2752

$T/key.py ref/pose_a_verde.png capas/pose_a.png
$T/key.py ref/pose_b_verde.png capas/pose_b.png
$T/key.py ref/b_cuerpo_verde.png capas/b_cuerpo.png --like capas/pose_b.json
$T/key.py ref/b_pelo_verde.png capas/b_pelo.png --like capas/pose_b.json
$T/front.py capas/pose_b.png capas/b_pelo.png capas/b_cuerpo.png capas/b_frente.png
```

- Editing a drawing on green keeps every remaining pixel in place, so body, hair and expression layers fit each other exactly. That is why the parts come from edits of the **same** pose and not from new drawings.
- **Only the pose that is seen large and for long needs layers** (here the last one, in the close-up): `pelo` (whole head and hair, behind), `cuerpo` (costume without head), `frente` (face and the strands that fall over the clothes). Hair can then swing over a body that is complete underneath. The other poses stay as one cut-out.
- The poses in between only exist in the video. For each one cut its frame, have it redrawn on green in exactly the same position with a good drawing as `<Picture 2>`, cut it out, and give it the light of the frame:

  ```
  ffmpeg -i video/h3.mp4 -vf "select='eq(n,34)',crop=500:896:140:215,scale=1536:2752:flags=lanczos" -frames:v 1 ref/pose_34_cuadro.png
  python3 $T/h3.py edit --ref ref/pose_34_cuadro.png --ref ref/pose_b_verde.png --prompt-file prompts/pose_34.txt --out ref/pose_34_verde.png --size 1536x2752
  $T/key.py ref/pose_34_verde.png capas/pose_34.png
  $T/relight.py ref/pose_34_cuadro.png capas/pose_34.png capas/pose_34.png
  ```

  The crop has the proportions of the drawing (9:16) and holds the whole character with a margin. One flat layer is enough for these: they are on screen for half a second. Write frame and crop in `scripts/poses.json`.
- **The things of the set**: whatever turns, swings, shines or smokes is better built by code in stage 7 than cut out. Leave it out of the plate, and read [references/set.md](references/set.md) before drawing it.
- If the camera is going to travel, one more plate without the table, post or eave that is in front: `background(..., behind=)`.
- Expressions: one more edit of the pose that changes only the mouth, then `front.py --alt`.
- Wings, feathers, weapons: each on green, `key.py --split`.
- `tint.py` gives the plate the colours of the original. Image models shift reds and greys a little, and next to the video it shows.
- `layers.py` (optional, See-Through) splits a drawing into parts automatically. Use it when you need many small parts. The edits above give cleaner line art.

Look at every cut-out over grey before going on: no green edge, no missing piece, no leftover strand.

## 5. Geometry of the background

```
python3 $T/geometry.py ref/fondo.png --out capas/fondo
python3 $T/comfy.py free
```

This writes the mesh of the painted room and the field of view of the camera (`capas/fondo_cam.json`). Everything else in the scene uses that camera.

## 6. The motion of the drawings

```
$T/flow.py video/h3.mp4 scripts/poses.json --out analisis/movimiento.npz --sheet analisis/movimiento.jpg
```

This is what makes several drawings look like one moving character. It takes seconds and needs no model or GPU:

1. It lines every drawing up with the frame it was made from.
2. It follows every point of the drawing through the video, forwards and backwards, for as long as the drawing is on screen.
3. In the middle of every fade it measures what is still different between both drawings and bends the two towards each other, so that they have the same shape during the whole fade.
4. It measures how bright the character is in every frame, so the light does not jump either.

`poses.json` is a list of drawings with `frame` and `crop`; its format is in `flow.py --help`. Look at the sheet: video above, drawings below, at the start, middle and end of each fade. A double line in the middle picture means that both drawings are too different there: add one between them, or move the fade with `"in"` to where the motion is faster.

## 7. The scene script

Copy `examples/starter.py` to `scripts/escena.py` and replace its pictures and numbers. Take the part of the poses from `examples/demonia-alada/scripts/escena.py` instead: the starter has no video to follow, so it bends its two drawings with landmarks, and its change of drawing can be seen. `examples/demonia-alada/` is a finished shot with seven poses, wings, feathers, reflection and dust, with its pictures and prompts: `blender -b --factory-startup --python-exit-code 1 --python examples/demonia-alada/scripts/escena.py` builds it. The kit is `tools/blender/kit25.py`. Its functions, the method and the values that worked are in [references/scene.md](references/scene.md). Read it before writing the script.

Order of work, looking at frames after each step:

1. `Stage` + `background`: the first frame must look like the plate.
2. Pose A at the depth where its feet touch the floor: the first frame must look like the illustration.
3. Head path from `ojos.json`, then the other poses with `Motion`: `bind`, `fade` and `light` for each layer.
4. Wings or limbs: `chain` + one table of absolute directions + `aim`.
5. Wind on hair and cloth, expression change, glow.
6. The things of the set, with `set25.py`: shapes from numbers, lamps that light the painting, steam, rain. `kit25.Signals` moves them, and the camera, as in the video. [references/set.md](references/set.md) has the method, and `examples/puesto-ramen/` a whole shot made this way.
7. Floor reflection, loose particles, dust, camera drift, depth of field, `finish`.

Keep the whole shot in the script. It rebuilds in seconds, so every correction is a number changed in a table, and any other agent can continue from the text.

## 8. Compare and correct

```
blender -b --factory-startup --python-exit-code 1 --python scripts/escena.py
$T/check.sh demonia.blend video/h3.mp4 analisis/comp.jpg 1,13,25,37,48,61
```

`check.sh` puts the video on top and the same frames of the scene below. Two ranges can run at the same time. Do it after every change and go through the whole shot, not only the good frames. Look at, in this order: size and place of the head, silhouette of the limbs, moments where one drawing turns into another, colours, loose ends (hair, hems).

Before the final render, make one full pass in low resolution and look for cuts in two ways, by eye and with a number:

```
python3 $T/render.py demonia.blend /tmp/lo.mp4 1 124 360x646 --keep /tmp/lo --samples 8
python3 $T/sheet.py /tmp/lo.mp4 analisis/fundido.jpg --every 1 --from 34 --to 45 --cols 6
$T/cuts.py /tmp/lo.mp4 --ref video/h3.mp4 --poses analisis/movimiento.npz
```

`cuts.py` measures, on the character, how much of each frame the motion does not explain. A fade that is seen as a cut stands out from the frames around it and from the same frames of the video.

## 9. Sound

The video of H3 comes with sound, and it can stay. But it falls on the frames of the video, and it cannot be corrected. `sound.py` makes steps, wings, creaks, rain, wind, a neon that hums... with code, on the exact frame of the scene:

```
$T/sound.py make scripts/sonido.json --out renders/sonido.wav
```

The score says what sounds and takes the moments from what was measured: every wing beat, both ends of a swing, the neon that goes off. `"with": "video/h3.mp4"` keeps H3's sound under it. How to write it, and which to choose: [references/sound.md](references/sound.md). Tell the user which sound the film has; if they want a voice or a song, that comes from a file.

## 10. Render and deliver

```
python3 $T/render.py demonia.blend renders/final.mp4 1 124 1080x1936 --audio renders/sonido.wav
$T/sidebyside.sh video/h3.mp4 renders/final.mp4 renders/lado_a_lado.mp4 renders/lado_a_lado.jpg
```

To show how the shot is built, render it from the side: `blender -b demonia.blend --python-exit-code 1 --python $T/blender/side.py -- --out $PWD/renders/capas_en_3d.png --frame 48`.

**Video memory.** A ComfyUI model that is still loaded leaves none for Blender: a frame that takes 3 seconds takes 80, or comes out blank without any error. `render.py` and `check.sh` ask ComfyUI to let its models go when it is idle, look at every frame, and render the flat ones again. If a render stops half way, the same command goes on from the frames that are done. If it still fails, use fewer `--jobs`.

**Several shots.** Each one is its own project folder and its own scene. `film.py` joins them, with cuts or dissolves and one sound over everything:

```
python3 $T/film.py pelicula.json --plan                        in which frame of the film each shot begins: the frames for its score
python3 $T/film.py pelicula.json --out renders/pelicula.mp4
```

## Done when

- [ ] The video is one shot, with a constant costume and the expression and action that were asked for.
- [ ] Frame 1 of the scene matches the illustration, and every tenth frame matches the video in head size, place and limb silhouette.
- [ ] No frame around a crossfade shows two faces, two pairs of arms or a hole, and `cuts.py` finds no jump. Played at normal speed, nobody can tell where one drawing ends and the next begins.
- [ ] Cut-outs have no green or black fringe at final resolution.
- [ ] Hiding the reflection, or moving the camera, changes the picture: the depth is real.
- [ ] The number of rendered frames and the length of the final video agree with the reference.
- [ ] Every sound falls on the frame where its cause is seen, and none covers the others.
- [ ] The `.blend` opens from another folder with its pictures inside.
- [ ] The user knows what was invented (hidden parts, middle poses), what was added (camera drift, dust) and where the sound comes from.

Problems and their fixes: [references/troubleshooting.md](references/troubleshooting.md).
