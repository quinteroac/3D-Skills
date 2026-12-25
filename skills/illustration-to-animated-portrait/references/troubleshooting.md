# Problems that really happened, and their fixes

| Symptom | Cause | Fix |
|---|---|---|
| The head rises more than the shoulders when breathing | the chest carries the neck and also stretches | a track on the neck with the opposite sign, larger than that of the chest |
| A dark line over the open eye | the closed lid, rolled up, is in front of the face | put the lids **before** the face in `parts` if the face has holes for the eyes; with the layers of `eyes.py`, after it, as in the example |
| An eye looks clouded | steam in front of the face | less height in `size`: it fades out before the eyes |
| Steam that is not seen | it leaves from the wrong place, or it is white over white | read the opening of the cup with `grid.py --px`; `strength` 0.8 |
| A stain on the cheek for a moment | a petal or a speck passes in front of the face | `z` below -200, or an `area` from which they do not cross the face |
| `check.py` says that at rest it is not the drawing | the reference is another version of the drawing, or some layers were redrawn differently | look at both pictures; use as `reference` the drawing from which the layers were made |
| `check.py`: a row of the plan does not move | the box is elsewhere, or the movement is too small to be seen | open the video there; correct the box or the amount |
| `there is no signal`, `unknown word in a value` | a name that does not exist | the message lists those that do |
| The video crackles in the loud parts | the song has peaks at 0 dB or above, and the video compression pushes them further | `render.py` turns it down when it finds them; if it still crackles, the song itself is like that |
| "came out flat", or Blender stops halfway | the video memory is taken: ComfyUI is working, or another program | wait for ComfyUI to finish (idle, `render.py` frees it), and `--jobs 1` if it goes on |
| `check.py`: sudden changes; the background turns grey for some frames | the same: with little video memory Blender leaves out a texture and says nothing | free the memory and render again. `render.py` warns when there is little left |
| The model does not remove the loose pieces (locks, a braid, the end of a scarf), or it returns the figure with a dotted pattern | too many things at once over green | use its picture only for the shape: take the transparency from it and the colours from the drawing, and cut each piece with a polygon read on `grid.py`. What hides behind a piece that moves a few pixels is enough with the nearest colour |
| The fine bright hairs at the edge disappear | the cut-out loses lines of one or two pixels | add them again: what is thin and lighter than its surroundings in the drawing, only in those strips |
| A lock comes off the collar it goes behind | it hangs from one end only | give it three bones, the two at the ends still, and move only the middle one |
| The colour of the hair changes when the snow is removed | the prompt named a colour ("orange") | name no colour, or the exact one; and take from the new picture only the places where there was snow |
| White rim around the eye, or a piece of brow in the lid | the eyeball is almost as dark as the skin, or there is hair in front | `eyes.py --opening` and `--iris` with the outlines drawn by hand, `--each` if the head is in perspective |
| Thick lashes become a blot when they close | they are bent too much | `opacity` with the signal `blink`: see portrait.md |
| The background shows its end | the camera slides more than the margin | less `x`, or a background larger than the canvas |
| A hand slides over what it touches | one breathes and the other does not | give the hand the opposite movement, or hang both from the same bone |
| The white lines of `song.png` are not on the strong beat | the guess was wrong | `--first-bar`, `--bpm` |

About the drawings and the cut-outs (parts that come back larger, second sleeves, green edges, ghosts of a brow), the table of `illustration-to-game-character` applies word for word.
