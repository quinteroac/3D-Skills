# Prompts

For `h3.py edit`. Replace what is in `[brackets]`. Any picture editor that keeps the position of what it does not change can take its place, and so can a person with a drawing program.

## The portrait itself

Only when the user gives a character and not a finished illustration.

```
<Picture 1> is a character. Make a new illustration of the same character: a portrait, [half body, seen from the front, looking at the viewer].
[Item list, almost word for word from looking at the reference: hair and its length, eyes, each garment and how it closes, colours, which side everything is on.]
[Pose and what the hands hold.] [Expression: mouth closed, calm.]
[The place, the light and the hour. The elements that will move, each in its position: a lit candle on the left side of the table, a cup of tea on the right.]
Keep the same illustration style: [line, shading, palette].
```

- Mouth closed and both eyes open and visible: it is the position of rest.
- Ask for the elements of the plan now. It is easier than adding them later.
- Leave air around the head and both elbows inside the picture.
- `--count 3`, compare with the reference item by item, and let the user see the one you chose inside the plan.

## What every layer prompt has

```
Edit <Picture 1>. This is a layer for an animated portrait: only [the part].
Remove [everything else, named one by one].
[What was hidden and now has to be painted: "the middle part that was hidden behind the body painted in completely with hair".]
The whole background is one plain flat pure green (#00FF00), uniform, with no gradient, no shadow and no glow.

Everything that remains stays exactly in the same position, same size, same line art, same colors, same [style in a few words].
```

- Name what to remove. "Only the hair" leaves the ears.
- The last sentence keeps the layers aligned. For small parts add "Nothing is enlarged, moved or centered", and enlarge the area first with `zoom.py cut`.
- Do not add words about the style that are not true of the original.
- What is green cannot be cut from green: use `patch.py` with two versions of the picture, with and without it.

## The background

```
Edit <Picture 1>. Remove [the woman, the cat, the candle, the smoke], with their shadows. Where they were, paint what is behind: [the wall, the rest of the window, the table].
Everything else stays exactly the same.
```

An element with its own light leaves its glow on the wall. Ask to remove that too, "the wall lit evenly", or it will be there twice.

## Face and eyes, on the area enlarged with zoom.py

| Picture | What changes |
|---|---|
| `plain` | no mouth and no eyebrows: smooth skin in their place |
| `no_iris` | both eyes keep their outline and lashes, the inside is only white |
| `closed` | "gently closed, as in the middle of a calm blink. Each eye is one thick dark downward-curved lash line lying where the lower eyelid was. No iris and no white is visible" |

They all end the same way: "Everything else in the picture stays exactly the same, pixel by pixel: same head, same position, same size, same angle, same skin."

## Elements

- **A flame, smoke, steam** in the drawing: remove it from its layer (the candle, with its wick, without flame) and let `flame` or `steam` make it. If its drawing matters, keep it as a layer and move it with `ripple`, `"grow": "up"`, `"rise": 200`.
- **Something that hangs** (earring, lantern, ribbon): alone on green, with the end that was hidden behind the hair completed.
- **A window, a screen, a neon sign:** alone on green, for `brightness`. Ask for the wall without its glow and add `glow` and `light`.
- **Water:** no layer is needed; `ripple` on the background with a `mask`.
- **An animal:** head, body and tail apart, each with what it hid painted in.

Complete prompts of a finished character are in `illustration-to-game-character/examples/oficinista-gato/prompts/`.
