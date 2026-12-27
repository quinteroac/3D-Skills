---
name: illustration-to-short-film
description: Turn one or several illustrations into a finished 2D short of 10 to 60 seconds, vertical or horizontal, that keeps the style of the drawing - a character that walks, dances or floats through changing scenes, or full-frame shots - with transitions, weather, effects, music and sound in time with every step. The character is animated once with MiniMax H3 and becomes a loop, the scenery is cut into layers with parallax, and one text file, film.json, drives picture and sound; OpenFilm shows and renders it. The look is interchangeable - paper and pencil, ASCII, two-ink print, pixels, old monitor, night, or your own. For any agent that can run shell commands. Use when asked for a short, a reel, a music visual, a walking or running loop video, a cute or a disturbing clip made from a drawing, or in Spanish "un corto", "un video de 30 segundos con este personaje", "que camine y cambien los escenarios", "video animado con musica y efectos", "un reel de esta ilustracion", "video en ascii".
---

# Illustration -> short film

Everything here is plain files and shell commands. No step depends on a particular agent, and nothing in `tools/` knows about a particular character: a film is a folder of drawings and one text file, `film.json`.

```
illustration(s) -> the character alone, on green ----> a video of it walking in place -> loop.py    -> a loop, with its feet measured ---+
                -> scenery in the same style, on green ------------------------------> cutouts.py -> layers ----------------------------+-> film.json -> film.py  -> picture (engine/, one look)
                                                        a song, or none -> take.py   -> at the exact tempo -----------------------------+             -> score.py -> music, steps, effects, ambience
                                                                                                                                         OpenFilm: watch, correct, render -> check.py
```

**What this gives.** A finished video in the style of the drawing. The feet do not slide, because the ground moves what the foot was measured to move. Every step falls on a beat, and is heard in the frame in which it is seen, because picture and sound read the same plan. Changing a time, a scene or the whole look is changing one line and building again: nothing has to be generated a second time.

**What it does not.** It is 2D: the character is seen from the side or as it was drawn, and does not turn round. A shot with depth and a moving camera is `illustration-to-25d-blender`; one picture that comes alive without going anywhere is `illustration-to-animated-portrait`. Nobody speaks.

## 0. Check the computer

```
python3 tools/doctor.py
```

It lists the programs (Node 22.2 or newer for OpenFilm, ffmpeg, uv), the ComfyUI server and the models, with official links for what is missing. Blender is not used. Tools that need numpy carry their own dependencies: run them directly or with `uv run -q --script`.

Try everything but the drawings with a chick made by code, without any AI model:

```
uv run -q --script examples/starter.py /tmp/chick
tools/loop.py /tmp/chick/cuadros /tmp/chick/capas/pollo --halo 9
python3 tools/film.py build /tmp/chick && tools/score.py make /tmp/chick
cd /tmp/chick && npx -y openfilm@latest open .
```

OpenFilm is a separate, free program. `npx -y openfilm@latest` with nothing else prints its manual; if your agent has its skill, follow it for everything about Studio.

## 1. Project folder

```
python3 $T/film.py new <project> [--seconds 30] [--bpm 96] [--size 1080x1920]
```

```
<project>/ref/         the illustrations, and the character on green
          prompts/     every prompt, one .txt each
          video/       what H3 animated
          capas/       <character>/ (000.webp..., loop.json), the cut-outs, capas.json with their sizes
          musica/      the takes, and the one that was fitted
          film.json    THE FILM: the only file you write
          scenes.js    optional: drawings and transitions of your own
          plan.json page.html engine/ film.html assets/     written by film.py and score.py
          analisis/ renders/
```

Below, `T` is the path to `tools/`. Run from the project folder and write the seeds down.

## 2. Decide the film

Read what the user asked for and choose the rest yourself; say what you chose in a few lines and go on. What must be settled before drawing anything:

- **The tempo.** It ties everything together. At 24 frames per second, 96 beats per minute are 15 frames per beat: a walk of 30 frames, two steps, lands on every beat, and 12 bars are 30 seconds. `film.py tempo --frames 30` gives the neighbours. Calm 80 to 90, a stroll 96 to 103, a run 120 and more.
- **The scenes.** 7 or 8 seconds each is comfortable: 12 beats at 96. Fewer than 4 seconds and nobody sees the place. Let each one bring something that the one before did not have: another ground, another weather, another light, another instrument.
- **What happens.** Something new every 2 to 4 beats (a burst, something that crosses, a thing that reacts), and one big moment about three quarters of the way in: a jump, a take-off, a glitch. An ending that is an ending.
- **The look**: `paper` for a drawing on white. See [references/looks.md](references/looks.md).

A film can also have no walker: full-frame clips and pictures with slow moves (`clip`, `image` with `move`), text, glitches. The ASCII film from which this skill grew was that. Mix them freely.

## 3. The character, once

Its picture alone on green, then a video in which it walks **in place**. Prompts that worked: [references/prompts.md](references/prompts.md).

```
python3 $T/h3.py edit  --ref ref/original.png --prompt-file prompts/personaje_verde.txt --out ref/personaje_verde.png --size 1088x1920 --count 2
python3 $T/h3.py video --first ref/personaje_verde.png --last ref/personaje_verde.png --prompt-file prompts/camina.txt --size 480x864 --frames 124 --lora 4step --steps 6 --sampler euler --out video/camina.mp4
$T/loop.py video/camina.mp4 capas/personaje
```

The same picture first and last keeps it in its place and its size. 480x864 is enough: the loop is enlarged twice, and a drawing with clean lines takes it well. On a card of 16 GB the video took two minutes.

