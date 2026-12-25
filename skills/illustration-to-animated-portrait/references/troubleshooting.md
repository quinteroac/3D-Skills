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
| Blank frames, or Blender stops halfway | the video memory is taken by a model loaded in ComfyUI | `python3 tools/comfy.py free`, and `--jobs 1` if it goes on |
| The background shows its end | the camera slides more than the margin | less `x`, or a background larger than the canvas |
| A hand slides over what it touches | one breathes and the other does not | give the hand the opposite movement, or hang both from the same bone |
| The white lines of `song.png` are not on the strong beat | the guess was wrong | `--first-bar`, `--bpm` |

About the drawings and the cut-outs (parts that come back larger, second sleeves, green edges, ghosts of a brow), the table of `illustration-to-game-character` applies word for word.
