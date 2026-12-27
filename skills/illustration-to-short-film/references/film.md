# film.json, everything it can say

Positions are pixels of the film, from the top left. Times are seconds, or `"b12"` for beat 12. That works wherever a time goes: `at`, `from`, `to`, `for`, `pop`, `show`, `comet`, `stop`, and the times inside `x` of the actor. Any key that starts with `_` is a comment. `film.py build` says which words it does not know, so a typing mistake does not pass in silence.

To read positions, `python3 $T/film.py build . && npx -y openfilm@latest film look 3` (that frame, at full size) and `grid.py <picture> --px`.

## The film

| Key | Meaning |
|---|---|
| `title`, `size` `[1080, 1920]`, `fps` 24, `seconds`, `bpm` 96 | only `seconds` and `scenes` are obligatory |
| `art` | folder of the drawings, `capas` |
| `palette` | `{"ink": "#4a4654", "pencil": "rgba(…)", "paper": "#fcfafb"}`: lines of what the engine draws, soft lines, background |
| `fonts` | `{"Letra": "assets/letra.woff2"}`; then `"font": "Letra"` in a text |
| `look` | see looks.md. `looks` changes it for a while: `[{"from": "b30", "to": "b32", "look": "crt"}]` |
| `actor`, `scenes` | below |
| `bursts`, `notes`, `text`, `camera`, `glitches`, `start`, `ending` | on top of the scenes, below |
| `music`, `tune`, `sounds`, `loudness`, `levels`, `space`, `seed` | see sound.md |
| `horizon` | height of the horizon, for the depth; by default a quarter of the picture above the ground |

## Depth, and why the feet do not slide

`loop.py` measured how many pixels the foot goes back in each frame. The ground moves exactly that, and everything else a part of it:

- a thing that touches the ground at `y` moves according to that `y`: 1 at the ground of the actor, 0.5 at the horizon, more than 1 in front;
- `depth` says it by hand: 0 does not move, 0.02 the sky, 0.1 distant mountains, 0.5 the houses across the street, 1 the ground, 1.3 something that passes near the lens.

So `x` is where a thing is **when its scene begins**. `build` prints how many pixels the ground moves in each scene: something at `x` 3000 with depth 0.8 is on screen when 0.8 of the ground's way has brought it there. In a scene of 7.5 s at 22 px per frame the ground moves 4000 px: that is the length of scenery it needs, about 4000 × depth + the width of the picture.

## The actor

```json
"actor": {"sprite": "gato", "x": 540, "ground": 1700, "scale": 1.0}
```

| Key | Meaning |
|---|---|
| `sprite` | folder of `loop.py` inside `art` |
| `ground` | height of the floor under its feet |
| `scale` | without it, 42 % of the height of the picture |
| `x` | where it is: a number, or `[[0, 540], ["b4", 900]]` to cross the screen; the ground and the steps take it into account |
| `beats` | beats that a cycle takes; without it, one for each step |
| `speed` | px per second of the ground, by hand: for something that floats or rides |
| `acts` | several gestures: `[{"sprite": "camina", "from": 0}, {"sprite": "saluda", "from": "b16"}]`. The ground stops by itself with the ones that do not walk |
| `moves` | `{"do": "jump", "from": "b8", "to": "b10", "height": 330}`, `{"do": "float", "from": 22, "to": 28, "height": 46}` (long steps, as on the moon) |

A scene without `"actor"` among its layers puts it in front of everything, except if there is a `clip`. `"actor": false` in the scene removes it.

## Scenes

```json
{"id": "nieve", "from": "b24", "enter": "pencil", "step": "snow", "dust": true, "play": [], "ambience": [], "sounds": [], "look": "paper", "layers": []}
```

`step` is what it walks on, and sets the sound and the dust: `stone wood metal wet snow gravel grass sand moon none`. `dust: false` removes it; a colour changes it.

`enter`, a word or `{"how": "wave", "for": 1.4, "from": 7.1, "colors": [...], "sound": false}`. The change happens halfway through, on the `from` of the scene.

| `enter` | What is seen |
|---|---|
| `cut` | nothing |
| `wave` | a wave crosses the picture and leaves the new place behind it |
| `pencil` | a big pencil scribbles the new place over the old one |
| `jump` | the character jumps, and the camera goes up with it through the clouds |
| `circle` | the new place opens in a circle; `x`, `y` its centre |
| `wipe` | a slanted band of stripes |
| `fade` | one melts into the other |
| `glitch` | the picture breaks; `amount` |
| yours | `enters` in scenes.js |

## Layers

From back to front. Every layer accepts `show: [from, to]`. `blend` is a canvas mode: `multiply` puts a drawing on white over a colour and the white disappears.

