# Problems that really happened, and their fixes

| Symptom | Cause | Fix |
|---|---|---|
| Half of the frames of the finished video are empty, and the render said that all went well | several browsers share the graphics memory, and one of them lost its own | the engine already draws in ordinary memory, notices it and draws again. `check.py` counts them; if there are any, `film render --workers 2` |
| The walk trembles | rendered at 30 frames per second | `film render --fps 24` |
| The feet slide | `speed` written by hand, or a cycle that is not the real one | without `speed`; look at `capas/<name>.jpg`; `loop.py --period 30` with the number of frames that you count |
| `loop.py` finds two walks instead of one | the video is regular, and two cycles also fit | `--period` with half |
| "some frames will be repeated or skipped" | the walk and the film have different tempos | the `bpm` that `build` proposes; up to 5 % away it is not noticed |
| The character gives a small jump once per cycle | the cycle has a frame that H3 left out | `loop.py --start` somewhere else: it says from which frame it took it |
| Colours washed out by the video | it always happens with flat pale inks | `--line` and `--fill` in a doodle of two inks; in a painted drawing, `cutouts.py --lift` for the scenery too, so that they match |
| Something green became grey (a palm tree, a leaf) | green over green: the tool removes the reflection of the screen | ask for that sheet on magenta, `#FF00FF` |
| A green rim | the margin took the edge of the drawing | larger `--halo`, or `--halo 0` and look at it over its scene |
| Two things came out as one, or one as two | they touch, or it has loose parts | `--names` in the order that is seen; `--least`; ask again "with wide green gaps between them" |
| The red things shout | saturated colour next to pastel | `cutouts.py things … --lift .42` |
| A tree hides the character | it is in front | it goes before `"actor"` in the list; what goes in front, low and seldom |
| The branch floats in the air | it does not touch any edge | `pin` at its end and `x`, `y` on the edge of the picture; let it leave the frame |
| Petals or notes over the face | they start there | `x`, `y` of the burst to one side; `notes` with another `x` |
| A thing is never seen, or leaves at once | the ground moves thousands of pixels | see "Depth" in film.md: `x` ≈ the ground that has gone by × its depth |
| Two houses of the same colour, one behind the other, look like one | there is no air between them | another `depth`, `alpha` 0.6 in the far one, `--ink "#4f4f5c"` |
| Rows of identical strokes on the ground | `marks` too regular | several `y`, `scatter` 60, `size`, two colours |
| OpenFilm: "drew differently" for the same t | something remembers the frame before: a colour that was not set, `Math.random()`, a counter | everything from `t`; `kit.rnd(n)` |
| The browser runs out of memory with a long clip | all the frames decoded at once | the engine decodes them when they are needed; do the same in `scenes.js` |
| ASCII with hardly any characters | a clear drawing | `gain` 2 to 4, `gamma` .8; with a dark picture, `invert` 0 |
| An unreadable text | the look eats it | `"sharp": true` |
| The song leaves the steps little by little | it is at 97.4 and not at 96 | `take.py fit` |
| An instrument is out of tune with the song | the song was made slower | keep the `.json` of `take.py` next to it; for a song of another origin, `"tune": {"cents": -25}` |
| The added chords clash | the third of the chord is not that of the song | chords with 5: `E5` |
| OpenFilm complains about two sounds on one track | they overlap | the four tracks of `score.py` are one file each: put your own in `sounds`, not in film.html |
| `compose.py`: "write .flac, .mp3 or .opus" | ComfyUI does not save .wav | `--out musica/toma.flac` |
| It crackles in the video, and not in the wav | the compression of the video pushes the peaks up | `score.py` leaves 3 dB; if you change the mix in Studio, leave them too |
| `no known kind`, `is not a word` | a typing mistake in film.json | the message lists the good ones |
| film.html does not change after `build` | it is yours from the first time | `build --html` writes it again; what was edited in Studio is lost |
| Flashes | more than three changes of light in a second, over a quarter of the picture | glitches with `amount` .5, or longer; do not alternate a dark scene with a clear one |
