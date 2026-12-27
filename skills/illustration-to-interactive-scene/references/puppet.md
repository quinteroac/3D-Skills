# puppet.json

This is the intermediate Blender format, generated in build/puppet.json. Author the project using [scene.md](scene.md). `tools/blender/puppet.py` reads it and writes `name.glb` (layers, bones, blend shapes, clips) and `name.json` (drawing order and runtime parameters).

All positions are **pixels of the master drawing**, x to the right, y down. `examples/starter.py` writes source rigs and scene.json.

```json
{
 "name": "fox",
 "canvas": [1000, 1200],
 "px_per_m": 1000,
 "ground": [500, 1125],
 "fps": 30,
 "bones": {
  "root": {"at": [500, 1125]},
  "body": {"parent": "root", "at": [500, 1080], "to": [500, 720]},
  "head": {"parent": "body", "at": [500, 660], "to": [500, 420], "z": 30},
  "mouth": {"parent": "head", "at": [500, 580]}
 },
 "parts": [
  {"name": "body", "image": "layers/body.png", "bones": ["body"], "cell": 50},
  {"name": "head", "image": "layers/head.png", "bones": ["head"], "cell": 24, "relief": [{"at": [500, 470], "size": [250, 215], "height": 150}]}
 ],
 "clips": {
  "idle": {"seconds": 4, "loop": true, "tracks": [{"bone": "head", "roll": {"wave": [[1.5, 1, 0.1]]}}]}
 },
 "runtime": {}
}
```

| Field | Meaning |
|---|---|
| `canvas` | size of the master |
| `px_per_m` | pixels in one metre of the game. Height of the drawing in pixels / height of the character in metres |
| `ground` | the pixel that becomes the origin: between the feet, or the middle of the lower edge |
| `camera_distance` | optional, metres, only for the check camera in the .blend (6) |

## bones

`"name": {"parent", "at": [x, y], "to": [x, y], "z"}`. `at` is the pivot. `to` is the other end; it is only used to share the layer between bones, so give it to every bone that bends a layer with others. `z` is the depth of the pivot in pixels, positive towards the viewer, inherited from the parent.

All bones rest with their axes on the world axes. "Roll 5 degrees" means the same for every bone in every engine.

Place pivots where the body really turns: the head at the base of the skull, behind the chin; the arm at the shoulder; a lock of hair at its root.

## parts

In drawing order, **from back to front**.

| Field | Meaning |
|---|---|
| `image` | PNG from `key.py`, `patch.py` or `eyes.py`, with its JSON next to it. The JSON gives the position |
| `bones` | the bones that move it. With several, each point follows the nearest ones (at most 4) |
| `sharp` | 4 by default. Higher = more abrupt change from one bone to the next (elbow 5, hair 3) |
| `pull` | `{"bone": 1.8}`: that bone reaches further than its distance says. The skull over the hair, for example |
| `cell` | size of the mesh squares in pixels. 40 by default; 24 for hair and face, 8-10 for eyelids, 60 for the body |
| `z` | depth in pixels, positive towards the viewer |
| `relief` | `[{"at", "size": [rx, ry], "height"}]`: an ellipsoid that swells the layer towards the viewer. Negative = hollow, for the back hair |
| `shapes` | blend shapes, see below |
| `move` | `[dx, dy]` correction in pixels |

Give the same `relief` to everything on the head: face, eyes, mouth, brows. If they differ, they slide over each other when the head turns. The front hair takes a larger height so that it stays in front.

Layer names and bone names may repeat here: in the file the layers are called `layer_<name>`.

### shapes

`"shapes": {"blink": {"from": [curve, curve...], "to": [curve, curve...], "drawn": 0}}`. Each curve is a line of points `[x, y]`, from top to bottom; the layer moves the way the curves move. `drawn` tells which end is the picture: 0 = the drawing is `from`, 1 = the drawing is `to` (an eyelid is drawn closed). `eyes.py` writes these curves in `eyes.json`.

