# Prompt templates

Replace the text in `[brackets]`. H3 calls the reference pictures `<Picture 1>`, `<Picture 2>`... in the order of `--ref`. Filled-in versions are in `examples/maid-gatita/prompts/`.

Two rules matter most: describe every item of the costume even though the picture shows it, and say which side asymmetric items are on (*her* right or left).

## Front keyframe

```
Edit <Picture 1>. Redraw the same [anime] character as a full-body character model sheet, front view, on a plain flat light gray background. The whole figure is visible from the top of the [hat] to the soles of the shoes, centered, with empty margin on every side.

Pose: strict symmetrical A-pose for 3D modeling. [She] stands upright facing the camera straight on, head level, both arms straight and held away from the body at about 40 degrees, elbows extended, palms facing the thighs, fingers relaxed and slightly apart. Legs straight, feet shoulder width apart, toes pointing forward. The hands do not touch the body, the clothes or the hair.

Keep the exact identity and costume of <Picture 1>: [headwear]; [hair: colour, length, how it falls, fringe, clips and their side]; [eyes, expression, closed mouth]. [Every garment from top to bottom, with colour, material, trims and accessories.] Add [shoes or anything the picture does not show].

Style: [clean anime cel shading like <Picture 1>, crisp dark line art], flat even frontal lighting, no cast shadow, no floor, no text, no watermark.
```

## Back keyframe (reference: the front keyframe)

```
Edit <Picture 1>. Show the exact same character in the exact same A-pose and at the same size and position, but seen from directly behind: a back view for the character model sheet. We only see [her] back, no face.

Back view details: [headwear from behind]; [back of the hair]; [back of every garment: seams, straps, bows, zips]; [socks and shoes from the heel].

Same plain flat light gray background, same [clean anime cel shading, crisp line art], flat even lighting, no text.
```

Correct a detail with a second edit instead of repeating the whole picture: `Edit <Picture 1>. Keep everything identical: same back view, pose, position, size, hair, colors and background. Change only [...]`. An edit may also remove something near the change, so compare with the previous version. After two or three chained edits colour noise builds up; start again from an earlier one.

## Turntable

```
3D character turntable. Locked static camera at chest height, orthographic feel, plain flat light gray studio background, even flat lighting, no cuts, no zoom, no camera movement.

The character in the first frame is a rigid figurine standing on an invisible rotating platform. [She] holds exactly the same frozen A-pose for the whole clip: arms straight and away from the body, legs straight, head locked facing forward relative to [her] body. [She] does not walk, blink, talk, or move any limb. The platform turns [her] at one constant slow speed through exactly one full 360-degree rotation to [her] left: at the start we see [her] front, at one quarter of the clip [her] exact side profile, at the halfway point [her] exact back with [the items on the back], at three quarters [her] opposite side profile, and at the end [she] is facing the camera again exactly like the first frame.

[Hair, skirt, cape] stay still as if solid. Feet stay on the same spot in the center of the frame. The whole body from [hat] to shoes stays visible with constant size. [Clean anime cel shading, crisp line art], consistent costume and colors from every angle. Silent, no music, no voice.
```

## Face plate (reference: square crop of the head)

```
Edit <Picture 1>. Make a face texture plate for a 3D model: the same character's head as a smooth bald mannequin head, exact front view, perfectly symmetrical, head level, centered. Remove all hair, [the hat, the clips] and the clothes. Plain skin everywhere on the forehead, temples, cheeks, ears and neck.

Keep exactly the same face as <Picture 1>: [eyes, lashes, eyebrows, nose, mouth, blush, marks]. Eyes, eyebrows and lashes completely visible and unobstructed.

Clean [anime cel] style with flat even skin color, no shadows on the skin, no neck shadow, thin line art, plain flat light gray background, no text.
```

Expressions: `Edit <Picture 1>. Keep everything exactly identical, same head, same position, same size, same [everything else] and background. Change only the [eyes | mouth]: [...]. No text.`
