# portrait.json

One file describes the whole portrait. `tools/blender/portrait.py` reads it and writes the `.blend` and a small `.json` with the length, the blinks and the music, which `render.py` and `check.py` use.

All positions are **pixels of the drawing** (`canvas`), x to the right, y down. `z` is depth in pixels, positive towards the viewer. Paths are relative to the file. `examples/starter.py` writes a complete one.

```json
{
 "name": "fox", "canvas": [1000, 1250], "fps": 30, "seconds": 12, "seed": 4,
 "scenery":  [{"name": "night", "image": "capas/night.png", "z": -1500}],
 "bones":    {"body": {"at": [500, 1180], "to": [500, 760]}, "head": {"parent": "body", "at": [500, 660], "to": [500, 420]}},
 "parts":    [{"name": "body", "image": "capas/body.png", "bones": ["body"]}, {"name": "head", "image": "capas/head.png", "bones": ["head"]}],
 "breath":   {"period": 4},
 "blinks":   [{"shape": "blink", "every": [2.2, 4.8]}],
 "tracks":   [{"bone": "body", "y": {"follow": [["breath", -4]]}, "sx": {"base": 1, "follow": [["breath", 0.014]]}}],
 "elements": [{"type": "flame", "after": "candle", "at": [250, 962], "size": [70, 128]}],
 "camera":   {"x": {"swing": [[14, 12]]}}
}
```

| Field | Meaning |
|---|---|
| `seconds` | length. Without music 12 is a good loop: three breaths and three or four blinks, and the repetition is not noticed. With music, that of the song |
| `loop` | true without music, false with it. With a piece from `music.py loop`, write `true` |
| `seed` | another number, other blinks, looks and twitches |
| `music` | `{"file": "musica/song.mp3", "analysis": "musica/song.json", "start": 0}`: `start` = the second of the song where the portrait begins |
| `sound` | a score for `sound.py`, or the name of its file: rain, fire, wind, bells... made by code, in seconds. Length and loop are those of the portrait. `"at"` also takes `"breaths"` and `"blinks"`. With `music`, the song goes inside, 10 dB over the rest: `"with"` changes it. See [sound.md](sound.md) |
| `puppet` | the `puppet.json` of a character made with `illustration-to-game-character`: brings `bones`, `parts`, `springs`, `blinks` and `variants`. What is written here is added or wins. `without`: layers left out. `change_parts`: `[{"name": "cup", "z": 200}]` |
| `show` | which drawing of a group of variants is seen: `{"eyes": "happy"}` or `{"eyes": [[0, "open"], [6, "happy"], [9, "open"]]}` |
| `shapes` | blend shapes: `{"mouth_smile": 0.25}`, or a value that moves |
| `finish` | `{"glow": 0.3, "vignette": 0.3}`: both move the picture away from the drawing. Empty by default |

## Values

Every number that can move is a number, or a mapping whose entries are **added together**:

| | |
|---|---|
| `"base": 1` | what it is at rest. For `sx`, `sy`, `gain` and `strength` it is almost always needed |
| `"swing": [[amplitude, seconds, phase]]` | a soft wave. The period is adjusted so that a whole number fits in the loop. Phase from 0 to 1 |
| `"noise": [[amplitude, seconds, seed]]` | irregular, one change about every so many seconds: flames 0.4, wind 3, sun between leaves 4 |
| `"twitch": [[amplitude, every, length, seed]]` | now and then, a quick shake: `[[-12, 5, 0.45, 1]]` for the ear of a cat |
| `"keys": [[second, value], ...]` | soft steps. In a loop, the first and the last value must be equal |
| `"follow": [[signal, amount, lag]]` | `breath`, `blink`, and with music `beat`, `bar`, `sway`, `lean`, `hit`, `low`, `mid`, `high`, `energy`, `section`, `voice`: see music.md |

Give each part another phase or a small lag (0.1 to 0.25 s): chest, then neck, then head, then hair.

## Breath, blinks, looks

`breath`: `period` (4 s; 2.4 for a cat, by its own `swing`), `vary` (0.12: no two breaths are alike), `on_beat` (true: with music, a breath takes a whole number of beats).

The signal goes from 0, empty, to 1, full. What worked for a character of 2 700 pixels, half body:

```json
{"bone": "chest",    "y": {"follow": [["breath", -9]]}, "sx": {"base": 1, "follow": [["breath", 0.012]]}, "sy": {"base": 1, "follow": [["breath", 0.008]]}},
{"bone": "neck",     "y": {"follow": [["breath", 12]]}},
{"bone": "head",     "pitch": {"follow": [["breath", -0.3, 0.25]]}},
{"bone": "shoulder", "y": {"follow": [["breath", -2, 0.1]]}}
```

The neck goes **down** while the chest goes up: the chest carries it and also stretches, so without this the head rises more than the shoulders. A hand that rests on something that does not breathe with her needs the opposite movement too.

`blinks`: a list; each with `shape` (the lids of `eyes.py`) or `variant` and `to` (drawn eyes). `every` [shortest, longest], or `at` [seconds] to choose them; `double` 0.15; `close` 0.07, `hold` 0.04, `open` 0.15 seconds. The signal `blink`, 0 open to 1 closed, can be followed by anything: `"opacity": {"base": 1.6, "follow": [["blink", -1.6]]}` on the open lashes makes them give way to the drawn closed ones, for lashes too thick to be bent.

