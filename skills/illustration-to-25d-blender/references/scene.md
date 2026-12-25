# Building the scene with kit25.py

`tools/blender/kit25.py` runs inside Blender. Import it from the scene script:

```python
sys.path.insert(0, os.environ.get("KIT25", ".../skills/illustration-to-25d-blender/tools/blender"))
import bpy, kit25 as k
S = k.Stage((1536, 2752), fov_x, res=(1080, 1936), frames=124)      # picture size, fov from capas/fondo_cam.json
```

## The one idea that holds everything together

The camera is at the origin and looks along +Y. A picture point `(u, v)` (fractions, v down) at depth `d` is the 3D point

```
S.place(u, v, d) = ((u - .5) * d / f,  d,  -(v - .5) * H/W * d / f)        f = focal length in picture widths
```

- Anything placed with it looks exactly like the picture from the camera, **at any depth**. So depth can be chosen freely: skirt behind the head, wing tips nearer, hair in front.
- An object with size `s` in the picture (in picture widths) and real size `r` is at depth `d = r * f / s`. The distance between the eyes, measured frame by frame, gives the depth of the flight. Choose `r` so that in frame 1 the feet touch the floor plane.

## Functions

| Function | Use |
|---|---|
| `Stage(picture, fov_x, res, fps, frames)` | empty scene and matching camera on a rig (`S.rig`, `S.cam`), `S.place`, `S.coll`, `S.empty` |
| `Mat(name, png, second=, gain=, glow=)` | unlit material of a cut-out. Values that can be keyed with `.key(name, {frame: value})`: `gain` (light), `fade` (opacity), `mix` (towards the second picture: expressions), `glow` (extra light on saturated red) |
| `layer(name, png, box, depth, mat, relief=, push=, head=, volume=, parent=)` | relief mesh of a cut-out. `volume` = 1 makes it round, as if turned on a lathe: a bottle, a bell, a trunk. `box = box_of("x.json")` puts it where it was drawn. `push(U, V)` = metres away from the camera, per vertex |
| `Motion("analisis/movimiento.npz")` with `.bind(ob, pose, root)`, `.fade(mat, ob, pose)`, `.light(mat, pose)` | every point of the drawing goes where the video takes it, and neighbours meet while they fade (output of `flow.py`) |
| `morph_key(ob, name, src, dst, to_ob)` | shape key that bends one drawing into the layout of another, from matching landmarks. For shots without a reference video |
| `chain(ob, name, points)` + `aim(arm, frame, [(angle, toward, twist), ...], side)` | bones along picture points, keyed by absolute direction |
| `fold_key(ob, name, points, amount)` | shape key that closes a fan: hand feathers, tail, fingers |
| `wind(ob, weight, phase, amp, freq, waves, stream)` + `wind_key(mod, "Fuerza" or "Arrastre", {...})` | travelling wave, strongest at the loose end; gusts and drag can be keyed |
| `background(glb, plate, coll, glow, behind=)` | room with the plate projected from the camera, and a closed copy behind it that hides the gaps. `behind` = the plate without the things in front, for a camera that travels far |
| `Mat.light(ob= or box=, radius, soft, rgb)` | an area of a painted picture that can be lit, coloured or put out |
| `Signals("analisis/senales.json")` with `.swing`, `.light`, `.air`, `.camera` | things, lamps, steam and camera move as `signals.py` measured in the video: [set.md](set.md) |
| `split`, `plane_fit`, `mirror_floor(floor, plate, point, normal, cast, strength)` | wet floor: the cast hangs mirrored below it and darkens and colours the painting |
| `key`, `set_interp`, `curves`, `ramp`, `pic`, `co`, `attr`, `picture_uv` | small helpers |
| `finish(glow, threshold, vignette, dispersion, grain, halation, samples, motion_blur)` / `save(path)` | compositor and render settings / packed .blend |

Materials are DITHERED: they write depth, so depth of field, motion blur and layers that cross each other work without sorting.

## Poses and the change from one to another

A change of drawing is seen as a cut when shapes appear that no motion explains: hair that was on the left is suddenly up, a skirt changes its folds in two frames. A short fade does not hide it and a long one shows two characters. What works is that both drawings **have the same shape while they fade**.