## clips

`"name": {"seconds", "loop", "quiet", "tracks": [...], "shapes": {...}, "variants": {...}}`

A track is `{"bone": "head" or ["a", "b"], channel: value, ...}`.

| Channel | Unit | Positive |
|---|---|---|
| `x`, `y`, `z` | pixels | right, down, towards the viewer |
| `roll` | degrees | clockwise on screen |
| `yaw` | degrees | turns to the right of the picture |
| `pitch` | degrees | nods down |
| `sx`, `sy` | factor | 1 = as drawn |

A value is a number, or:

- `{"wave": [[amplitude, cycles, phase]]}`: `amplitude * sin(2 pi (cycles * t / seconds + phase))`. Cycles must be whole; the phase goes from 0 to 1. Several waves add up. Two waves of 1 and 2 cycles look less mechanical than one.
- `{"keys": [[second, value], ...]}` with soft starts and stops. `"ease": false` = straight lines, `"step": true` = only the first and last values.
- `"base"`: added to both. For `sx` and `sy` write `{"base": 1, "wave": [[0.008, 1, 0]]}`.

`shapes` moves blend shapes: `{"blink": {"keys": [[0, 0], [1.1, 0], [1.4, 1]]}}`.

`variants` changes the picture shown: `{"cat_eyes": [[0, "open"], [0.7, "shut"], [4.2, "open"]]}`. While this clip plays, that group belongs to it. A mouth shape goes in `shapes`, like the blink: `{"mouth_round": {"keys": [[0, 0], [1.3, .7], [2.7, .7], [3.2, 0]]}}`. Use it for a sip, not for a caress.

`"quiet": true`: while the gesture plays, the head follows the gaze only at a quarter. Without it the cup misses the mouth when the player points to a corner.

## runtime

What the game code needs. It is copied into `name.json`.

| Field | Format |
|---|---|
| `look.turn` | `[{"bone", "yaw", "pitch", "roll"}]`: degrees when looking at the edge (1). Head 11, 7; neck 2; chest 3 |
| `look.move` | `[{"bone": "iris_l", "x": 15, "y": 9}]`: pixels |
| `blinks` | `[{"shape": "blink", "every": [2.2, 5.5], "close": .07, "hold": .04, "open": .14}]`, or `{"variant": "cat_eyes", "to": "closed", "every": [3, 8]}` |
| `variants` | `{"cat_eyes": {"open": "cat_eyes_open", "shut": "cat_eyes_shut"}}`: group -> name -> bone. Only one bone of the group is shown; the first is the resting one |
| `talk` | `{"open": "mouth_open", "wide": "mouth_wide", "round": "mouth_round", "amount": .55, "syllable": .22}`: the blend shapes of `mouth.py`, how far the mouth opens when speaking (1 = as wide as the shape goes) and the seconds of a syllable. For characters with drawn mouths (pixel art, very simple ones): `{"variant": "mouth", "map": {"closed", "a", "e", "i", "o", "u"}}` -> names of that group of variants |
| `faceBones` | `[{"value": "brows", "bone": "brow_l", "x", "y", "roll"}]`: how much each expression value moves a bone |
| `expressions` | `{"sad": {"values": {"sorrow": 1, "blink": .3, "mouth_sad": 1}}}`. A value is a name from `faceBones` or a blend shape. The first expression is the resting one |
| `springs` | `[{"bones": ["lock_1", "lock_2"], "tip": [dx, dy], "stiffness": 60, "drag": 5, "limit": 12, "wind": 1.6}]`: chain from root to tip; `tip` is where the last bone ends, from its pivot |

Springs: stiffness 140 for a fringe, 60 for locks, 45 for long hair. `limit` in degrees keeps the hair from leaving the head.

**Variants are bones** with scale 1 or 0.001. That is why any engine that plays glTF clips can change them, without materials or special code.
