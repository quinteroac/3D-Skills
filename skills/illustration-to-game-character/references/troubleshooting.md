# Problems that really happened, and their fixes

## Drawings

| Symptom | Cause | Fix |
|---|---|---|
| An isolated part comes back bigger and centred | it was small on a large canvas | `zoom.py cut` first, edit the enlarged area, `--place` when cutting it out |
| The arm comes back with a second sleeve, or with part of the body | the text does not say which piece clearly enough | rough cut-out with `mask.py --keep` as `<Picture 1>` |
| The new layer looks like a cartoon next to the others | the edit only saw a fragment and words such as "clean line art" | add the master as `<Picture 2>` and ask for its style |
| The forearm slides over the upper arm when it bends | both in one layer | two layers, forearm with a rounded end, more depth (`z`) |
| The back hair shows over the head like a second outline | its crown is higher than that of the front hair | `mask.py --drop` of the crown |

## Cut-outs

| Symptom | Cause | Fix |
|---|---|---|
| A loose strand floats over the clothes | a leftover joined to the hair by almost transparent pixels | `mask.py layer.png layer.png --drop "..."` |
| White rim under the closed eye | the lid does not cover the whole hole | already solved in `eyes.py`: the lid covers it all |
| White rim around the open eye, or a piece of brow in the lid | the eyeball is almost as dark as the skin, or there is hair in front | `eyes.py --opening` and `--iris` with the outlines drawn by hand, `--each` if the head is in perspective |
| Half of the closed lash is missing | the closed picture has a thick or sloping line | check the picture of `eyes.py --sheet`; ask for one single continuous line |
| A ghost of the eyebrow behind the moving one | `--plain` still has brows | `plain` has neither mouth nor brows |
| The patch shows its edge | the variant is not the same drawing around the change | `patch.py` aligns and tints it; if the shift it prints is over 2 px, make the picture again |

## Rig and export

| Symptom | Cause | Fix |
|---|---|---|
| Invisible or misplaced layer in the engine | a layer and a bone with the same name: engines rename one | the tool calls layers `layer_<name>`; use the names of `order` |
| Black layers | the picture was in the emissive channel | the tool moves it to the base colour and marks it unlit |
| The eyes are closed from the start | Blender adds blend shapes at 1 | the tool sets them to 0; `check.py` verifies it |
| A clip loses its blink | blend shapes of a clip only leave Blender if they are in an NLA track | the tool makes one muted track per clip |
| The loop jumps | a wave with 1.5 cycles | whole cycles; the tool refuses the others |
| The talking mouth is unsettling, or looks like another person's | one realistic drawing per vowel, with lips and teeth, on a face of thin lines | one mouth that changes shape, `mouth.py` |
| The mouth moves too fast | it changes with every letter of the text | `talk.syllable`: one opening every .22 s; longer = calmer. `talk.amount` for how far it opens |
| The mouth opens empty in Godot | the importer throws away triangles that have no height at rest | `mouth.py` leaves them .05 px; do the same in a mesh of your own |
| Tips of the open lashes over the laughing eyes | the lashes hang from the head, or the brow patch took one along | their bone = the one of the open eyes; `patch.py --biggest` for the brow |
| The character does not move its mouth while a gesture plays | the clip holds the mouth | remove it from the clip unless the gesture needs it |
| The cup misses the mouth when the player points to a corner | the head follows the gaze during the gesture | `"quiet": true` in the clip |
| Thin transparent layers look darker | three.js draws both sides of transparent double-sided materials | `forceSinglePass` (already in `puppet.js`) |

## Scenery and page

| Symptom | Cause | Fix |
|---|---|---|
| Stairs and holes in thin objects (bench, fence) | a depth mesh cannot represent them | object alone on green, as a card in `scenery.py` |
| The outline of near bushes or flowers smears | the mesh is stretched between near and far, seen from beside the painter's viewpoint; a finer mesh does not help | the bush as a card, cut by difference with `patch.py` |
| A whole layer disappears for one single picture, at random | canvas `antialias: true` with Chrome on NVIDIA (driver 595, Linux): 26 of 3000 pictures; without it, 0 of 6000 | already off in `demo.js`. Keep it off in your own page: the drawings have soft edges of their own |
| Holes with the colour of the sky when the camera moves | the mesh is cut at depth jumps | `geometry.py --edge 0` for dialogue scenes, where the camera moves a few centimetres |
| The text box hides the hand or the pet | the camera frames the character as in the drawing | lower the camera; the cut edge of the drawing goes behind the box |
| On a phone the lower edge of the drawing appears | the view opens in both directions | `minAspect`: the view opens only upwards |
| `shot.py` says "the page did not finish" | an error in the page, or a computer without graphics card and a very large size | read the errors it prints; smaller `--size`, or `--gpu` |

## ComfyUI

| Symptom | Cause | Fix |
|---|---|---|
| Blender or the browser run out of video memory | ComfyUI keeps its models loaded | `python3 tools/comfy.py free` when its queue is empty |
| A quick edit waits behind a long batch | one queue | `COMFY_FRONT=1` before the command |
