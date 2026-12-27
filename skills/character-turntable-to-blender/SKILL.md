---
name: character-turntable-to-blender
description: Turn one picture of a character into a full-body 360-degree turntable video with MiniMax H3 and then into a clean, rigged Blender model with baked cloth and hair physics, using the video as the reference. Covers keyframes, the turn, calibrated views, a volume scan, face textures, scripted modelling, rig, physics, checks and renders, for any character and any agent that can run shell commands. Use when asked for a character turntable or model sheet video, a 3D or Blender model from a picture or a video, a rig with hair or skirt physics, or in Spanish "video del personaje rotando", "modelo 3D de este personaje", "pasar este personaje a Blender", "con fisicas".
---

# Character picture -> turntable video -> Blender model with physics

Everything here is plain files and shell commands. No step depends on a particular agent, and nothing in `tools/` knows about a particular character: the character lives in one Python script that you write.

```
picture -> keyframes (front, back) -> turntable video -> calibrated views -> volume scan + measurements
        -> build script (mesh, materials) -> rig -> cloth proxies -> bake -> compare with the video -> renders
```

The scan is a measuring aid. It has melted hair, fused clothes and no usable topology, so the final model is built clean from its measurements.

## 0. Check the computer

```
python3 tools/doctor.py
```

It lists the programs (Blender 5, ffmpeg, uv), the ComfyUI server and the models each stage needs, with official download links for whatever is missing. `COMFY_URL` selects another server. If `blender` is not a command here, as is usual on a Mac, it prints where Blender is: write that path, in quotes, wherever a command says `blender`. The tools find it by themselves, and `BLENDER=/path` chooses another. Tools marked `uv run` carry their own dependencies.

Check the Blender side before starting: `blender -b --python-exit-code 1 --python examples/starter.py -- /tmp/starter.blend` builds a small complete character in seconds. `--python-exit-code 1` goes in every Blender command, before `--python`: without it Blender ends with 0 even if the script fails, and the error passes for a success.

If MiniMax H3 is not available, any image editor and any first/last-frame video model can produce the keyframes and the video. Everything from stage 3 on only needs an mp4 of one full turn.

## 1. Project folder

```
<project>/ref/       original.png, front.png, back.png, face*.png
          prompts/   every prompt, one .txt each
          video/     turntable.mp4
          vistas/    calibrated views (views.py)
          malla/     scan and cross sections
          tex/       face textures
          scripts/   build.py (mesh), rig script
          renders/   final images and videos
```

Below, `T` is the path to `tools/`. Run from the project folder.

## 2. Keyframes and video

Look at the picture first and write down every visible item: hair, headwear, clothes, prints, accessories, colours, which side each asymmetric item is on. Note also what the picture does **not** show (back, shoes, legs). Those parts have to be designed. Choose something consistent with the costume and tell the user what you invented.

```
python3 $T/h3.py keyframe --ref ref/original.png --prompt-file prompts/keyframe_front.txt --out ref/front.png --count 3 --seed 101
uv run -q --script $T/flatten.py ref/front_102.png ref/front.png --scale .92
python3 $T/h3.py keyframe --ref ref/front.png --prompt-file prompts/keyframe_back.txt --out ref/back.png --count 2 --seed 201
uv run -q --script $T/flatten.py ref/back_201.png ref/back.png
python3 $T/h3.py turntable --first ref/front.png --last ref/front.png --guide 0.5=ref/back.png --prompt-file prompts/turntable.txt --size 768x1344 --frames 124 --lora 4step --steps 6 --sampler euler --out video/turntable.mp4
```

- **A-pose, symmetrical, arms away from the body.** The angle detection, the scan and the rig all depend on it.
- `flatten.py` makes the background one exact colour and leaves room around the figure for the turn.
- **Anchor the back.** With only first and last frame, the model invents the back and it may change shape halfway. `--guide 0.5=ref/back.png` fixes it. Look at the back keyframe carefully: that design is what you will model.
- Front and back must have the same size and position. `flatten.py --scale` has to be the same for both, unless the back was generated from the already scaled front.
- Without a speed-up LoRA drop `--lora` and `--sampler` and use `--steps 20`.
- Try the turn at `--size 480x832` before the final if the prompt is new.

Prompt templates: [references/prompts.md](references/prompts.md).

**Watch the video as a contact sheet** (`vistas/_sheet.png` in the next stage). Accept it only if there is exactly one full turn, the pose is frozen, the size is constant and the costume does not change.

## 3. Views and scan

```
uv run -q --script $T/views.py video/turntable.mp4 --out vistas --every 45
python3 $T/mesh.py --views vistas --out malla/referencia.glb
uv run -q --script $T/slices.py malla/referencia.glb --height 1.62 --step .06 --json malla/secciones.json
python3 $T/comfy.py free
```