`loop.py` finds the cycle, avoids the frames that the video skipped, takes off the green, leaves a margin of paper round the figure and measures the feet. It prints the tempo that this walk wants: **if it is not yours, change the tempo of the film, or ask for the walk again**. Look at `capas/personaje.jpg`: whole limbs, no green rim, no holes.

- A doodle of one ink and one flat colour comes back washed out: give the real colours with `--line "#241f22" --fill "#ecdde1"`.
- Something green in the character? Ask for a magenta background (`#FF00FF`): every tool here accepts it.
- More than one gesture (it walks, stops, waves): one video and one `loop.py` for each, and `acts` in film.json.
- No model at all: a single PNG works (`loop.py figura.png capas/figura`), and it bobs with the music. So does a folder of frames drawn elsewhere.

## 4. The scenery

For each scene, two or three pictures made from the user's own illustration, so that they share its hand: a **distant** one on white or painted whole, a sheet of **things** on green and, for a street or a forest, a **strip** on green.

```
python3 $T/h3.py edit --ref ref/playa.png --prompt-file prompts/playa_cosas.txt --out borradores/playa_cosas.png --size 1920x1088
$T/cutouts.py things borradores/playa_cosas.png --names palmera,caseta,sombrilla,tablas --out capas
$T/cutouts.py strip  borradores/calle.png --name calle --out capas
$T/cutouts.py far    borradores/horizonte.png --name horizonte --out capas
$T/cutouts.py table  capas analisis/mesa.jpg
```

Look at the table before you go on: names in the right order, nothing cut, no green. The ground, its marks, the weather, the stars, the shore and the crowd are drawn by the engine: do not generate them.

## 5. The music

The user's song, a new one, or only the instruments of `score.py`. New ones, four takes, and the clearest beat:

```
python3 $T/compose.py --caption-file prompts/musica.txt --seconds 31 --bpm 96 --count 4 --out musica/toma.flac
$T/take.py rank musica/toma_*.flac --bpm 96
$T/take.py fit musica/toma_7.flac --bpm 96 --seconds 30 --out musica/cancion.flac
```

A take asked for at 96 came at 97.4: in 30 seconds that is almost half a second away from the feet. `fit` puts it exactly at 96 from its first beat, and remembers by how many cents it changed, so that what `score.py` adds is in tune with it. A song of the user's goes through `fit` too, or its real tempo becomes that of the film (`music.py listen` finds it).

## 6. film.json, build and listen

Everything it can say is in [references/film.md](references/film.md); sound in [references/sound.md](references/sound.md). A scene is a list of layers from back to front:

```json
{"id": "playa", "from": "b12", "enter": "wave", "step": "sand", "play": ["steel", "shaker"], "ambience": ["sea"], "layers": [
  {"image": "playa_lejos", "y": 157, "depth": 0.02}, {"shore": 1178}, {"marks": "pebbles", "y": [1400, 1590, 1850]},
  {"thing": "palmera", "x": 1500, "y": 1330}, {"footprints": "rgba(236,204,184,.8)"}, {"shadow": "rgba(244,198,172,.85)"}, "actor",
  {"fly": "gaviota", "from": 9, "to": 11.5, "path": [[1410, 560], [540, 390], [-380, 560]], "flap": true}]}
```

```
python3 $T/film.py build .        checks it and says what is wrong; the timeline, in seconds and beats
$T/score.py make .                music, steps, effects and ambience, already mixed at -16 LUFS
npx -y openfilm@latest open .     Studio: the user sees every change as you make it
```

Steps, transitions, bursts and take-offs already have their sound. Any drawing or transition that is not in the list goes in `scenes.js`, a few lines of canvas: [references/looks.md](references/looks.md).

## 7. Look at it, correct it

```
npx -y openfilm@latest film look 1.6 5 7.3 10.2 14.8 18     several moments in one sheet
npx -y openfilm@latest film look 6.8-8.2                    a stretch, for a transition
```

Look at each scene in its middle, at each transition in three moments, and at every big action. What usually needs correcting: something covers the character, or the character covers what was to be seen; two things of the same colour, one in front of the other; a thing that leaves before it is seen (the ground of a scene moves what `build` says); a picture that is all at the same distance. `build` and look again: it takes seconds.

If `look` says that the same t drew two different pictures, something in `scenes.js` depends on what was drawn before.

## 8. Render and check

```
npx -y openfilm@latest film render --fps 24 --out renders/nombre.mp4
$T/check.py renders/nombre.mp4 --film . --sheet analisis/hoja.jpg
```

**`--fps 24` always**: OpenFilm renders at 30 if it is not told, and the walk trembles. `check.py` reads every frame for what the eye misses: empty frames, jumps, dangerous flashes, a foot that slides, a step out of time, peaks. The first render of the example came out with half its frames empty while everything said that it had gone well; do not skip it.

## Done when

- `check.py` ends with "Nothing to repair".
- You looked at the contact sheet, at every transition and at one frame at full size.
- It lasts what was asked for, and the last second is an ending.
- The user knows what you decided for them: tempo, scenes, music, look. If you cannot hear, say that the sound was measured and not listened to.

When something goes wrong, [references/troubleshooting.md](references/troubleshooting.md) has the problems that really happened.

## Example

[examples/gato-caminante](examples/gato-caminante): a cat that walks through a city, a beach, the snow and the moon, 30 seconds. `film.json`, the drawings, the song and every prompt; names in Spanish. To see it:

```
cp -r examples/gato-caminante /tmp/gato && python3 tools/film.py build /tmp/gato && tools/score.py make /tmp/gato && cd /tmp/gato && npx -y openfilm@latest open .
```

Change `"look": "paper"` for `"print"`, or for `[{"name": "ascii"}, "crt"]`, build again, and it is another film.
