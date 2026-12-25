# Using the character in a game

The game receives two files: `name.glb` (everything drawn and animated) and `name.json` (what to do with it). The scenery is a third one.

Order of work in every frame, in any engine:

1. the clip that is playing;
2. on top of it, gaze, blink, mouth and expression;
3. on top of everything, the springs of the hair.

Layers do not write depth. They are drawn in the order of `name.json` (`order`, from back to front) and they do test their depth against the scenery, so the character can stand behind a table.

## Web (three.js)

```js
import { Puppet } from './puppet.js';
const girl = await Puppet.load('name.glb', 'name.json');
scene.add(girl.group);
// in the loop
girl.update(dt);
```

| Call | What it does |
|---|---|
| `lookAt(x, y)` | -1..1, right and up positive. The eyes arrive first, then the head |
| `expression('smile')` | brows, eyes and mouth, with a soft change |
| `say(text, lettersPerSecond)` | the mouth speaks the text; returns the seconds. Call it together with the typewriter effect. It opens once per syllable at the pace of a person (3 to 4 times a second) even if the text is written faster, half closes between syllables and closes at commas, stops and m, b, p |
| `level(v)` | instead of `say`: loudness 0..1 of a voice track, in every frame. `hush()` closes the mouth |
| `play('sip', fade)` | plays a clip; when a gesture ends it returns to the loop and sends the event `finished` |
| `set('cat_eyes', 'shut')` | shows one variant of a group |
| `force = { mouth_open: .5 }` | holds blend shapes from the game; `{}` lets go |
| `offset.head = {roll: 5, x: 0}` | anything the game wants to add, for example leaning when the player moves an object |
| `bones.hand` | a three.js object: attach a prop to it, or project it to know where to click |
| `wind`, `springsOn` | hair |

Create the `WebGLRenderer` with `antialias: false`: the layers already have soft edges, and with it some drivers lose a layer now and then.

`demo.js` is a small visual novel built on it. After changing `puppet.js` or `demo.js`, pack them again: the commands are at the top of `tools/web/page.py`. The packed file includes three.js (MIT licence, its notice is kept inside).

## Godot 4

```
python3 tools/godot/project.py scripts/scene.json --puppet export/name --background export/scenery.glb --out export/godot
godot --path export/godot
```

For your own game copy `puppet.gd`, `puppet.glb` and `puppet.json`:

```gdscript
var girl := Puppet.new()
add_child(girl)
girl.setup("res://puppet.glb", "res://puppet.json")
girl.look = Vector2(0.4, 0.1)
girl.expression("smile")
girl.say("Hello", 28)
girl.play("sip")
girl.set_variant("cat_eyes", "shut")
girl.clip_finished.connect(func(clip): print(clip))
```

`voice` (0..1), `offsets`, `wind` and `springs_on` work as on the web. For a 2D game put it in a `SubViewport` with a transparent background and show its texture in a `TextureRect`. Tested with Godot 4.8, compatibility renderer. For a build, set texture compression to VRAM in the import tab of the .glb: a quarter of the memory.

The demo project frames a wide screen. The web demo also adapts to tall ones; copy the arithmetic of `size()` in `demo.js` if you need it.

## Unity, Unreal and others with glTF (not tested here)

Bones, skin, clips and the blend shape `blink` are plain glTF 2.0, so an importer shows the character and plays its clips. To do by hand:

- **Textures are WebP** (`EXT_texture_webp`). If the importer does not read it, export with `puppet.py ... --images png`.
- **Material**: unlit, transparent, no depth write, both sides.
- **Order**: set the sorting order of each layer from `order` in the .json.
- **Behaviour**: port `puppet.js`. It is 110 lines without dependencies on the renderer beyond vectors and quaternions; `puppet.gd` is the same thing already ported once.

## Ren'Py and engines that show pictures or video (engine not tested here)

```
blender -b export/name.blend --python-exit-code 1 --python tools/blender/frames.py -- --clip idle --out frames/idle --size 1080 --fps 15 --blink 1.2,4.1 --shape mouth_smile=1
```

One sequence for each combination that the story needs, for example idle with each expression. They all share the framing, so they can replace each other without a jump. Gaze and speech by letters are lost. About one second per picture. `--webm` adds a video with transparency; check that the engine reads the transparency of VP9 before relying on it.

## Live2D and Spine

Their project formats belong to their editors and cannot be written from here. The work of drawing is the same: import the PNG files of `capas/`, place them with the box of each JSON (`box` in pixels of `src`), and rig them there.

## scene.json (web demo and Godot demo)

```json
{
 "title": "The bench at noon", "lang": "en", "who": "She", "color": "#87b5d8",
 "camera": {"fov": 24.6, "position": [0, -0.17, 0], "target": [0, -0.17, -2.75], "move": [0.09, 0.03], "minAspect": 0.52},
 "puppet": {"position": [0, -0.63, -2.7], "scale": 1.2},
 "face": "head", "lookRange": 1100,
 "touch": [{"bone": "cat_head", "radius": 330, "play": "pet"}],
 "names": {"pet": "Pet the cat"},
 "text": {"loading": "Loading...", "panel": "Try it", "expressions": "Expressions", "clips": "Clips", "springs": "Hair physics", "hint": "Touch the cat"},
 "first": "hello",
 "lines": {
  "hello": {"text": "Oh, hi.", "expression": "smile", "look": [-0.3, -1], "to": "ask"},
  "ask": {"text": "Coffee?", "play": "sip", "delay": 3.6, "choices": [{"text": "Yes", "to": "hello"}]}
 }
}
```

| Field | Meaning |
|---|---|
| `camera` | metres and vertical field of view. `move`: how far it follows the pointer. `minAspect`: on screens narrower than this (width / height) the view opens upwards, so that the lower edge of the drawing never appears |
| `puppet` | where the character stands. With scenery from `scenery.py` the camera of the painting is at the origin looking along -Z |
| `face` | bone from which the gaze is measured; `lookRange` = pixels of the master to look all the way |
| `touch` | a circle around a bone, radius in pixels of the master |
| line | `text`, `who`, `expression`, `play`, `delay` (seconds before the text), `look`, and `to` or `choices`. Without `first` the scene has no dialogue |

Placing the camera: distance to the character `d`, view height at that distance = `2 d tan(fov / 2)`. The character measures `canvas height / px_per_m * scale`.
