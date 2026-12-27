# Troubleshooting

All of these happened while the method was developed.

| Symptom | Cause | Fix |
|---|---|---|
| The hat or garment changes shape at the back of the video | Nothing fixes the back between first and last frame | Generate a back keyframe and pass `--guide 0.5=ref/back.png` |
| The turn ends early or starts late | H3 eases in and out | Normal. `views.py` measures the angle per frame; use `--orbit-keys vistas/views.json` to compare |
| Hands or hat are cut off in the turn | No margin in the keyframe | `flatten.py --scale .92`, or less |
| An edit removed something else too | Image edits affect nearby items | Restore it with another edit, naming what must stay |
| `H3 needs width and height in multiples of 32` | Size grid | 768x1344, 480x832, 1536x2688 |
| Requested frames are rounded up | H3 uses 17k + 5 frames | 124 = 5 s, 90, 107, 141... |
| A side view is not a true profile | Arms are not symmetrical in the video | `views.py --frames front=..,left=..,back=..,right=..` |
| The scan is a blob or has two fronts | Views with different scale or wrong order | Use the four files written by `views.py`; "left" = nose towards the left edge |
| Blank or ghostly Blender render, no error, or "came out flat" | ComfyUI holds the video memory | `python3 tools/comfy.py free`; fewer `--jobs`; repeat the same `render.py`, it keeps the good frames. `--blank-ok` if the frame has to be empty |
| `No module named numpy` | System Python | Run the tool with `uv run -q --script` |
| Dark smears around the face texture | Lash or outline pixels stretched outwards | `faceplate.py` skips ink; check that the plate has no hair or shadow on the skin |
| Tail twists or flips at its highest point | Frames computed from a fixed up vector | `transport()` |
| Square ends of hair locks under the hat | The path starts at the brim | Start it higher and further in; check that it does not come through the hat |
| Accent strands appear in patches | They sink into the strand below | Lift them 5-8 mm |
| Seams look like thick bars | The outline inflates them | Smaller seam radius |
| A badge has spikes or holes | Its outline crosses the edge of the surface below | `medal()` + `put()` instead of `badge()` |
| `could not be bound` | Proxy with overlapping or degenerate faces | Clean closed grid, no repeated points |
| Hair and skirt look like plastic | Pin weights of .3 or more | See the table in physics.md |
| Tails stretch like rubber in the turn | Pin weights under .1, low tension | Raise both |
| The skirt is dragged or stretched away from the turn | A hand crosses it | Intermediate arm pose |
| Physics missing after changing keys | Old bake | Bake again |
| Output lines missing after a bake | Blender's progress text has no line break | Print a line break first, and search without `^` |

**Files with the same name in ComfyUI.** ComfyUI overwrites uploads by name. `comfy.py` puts them in `input/character-turntable/` with a name derived from the content, so nothing of the user's can be replaced. Keep that if you write another client.