| Layer | What it is | Options |
|---|---|---|
| `fill` | a colour, or a gradient `["#fff", "#fde"]` | `y` from where down; `to` end of the gradient; `wave` height of the curve; `line`, `width` its edge |
| `image` | a landscape or a whole picture | `x y scale`; `fit` covers the picture; `depth` 0.1; `repeat` for ever sideways; `blend alpha`; `bop` 0.01 breathes with the beat; `sky` height from which it is mirrored upwards when the picture is shorter than the scene; `move` `{"zoom": [1, 1.2], "x": [0, -80], "y": [0, 0]}` along the scene |
| `clip` | a video made with `loop.py --whole` | `x y` its centre; `scale`, `fit`; `start end` frames; `from`; `rate` 0.5 slower; `hold` stays on the last frame; `alpha blend move` |
| `strip` | a row of houses from `cutouts.py strip` | `y` the ground; `x scale depth`; `bop` 1; `pop` `["b1", "b2", "b3"]` each house springs up at its moment |
| `thing` | something that stands on the ground at `y` | `x y scale flip turn depth bop alpha blend`; `pin` `[0.5, 0]` hangs from there (a branch, a sign); `move` below |
| `fly` | something that crosses along `path` between `from` and `to` | `scale flip`; `flap` wings; `tilt` 0.35 how much it follows the slope; `wobble` 12; `ease` |
| `marks` | the ground, repeated for ever: `line cracks covers pebbles dashes strokes tufts flowers mounds craters puddles` | `y` one height or several; `every` px between them; `color` one or several; `width fill size scatter seed depth` |
| `weather` | `snow petals leaves confetti bubbles hearts fireflies dust embers rain` | `count size fall vary sway spin shape fill line glow depth seed`; in the rain, `speed slant color width` |
| `stars` | how many | `to` down to what height; `clear` `[[x, y, radius]]` where none goes; `colors depth` |
| `rays` | rays of a sun at `[x, y]` | `r count full`; `disc`, `line` to draw the sun as well; `color width depth` |
| `twinkles` | little lights at `[[x, y], …]`, one on each beat | `y` or `depth`, `size colors` |
| `comet` | when it passes | `path length color fill` |
| `birds` | how many, far away | `x y scale color` |
| `shore` | the edge of the sea at that height, that comes and goes | `foam wet sand line line2 line3` colours |
| `crowd` | how many people without a face walk behind | `y size color line along` |
| `footprints` | what the feet leave behind: `true` or a colour | `line size` |
| `shadow` | under the character: its colour | `size` |
| `draw` | a function of yours in scenes.js | whatever you want |

`move` of a thing, one or several, a word or `{"do": …}`: `dance`, `hop`, `float`, `sway` (`rate`), `spin` (`rate`), `roll` (`speed` px/s: a car, a crab), `appear` (`at`), `launch` (`at`: it shakes and takes off). `amount` makes them larger or smaller.

Two layers of the same weather, one behind the actor and one in front with `size` 15, `fall` 170, `depth` 0.9 and few pieces, give more depth than one with a hundred.

## On top

| Key | Example | |
|---|---|---|
| `bursts` | `{"at": "b4", "x": 760, "y": 640, "shape": "heart", "count": 6}` | `heart sparkle petal leaf star bubble confetti drop spark puff note`; `size reach colors sound` |
| `notes` | `["b2", "b6"]` or `{"at": [...], "x": 640, "y": 900, "size": 1}` | musical notes that rise from the character |
| `text` | `{"say": "hola", "at": "b2", "to": "b6", "how": "pop"}` | `pop`, `type` (with keys that sound; `speed` letters per second), `fade`; `x y size color outline box line round align turn font weight`; `\n` a new line; **`sharp`: true** leaves it out of the look: over ASCII, the only way to read it |
| `camera` | `[{"at": 0}, {"at": 4, "zoom": 1.35, "x": 1200, "y": 620}, {"at": 6}]` | what it does not say is at rest; `turn` degrees, `shake` px. It moves the picture and not the layers |
| `glitches` | `{"at": "b15", "for": 0.5, "amount": 0.9}` | |
| `start` | `{"fade": 0.8}` | from black |
| `ending` | `{"how": "circle", "shape": "heart"}`, `{"how": "fade", "from": 28}` | the world closes round the face; `from radius x y pop color line ring` |

## scenes.js, for what is not in the list

Next to film.json. It exports what it needs of these:

```js
export const draw = { faro(g, c) { const x = 700 - c.depth(1300) * c.O; g.fillStyle = `rgba(255,240,180,${.3 + .3 * c.bop})`; g.fillRect(x, 500, 300, 40); } };   // {"draw": "faro"}
export const enters = { cuadros: { mask(g, q) { for (let i = 0; i < 9; i++) g.fillRect(i * 120, 0, 122 * q, 1920); }, edge(g, q, e, kit) {} } };                  // "enter": "cuadros"
export const looks = { sepia: { defaults: { amount: 1 }, glsl: 'vec3 look(vec2 p){ vec3 c=src(p); return mix(c,vec3(1.,.9,.75)*lum(c),amount); }' } };              // "look": "sepia"
export function over(g, c) {}     // over everything, before the look
export function top(g, c) {}      // over everything, and no look touches it: windows, subtitles, a frame
```

- `c` in `draw`: `t`; `T` seconds since the scene began; `O` px that the ground has moved; `depth(y)`; `beat` 0 to 1 since the last beat; `bop` 1 on the beat and falls; `P` seconds per beat; `W H ground horizon`; `actor.x`, `actor.lift`; `pictures` and `art` by name; `layer` with your own options; `seed(O, y, every, n, f)` repeats along the ground; `kit`.
- `mask`: paint black where the new scene is already seen, `q` from 0 to 1. `edge` paints what is on the border. Or `alpha: q => q`. How long it lasts goes in film.json: `{"how": "cuadros", "for": 1}`.
- `kit`: `rnd(n)` the chance that always gives the same, `stroke(g, points, color, width)` a pencil line that rounds the corners (for a square, `g.strokeRect`), `dot`, `SHAPES`, `mound`, `note`, `spring`, `ease`, `curve`, `along`.
- **The picture depends only on `t`.** No `Math.random()`, no clock, no variable that remembers the previous frame: several browsers draw different stretches at once.
