# Things made by code, moved by the video

A cut-out is right for the character: the drawing is the art. For the **things** of the set it falls short. A lantern cut out and turned looks like cardboard, a painted neon cannot go off, painted steam does not rise. Those are built with numbers in Blender (`tools/blender/set25.py`) and move with what is measured in the H3 video (`tools/signals.py`). `examples/puesto-ramen/` has everything on this page.

## What to build and what to leave painted

| In the picture | How |
|---|---|
| It turns, swings, spins or is seen from more than one side: lantern, sign, gear, wheel, pendulum, bell | `Shape` |
| It has light of its own: lamp, neon, screen, candle, window | `glowing` + `Lamp`, or `Mat.light` if it stays painted |
| It has no edge: steam, smoke, rain, snow, sparks, petals | `steam`, `rain`, `flakes` |
| It is still, or only seen from the front | leave it in the plate |
| The character, or something with a drawing that nobody could describe with numbers | cut-out (`layer`), with `volume` if it is round |

Ask the picture-edit model for a plate **without** the things that you are going to build. The clean plate of stage 4 is the moment to do it.

## 1. Measure the video

```
$T/grid.py ref/original.png analisis/rejilla.jpg
$T/signals.py video/h3.mp4 medir.json --out analisis/senales.json
```

`medir.json` says where to look, in fractions of the picture. Leave out what the shot does not have:

```json
{"at": 0, "plate": "capas/fondo.png",
 "light":  {"neon": [0.77, 0.305, 0.86, 0.355]},
 "swing":  {"farol": {"pivot": [0.258, 0.06], "box": [0.08, 0.135, 0.46, 0.49]}},
 "flow":   {"vapor": [0.55, 0.5, 0.92, 0.69]},
 "camera": {"glb": "capas/fondo.glb"}}
```

It takes seconds. **Look at the picture it writes**: the curves must have the shape that you see in the video. It prints what matters for the sound too: the period and both ends of the swing, the frames in which a light goes off.

Always give `plate` if there is a character. Every frame is compared with that empty background, so that somebody who walks in front of the camera does not pass for a movement of the camera.

`swing` also says how much the movement resembles a pendulum (`fit`). Under 60 % there is another movement in the box: make the box smaller.

## 2. Build

```python
import kit25 as k, set25 as t
sg = k.Signals("analisis/senales.json")
hook = S.empty("Hook", S.place(.262, .062, D))                                                  # the origin of a thing goes where it turns
paper = t.glowing("Paper", (.97, .2, .08), edge=(.8, .05, .02), lines=t.stripes(across=17, around=6))
t.Shape().at((dx, 0, 0)).turn(profile).make("Body", [paper], parent=hook, ink=.004)
sg.swing(hook, "farol")
```

- **Measure with `grid.py`, in fractions of the picture, and convert to metres** with the depth: `w = lambda x: x * D / S.f`. The profile of a lantern is then a list of (radius, height) read from the drawing, and it falls on it.
- `silhouette("capas/farol.png")` reads that profile from a cut-out, if there is one.
- `Shape`: `turn` (on a lathe: lanterns, bowls, bottles, columns), `block`, `plate` (a flat outline with thickness, with a hole), `gear`, `tube` (cables, handles, frames), `ball`. `at(place, turn, scale)` says where the next piece goes. `make(..., bevel, ink)` closes it in one object; `ink` is the drawn outline.

| Material | For |
|---|---|
| `cel(name, colour, shade, high, lines)` | anything: two flat tones and a highlight, lit by the lamps of the scene |
| `glowing(name, colour, edge, lines)` | paper, glass, screens with light inside |
| `drawn(ob, name, png)` | the drawing itself projected on the shape: it keeps the art and gains volume |
| `stripes(across, around, ...)` | ribs, seams, planks, given to `lines` |

## 3. Light

- `Lamp(name, colour, power, radius, loc, parent, on=[material of the plate], wash)`: a lamp that lights the objects **and** washes the painting around it. The plate is unlit, so without `on` the wall behind stays as if the lamp were not there.
- `halo` is the glow in the air around it.
- `sg.light(lamp, "farol")` makes it flicker as in the video. `sg.light(plate_material, "neon", box=(...))` turns a **painted** light on and off: it multiplies that area by the colour that was measured. Give it a box a little larger than the glow, and a second one for its reflection on the floor with `amount=.6`.
- Without a video: `flicker(amount, drops)` gives a curve for `.key`.

## 4. Movement

| What | With a measure | Without |
|---|---|---|
| Hangs and swings | `sg.swing(ob, "farol")` | `spin(ob, pendulum(5, 30))` |
| Hangs from what swings: a tassel, a chain | `spin(tassel, hanging(sg.angles("farol"), arm, length))`: it is solved as a real pendulum and arrives late by itself | the same with `pendulum(...)` |
| Floats: a boat, a kite, a hand that holds something | | `drift(ob, "location", (.01, 0, .02))` |
| Goes in steps: a clock, a ratchet | | `ticks(ob, 6, 24)` |
| Steam, smoke | `steam(..., rise=sg.rise("vapor", d))` + `sg.air(looks, "vapor")` | `steam(...)` |
| Rain, snow, petals, embers | | `rain`, `flakes(png=...)`; `fall` below 0 rises |

A drawn steam has an edge: `flat=.8`. `curl` makes it snake, `spread` opens it at the top.

## 5. Camera

H3 often fakes a push-in: it enlarges the picture, and near and far grow alike. `sg.camera(focus=1.4)` travels instead: what is at 1.4 m grows exactly as in the video, and the rest does what it would do in reality. `sg.camera(lens=True)` repeats the zoom as it is.

Use it in shots without a character, or with one that does not move with `Motion`: the drawings that follow the video already carry its zoom inside.

When the camera travels, what was hidden behind a table or an eave appears. Up to a tenth of the distance the closed copy of the background is enough. Beyond that its edges look double: have the same plate drawn **without the things in front**, and give it to `background(..., behind="capas/detras.png")`. The kit decides by itself, from the depth, where each picture shows through, and gives thin outlines back to what is in front. Both plates need the same framing, and it is better if the second one has no new sky or objects.

## 6. Finish

`finish(grain=.012, halation=.10)`: a little grain gives the flat colours of a drawing the same skin as the video, and halation is the red ring that film leaves around strong lights. Both at 0 for a clean picture.

---

The way of working (measure, build with parameters, hear and see it with the same tools, one script per film) was learnt from [nano-code2video](https://github.com/NVlabs/nanolize/tree/main/nano-code2video) by NVIDIA, where films are written from beginning to end as Blender code. The code here is our own, for drawings instead of realistic sets.
