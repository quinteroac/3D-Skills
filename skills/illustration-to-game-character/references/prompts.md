# Prompts for the layers

Complete, working prompts for one character are in `examples/oficinista-gato/prompts/`. This page explains how they are built. Replace what is in `[brackets]`.

## What every layer prompt has

```
Edit <Picture 1>. This is a layer for an animated game puppet: only [the part].
Remove [everything else, named one by one].
[What was hidden and now has to be painted: "the middle part that was hidden behind the body painted in completely with hair".]
The whole background is one plain flat pure green (#00FF00), uniform, with no gradient, no shadow and no glow.

Everything that remains stays exactly in the same position, same size, same line art, same colors, same [style in a few words].
```

- Name what to remove. "Only the hair" leaves the ears; "Remove the face, the ears, the neck, the body, the clothes" does not.
- The last sentence is what keeps the layers aligned. For small parts add "Nothing is enlarged, moved or centered".
- Do not add words about the drawing style that are not true of the original. "Clean line art" alone turned a painted sleeve into a cartoon one.
- Say how garments close ("white blouse buttoned up to a closed collar with a ribbon"). What is not said, the model decides.

## Master

```
Edit <Picture 1>. Keep the same illustration style: [line, shading, palette].
The same [character] alone, [pose], seen from the front, complete: the whole head with all its hair and both arms are inside the picture.
[Item list: hair, eyes, each garment and how it closes, what each hand holds, companions.]
The whole background is one plain flat pure green (#00FF00)...
```

If the frame still cuts something: shrink that picture on a larger green canvas and ask "complete the missing [top of the head]; everything already drawn stays exactly the same".

## An arm (two pictures)

`<Picture 1>` = rough cut-out from `mask.py --keep`, `<Picture 2>` = the master.

```
<Picture 2> is the complete character. <Picture 1> is a rough cut-out of one single arm of that character, at the [left] side of the picture: [describe upper arm, elbow, forearm, what the hand holds].
Edit <Picture 1> into a finished layer for an animated game puppet: complete the outline of the sleeve with a rounded shoulder at the top...
Remove [leftovers inside the outline]. Nothing else is in the picture: no head, no body, no second arm. [Green.]

Paint it in exactly the same style as <Picture 2>: [lines, cloth, skin]. It is the same arm as in <Picture 2>, in exactly the same position and size as in <Picture 1>.
```

If the elbow bends, ask from that result for the forearm alone (with a rounded end under the sleeve) and for the upper arm alone.

## Face and eyes (on the area enlarged with zoom.py)

First the head without hair: "the bare head [...] with smooth skin where the hair was, both ears, eyebrows, eyes, nose and mouth as they are".

| Picture | What changes |
|---|---|
| `plain` | no mouth and no eyebrows: smooth skin in their place |
| `no_iris` | both eyes keep their outline and lashes, the inside is only white |
| `closed` | "gently closed, as in the middle of a calm blink. Each eye is one thick dark downward-curved lash line lying where the lower eyelid was [...] No iris and no white is visible" |
| `happy` | closed in two upward arches, laughing |

They all end the same way: "Everything else in the picture stays exactly the same, pixel by pixel: same head, same position, same size, same angle, same skin [...]".

## Companions and props

An animal is one more puppet: head, body and tail apart, each with what it hid painted in. "Remove the head completely with ears and whiskers: the white chest and the striped shoulders continue upwards into a short rounded furry neck."

## Scenery

- Empty place: "Remove [the woman, the cat, the bench], with their shadows. Where they were, paint what is behind."
- Each near object alone on green, "in the same position and size [...] through the gaps between the slats there is only green".