```python
MO = k.Motion("analisis/movimiento.npz")                                  # flow.py, stage 6
root = S.empty("Cuerpo", parent=S.rig)                                    # keyed first: position and tilt of the head, depth from its size
for name, layers in poses:
    ob = k.layer(..., box, d[frame], mat, head=(u[frame], v[frame]), parent=root)      # box in fractions of the VIDEO frame: crop + cut-out box
    MO.bind(ob, name, root); MO.fade(mat, ob, name); MO.light(mat, name)
```

1. Every layer of a pose (hair, body, face) uses the motion of that pose, so they stay together.
2. `bind` moves the vertices along camera rays: the picture follows the video exactly, and depth stays yours to choose with `push` and `relief`.
3. Write `push` as a function of the distance to the head measured in distances between the eyes. It is then the same for all the poses and the layers of two poses do not cross while they fade.
4. The wind also has to be the same function for all of them (weight and phase from the same head units, same `freq` and `seed`), or the two drawings of a fade wave differently. The motion of the video already moves the hair: 40 % of the usual amplitude is enough.
5. The new drawing fades in over the old one, which stays opaque until it is almost covered (`fade` does it). If both are half transparent at once the background shows through.
6. Fades last 8-10 frames. Put them where the motion is fast.

Without a video there is nothing to follow. Then write 15-20 landmarks per pose, make `morph_key` in **both** directions, key them with the same curve (A by `m`, B by `1 - m`) and fade in 3 to 5 frames. `examples/starter.py` does this. It is only invisible when the two drawings are close to each other.

## Wings, arms, tails

One table row per beat: `frame: (arm angle, hand angle, arm toward, hand toward, arm twist, hand twist)`, in degrees.

- **Angles are absolute** (above the horizontal, outwards). `aim` works out the local rotation of each bone. Chaining local rotations by hand stops working as soon as twist and tilt are mixed.
- **Twist makes the downstroke.** A wing that pushes down is seen edge-on: with 50-60 degrees of twist the feathers point away from the camera and the wing becomes a narrow band. Without it the wing looks like a cardboard fan.
- **Toward shortens.** 20-35 degrees at the bottom of the beat bring the wrist to the lens. Perspective also lifts the wrist on the screen, so ask for an angle steeper than the one you see in the video.
- The hand comes 2-4 frames after the arm. Folding (`fold_key`) peaks at the bottom of the beat.
- Shoulders have their own path: `(u, v, scale)` per frame from the video, always behind the body: `max(depth_from_scale, body_depth + .45)`.
- Blend between bones with `blend=.45`. Smooth the table with a small gaussian so that no beat has a corner.

## Wind

- `weight` is 0 on the face and on anything that must stay attached, and 1 at the tips. `phase` grows along the strand, so the wave travels.
- Values that worked at 1 m = 1 m: hair `amp=(.075, .05, .085)`, `freq=.95`, `waves=1.1`; skirt `amp=(.10, .06, .07)`, `freq=.8`. For hair that is already drawn flying use 40 % of that: more bends the curls into folds.
- Key `Fuerza` with the beats (0.8 calm, 1.9 in the gust) and `Arrastre` with the speed.

## Room, floor, air

- `background` needs the glb from `geometry.py` and the empty plate. The plate is projected from the camera, so frame 1 is exact whatever the mesh does.
- Floor: select the vertices near the plane that `plane_fit` finds in the lower part of the picture, `split` them, `mirror_floor`.
- Feathers, petals, sparks: simulate them in the script (position, speed, push from each wing beat, slow oscillation) and key the result every two frames. Three groups look natural: a few big ones near the lens, many small ones in the hall, and some released by the beat. **Vary the depth**, not only the size: focus and parallax do the rest.
- Dust: 150 dots of 2-5 mm with emission.

## Camera and finish

- A drift of 10 cm sideways and 28 cm forward over 5 s is enough to feel the volume. More opens gaps at the edges of the painting. Add 1 cm of shake at the beat.
- Focus follows the head. Aperture from f/22 (everything sharp, like the illustration) to f/3.2 at the close-up.
- `finish(glow=.30, threshold=.8, vignette=.30, dispersion=.006, samples=48, motion_blur=.28)`. The view transform is Standard: AgX or Filmic would change the colours of the drawing.
