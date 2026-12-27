# Problems that really happened, and their fixes

## Video

| Symptom | Cause | Fix |
|---|---|---|
| The dress opens at the neck or changes on the way | only the first frame is pinned, or the prompt does not say how the garment closes | last frame + one guide frame that follow the item list; name the closure in the prompt and add "unchanged for the whole video" |
| The movement stops around the guide frame | the guide sits where the character should be moving fast | move it (`0.8` -> `0.67`), or make the last frame a tighter crop so there is distance left |
| The smile looks friendly | "sadistic" without its parts | describe eyes, corners of the mouth, fangs and chin |
| Same prompt, long waits | several jobs in the ComfyUI queue | `COMFY_FRONT=1` puts the next job first |

## Cut-outs

| Symptom | Cause | Fix |
|---|---|---|
| Green veil near the borders of the picture | the generated green is darker there | `key.py` already estimates the green by areas. If it still shows, lower `--high` |
| Olive edge on red parts | green mixed with crimson | `key.py` limits the green of the edge to the mean of red and blue |
| Sleeve slivers in the `frente` layer | the layer was computed as a plain difference with the body | `front.py` decides each pixel by its likeness to head or body. Both must come from edits of the same pose, with `--like` |
| The layers do not line up | cut with different boxes | `key.py ... --like capas/pose_a.json` for every part of that pose |
| A stray highlight after changing the mouth | rest of the previous expression | small local retouch: `examples/demonia-alada/scripts/retoque_sonrisa.py` |
| `layers.py` loses horns or tails and lightens the ears | See-Through only knows human parts, and expects light skin | use the edits of stage 4 for those characters |

## Scene

| Symptom | Cause | Fix |
|---|---|---|
| A render that crawls (80 s a frame instead of 3), "came out flat", or Blender crashes | no video memory: ComfyUI keeps its models loaded, or is working | `render.py` frees it if ComfyUI is idle. If not, wait for its queue to be empty, use fewer `--jobs`, and repeat the same command: it goes on where it was |
| A frame has to be black or white on purpose, and the render stops | `safe.py` takes a flat frame for a failure, unless the shot was fading | `--blank-ok` at the end of the `render.py` command |
| Double edge on a table or an eave when the camera comes closer | the closed copy of the background repeats the thing in front | `background(..., behind="capas/detras.png")`, the plate without it |
| The camera of `signals.py` follows the character | no clean plate to compare with | `"plate"` in `medir.json`, with the same framing as the video |
| A painted lamp gets grey instead of going off | its box is too small, or `amount` under 1 | a box a little larger than its glow, `power=1.15` |
| `make` says "no moment to sound at" | the measure has no hits, swings or lights in that stretch | look at the picture that `hear` or `signals.py` wrote; write the frames by hand |
| The character jumps from one drawing to the next, as if the shot had cuts | too few drawings, or each one only moves as a block | a drawing every 10-14 frames and `flow.py` + `kit25.Motion`. `cuts.py` tells where it still happens |
| Flash or change of tone at a pose change | the redrawn poses are brighter than the video | `relight.py` for each redrawn pose, `Motion.light` in the scene |
| Two arms, two mouths or see-through body at a pose change | both drawings half transparent at the same time, or without the same shape | `flow.py`, and `Motion.fade`: the new pose goes to full opacity before the old one fades |
| Hair or legs stretch into long lines or spikes in a morph | a landmark that cannot really move there (hidden foot, hair drawn in another direction) | take that landmark out of that pair, only in the direction that breaks |
| Hair curls fold like cardboard | wind too strong for a drawing that already flies | 40 % of the amplitude and less `stream` |
| The wing does not reach the angle in the table | local rotations chained by hand | `aim`, with absolute angles |
| The downstroke looks like a flat fan | the wing always faces the camera | twist 50-60 degrees, `fold_key` at the bottom |
| The floor reflects nothing | something opaque right under the floor | `mirror_floor(room, mask, ...)` opens the closed copy of the background. Check it by hiding the object `Reflejo` and comparing |
| Red windows look orange | extra light clips the red channel | the `glow` of `Mat` adds almost no green. Match the plate with `tint.py` first |
| Grey, washed colours | AgX or Filmic view transform | `Stage` sets Standard. Do not change it |
| White lines in the background when the camera moves | depth jumps of the painted geometry | `background(..., closed=1.012)`, and `behind=` for a long travel |
| Limbs go through the body near the end | shoulder at the same depth as the body | keep it behind: `max(depth, body_depth + .45)` |

## Blender 5.3

- Geometry nodes inputs are at `modifier.properties.inputs.<identifier>.value`. `modifier["Socket_2"] = x` fails with "id properties not supported". `kit25.set_input` handles both.
- F-curves live in `action.layers[].strips[].channelbags[].fcurves`: `kit25.curves(target)`.
- The compositor is a node group: `scene.compositing_node_group`.
- Snap packages of Blender cannot read every folder. Keep the project inside your home folder.
- Blender's Python has numpy but no scipy or Pillow. Everything that needs them runs outside, with `uv`.