`gaze`: `{"bones": ["iris_l", "iris_r"], "x": 7, "y": 4, "every": [2.8, 4.5]}`: small jumps that prefer to happen during a blink, and always come back. The iris covers its opening for some 15 pixels in a face of 700; stay well under.

## bones, parts, springs

They are those of `puppet.json`, with the same names:

- A bone: `parent`, `at` (the pivot), `to` (the other end, only used to share a layer between several bones), `z`. All bones rest with their axes on the world axes.
- A layer: `image` with its JSON next to it, `bones`, `cell` (size of the mesh: 24 for face and hair, 8 to 10 for lids, 40 to 60 for the rest), `z`, `relief`, `sharp`, `pull`, `shapes`, `move`, `opacity`, `reveal`. In drawing order, **from back to front**. A layer without bones stays still.
- `reveal` uncovers a layer little by little, in the order of a grey picture of the same size, black first: `{"map": "capas/order.png", "value": {"keys": [[23, 0], [27, 1]], "ease": false}, "soft": 0.04}`. For letters that write themselves: draw each word with a script font, give every pixel its place along the slant of the letter (16 bits, so that it goes smoothly), one map per word, and put a blurred copy below as a halo with `soft` 0.09. A `glow` on a bone that follows the ink makes the light that writes. A halo needs one big `cell` (4000): small ones cut its faint edge in steps.
- `relief`: `[{"at": [x, y], "size": [rx, ry], "height": 150}]`. The same one for everything on the head.
- A track: `bone` (one or a list), and `x`, `y`, `z` in pixels, `roll` (positive clockwise), `yaw`, `pitch` in degrees, `sx`, `sy`. Several tracks of one bone add up.
- A spring: `{"bones": ["lock_1", "lock_2"], "tip": [dx, dy], "stiffness": 60, "drag": 5, "limit": 12, "wind": 1.6, "kick": [["bar", 5]]}`. `tip` = where the last bone ends, from its pivot. Stiffness 140 for a fringe, 60 for locks, 45 for long hair. `kick`: a push of so many degrees with a signal. The physics is played until the loop repeats itself, and written down.
- `wind`: `{"strength": value, "seconds": 3.2}`: the air that all the springs feel.

## scenery

Layers behind the character, from back to front, with their real distance in `z`. A picture that fills the canvas goes on past the edges, mirrored, so the camera can slide. If you have more background than canvas, use it: a JSON next to the picture with a box that starts before 0.

`"depth": "capas/garden_depth.png", "near": -300, "far": -4200` gives it the relief of `geometry.py`.

## elements

`after` = the layer it is drawn on top of; by default, everything. `bone` = moves with it. `z` as the layers.

| `type` | Fields |
|---|---|
| `particles` | `shape`: `petal`, `leaf`, `snow`, `rain`, `dot`, `spark`, `star`, `heart`, each with its own habits; or `image`: any PNG. `count`, `area` [x0, y0, x1, y1] where they are born, `z` [far, near], `size` [small, large], `life` seconds, `velocity` [x, y] per second, `sway` [pixels, seconds], `spin`, `tumble`, `colors`, `opacity`, `amount` (1 = all of them), `speed`, `add` (light instead of paint) |
| `steam` | `at` = where it leaves, `size` [width, height], `strength`, `speed`, `sway`, `color`, `angle` in degrees, clockwise, when the air carries it: -60 goes to the left. Over something light it is hardly seen: 0.8, or a darker colour |
| `flame` | `at` = the wick, `size`, `strength`, `colors` [edge, middle, heart], `speed`, `sway` |
| `glow` | a halo: `at` = centre, `size` across, `color`, `strength`, `fall` |
| `light` | lights the layers themselves: `at`, `radius`, `color`, `strength`; `parts`: only those; `not`: all but those. With `flame` and `glow` in the same place it makes a candle |
| `wind` | `part`, `from` = the fixed end, `to` = the loose one, `amount` in pixels, `seconds`, `waves`, `axis` [x, y]: how much it moves each way, [1, 0.3] by default; a scarf that flies sideways moves in y: [0.1, 1] |
| `ripple` | `part`, `amount` pixels, `size` of the waves (number or [x, y]; water: wide and low), `seconds`, `grow`: `up`, `down`, `left`, `right`, `all` (where it moves more), `rise` pixels per second for flames, `mask`: a grey picture, white = moves |
| `shine` | a band of light that crosses `part`: `every` or `at`, `length`, `angle`, `width`, `strength`, `color` |
| `brightness` | `part`, `gain`: neon, screens, windows. `{"base": 1, "noise": [[0.1, 0.3]]}` |
| `scroll` | `part`, `times` [x, y]: how many times it passes by in one loop. Mirrored so that no seam shows; `"mirror": false` if the picture already repeats |
| `flipbook` | `parts`: layers that take turns, `every` seconds each |

**Who is in front.** Particles stand at their real `z`: below -200 they pass behind the character and in front of the scenery whose `z` is lower; above 200, in front of everything.

## camera

`x`, `y` in pixels, `zoom` around `focus` [x, y]. It slides without turning, so what is at `z` 0 stays in place and the background moves. 15 to 40 pixels in 12 seconds. With `zoom` below 1 the edges of the scenery can show. `distance` (3 = three times the height of the picture): smaller gives more depth.