- `views.py` finds the frames at 0, 90, 180 and 270 degrees and gives every other frame its angle from the measured width, because generated turns speed up and slow down. Open `vistas/_sheet.png`. If a side view is not an exact profile, pass `--frames front=0,left=34,back=61,right=87`.
- `slices.py` prints, for every height, the centre and half width/depth of each contour. That is the table for `loft()`.
- `comfy.py free` releases the video memory. Always run it before using Blender on the same GPU: without memory EEVEE writes blank pictures and reports no error. `render.py` does it by itself when ComfyUI is idle, renders the blank frames again, and goes on where it was if the same command is repeated after a stop.

## 4. Face textures

The face is drawn, not modelled: a bald front view of the head is projected on a smooth head mesh. Expressions are more plates, edited from the first.

```
ffmpeg -i ref/front.png -vf "crop=536:536:500:160,scale=1536:-1:flags=lanczos" ref/face_crop.png     # square around the head
python3 $T/h3.py keyframe --ref ref/face_crop.png --prompt-file prompts/face_plate.txt --out ref/face.png --size 2048x2048
python3 $T/h3.py keyframe --ref ref/face.png --prompt-file prompts/face_blink.txt --out ref/face_blink.png --size 2048x2048
uv run -q --script $T/faceplate.py tex ref/face.png ref/face_blink.png ref/face_smile.png
```

`faceplate.py` prints the chin row and the face centre, which place the texture on the head.

## 5. Build script

Copy `examples/starter.py` to `scripts/build.py` and grow it. `examples/maid-gatita/scripts/` is a finished character with every garment type. The modelling kit is `tools/blender/charkit.py`; its functions, the order of work and the measuring method are in [references/modelling.md](references/modelling.md). Read it before writing the script.

Keep the whole character in scripts. Rebuilding takes seconds, so every correction is a number changed in a table, and any other agent can continue from the text.

Preview after every garment, not at the end:

```
blender -b --python-exit-code 1 --python scripts/build.py -- --mesh
blender -b maid_malla.blend --python-exit-code 1 --python $T/blender/shots.py -- --out /tmp/v --angles 0,45,90,180
blender -b maid_malla.blend --python-exit-code 1 --python $T/blender/shots.py -- --out /tmp/head --angles 0,40,90,180 --center 0,0,1.44 --scale .5
python3 $T/sheet.py /tmp/v.png 900 /tmp/v_*.png
```

## 6. Rig and physics

Bones, analytic weights, leg IK, invisible colliders, light cloth proxies that drive the detailed meshes, a test animation with a turn and a jump, and the bake saved inside the `.blend`. Method and tested values: [references/physics.md](references/physics.md).

```
blender -b --python-exit-code 1 --python scripts/build.py
blender -b maid.blend --python-exit-code 1 --python $T/blender/physcheck.py
```

## 7. Compare, correct, deliver

```
blender -b maid.blend --python-exit-code 1 --python $T/blender/shots.py -- --out /tmp/c --angles 0,45,90,135,180,225,270,315
uv run -q --script $T/compare.py vistas /tmp/c renders/comparacion.png front=0,a045=45,left=90,a135=135,back=180,a225=225,right=270,a315=315
python3 $T/render.py maid.blend renders/demo.mp4 1 264 1080x1920 --jobs 4
python3 $T/render.py maid.blend renders/giro.mp4 1 120 1080x1920 --hold 1 --orbit 360
python3 $T/render.py maid.blend /tmp/sync.mp4 1 124 768x1344 --hold 1 --orbit-keys vistas/views.json --zoom 1.18
ffmpeg -i video/turntable.mp4 -i /tmp/sync.mp4 -filter_complex hstack renders/video_vs_model.mp4
```

`compare.py` prints how much wider or narrower the model is at each tenth of the height. Correct the station tables with those numbers and repeat. The last two commands put the video and the model side by side, turning together.

## Done when

- [ ] The video has one complete turn with a constant costume.
- [ ] Silhouette IoU against the video is about .88 or more at 0, 90, 180 and 270 degrees, and .85 on the diagonals. Loose hair tips and frills cost a few points.
- [ ] Close-ups of the head, hands, feet and back show no holes, floating parts or parts coming through others.
- [ ] `physcheck.py`: cloth and hair swing visibly in the turn, stretch stays below 20 %, no jump above 15 cm per frame that the animation does not explain.
- [ ] A contact sheet of the animation shows no limb going through cloth.
- [ ] The `.blend` opens from another folder with textures and bake inside.
- [ ] The user knows what was invented (hidden side, shoes, expressions, scale, style) and what was downloaded.

Problems and their fixes: [references/troubleshooting.md](references/troubleshooting.md).
