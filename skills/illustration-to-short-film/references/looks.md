# Looks

The film is drawn once, in colour, and the look is the last thing that happens to each frame. That is why changing `"look"` changes the whole film and nothing has to be drawn again. A look is a name, a name with options, or several in a row:

```json
"look": "paper"
"look": {"name": "print", "dots": 12, "inks": ["#e8557f", "#2f6fb5", "#2c2a3a"]}
"look": [{"name": "ascii", "cell": 18}, "crt"]
```

It can go in the film, in a scene (in the transition one melts into the other) or in `looks`, for a while.

| Look | What it does | Options, and their values |
|---|---|---|
| `plain` | the drawing as it is | |
| `paper` | the line trembles 8 times a second, and the grain shows through | `tremble` 1, `grain` 1, `sheet` `#fdfbfc` |
| `ascii` | characters, chosen by how much ink is under them | `cell` 20 px; `ink`, `back` colours; `color` 0 to 1 the colours of the drawing; `invert` 1 for drawings on white, 0 for a dark picture or a photograph-like one; `gain` 2.3, `gamma` 0.8 more or less characters; `detail` 0.6 how much of the line shows inside them; `change` 12 times a second; `glow` 0.5 |
| `print` | two inks and paper, printed a little out of place | `dots` 9 px, `inks` three, `sheet`, `shift` 5, `grain` 1 |
| `pixel` | big pixels with few colours | `cell` 9, `steps` 7, `dither` 1 |
| `crt` | an old monitor | `lines` .13, `vignette` .95, `glow` .9, `spread` .0065, `noise` .028, `flicker` .025 |
| `night` | the light turned down, and lamps where it was warm and clear | `tint` `#39427c`, `amount` .72, `lamps` .8 |

Good pairs: `ascii` + `crt`, `night` + `paper`, `pixel` + `crt`. The grain of `paper` goes last, or before `crt`.

**ascii needs contrast.** A pastel drawing on white leaves few characters: raise `gain`. A dark picture (a face over black) wants `invert` 0, `gain` 1 to 1.5 and, under it, a `fill` or a `palette.paper` that is dark too, or the empty sides fill with characters. A face is recognised with 90 columns or more: `cell` 20 at 1080 px wide are 108. Texts go with `"sharp": true`.

## A look of your own

In `scenes.js`: `defaults` and a function in GLSL. Each number or colour (`#rrggbb`) of `defaults` is available in the shader under its own name, and can be changed from film.json.

```js
export const looks = { tinta: { defaults: { corte: .55, tono: '#1c2340' }, glsl: `vec3 look(vec2 p){
  float l = lum(srcl(p, 1.)) + (r(p / 3.) - .5) * .2;
  return mix(tono, vec3(.98, .96, .92), smoothstep(corte - .04, corte + .04, l)); }` } };
```

There is `src(p)`, the picture at pixel `p`, already with the camera and the glitch; `srcl(p, n)`, blurred 2ⁿ px; `h(p)` and `h1(n)` chance from 0 to 1; `r(p)` soft noise; `lum(c)`; `R` the size; `t`; `beat` 0 to 1 since the last beat; `boil`, which changes 8 times a second, for the tremble of a hand.

What to look at: that the character is still read in one glance, on a phone. Look at one frame at full size and at the same frame 200 px wide.
