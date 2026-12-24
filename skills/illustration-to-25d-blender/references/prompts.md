# Prompts

Complete, working prompts for one character are in `examples/demonia-alada/prompts/`. This page explains how they are built. Replace what is in `[brackets]`.

## The item list

Write it once, from the illustration, and paste it with the same words in every prompt that shows the whole character:

> Her design is exactly the one in `<Picture 1>`: [hair: length, colour, bangs, inner colour, which way it blows]; [horns, ears, headwear: number, size, colour]; [skin and light on it]; [garment with its closure, collar and fastening]; [brooch, ruffles, belt]; [sleeves]; [skirt and lining]; [legwear and shoes].

Say what is **covered** and how it is fastened ("a buttoned-up dress with a closed high collar"). Image and video models open necklines and shorten skirts when the text leaves it free.

## Keyframes (`h3.py edit`)

```
Edit <Picture 1>. Keep the same illustration style: [line, shading, palette], and the same [camera angle] inside the same [place].

The same [character] from <Picture 1> is now [what changed: position, pose, distance to the camera, expression].

[Item list.]

Behind [it], [the place, in focus or not]. [Loose things in the air.]
```

- For a middle keyframe add "Keep the same camera, the same tilted angle and exactly the same [place] background with [its landmarks]". The video then has no reason to move the camera.
- A cruel or sadistic smile needs its parts: "narrowed glowing eyes, a wide grin that shows small sharp fangs, chin slightly lowered, looking straight at the viewer". The adjective alone gives a neutral smile.
- Make 3 variants with consecutive seeds, choose by the item list and not by the general impression.

## Video (`h3.py video`)

MiniMax H3 follows a fixed structure:

```
How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 1) aligns with the 5.17-second mark of the target video.

integrated_multimodal_description: [Shot 1] [style], [palette], [composition]. [Character with the items that must not change], stands [where]. [It] keeps [its] eyes locked on the viewer the whole time. First [small preparation]. Then [main action, in order, with cause and effect]. [It] grows larger and larger in the frame in one continuous, accelerating movement, from full body to waist-up to the close-up of Picture 2. As [it] arrives, [change of expression]. [Loose things] drift past the lens. The camera holds a static shot, and [the place] stays consistent behind [it]. One single continuous shot with no cuts.

overall_soundscape: [Sounds in the order in which they happen, with the space they sound in.]

non_diegetic_music: [Instrument, tempo, how it ends.] 
```

- Order the action: preparation, impulse, travel, arrival. Without a preparation the character slides.
- A static camera in the video makes the measurements simple. Camera movement can be added in Blender, where it costs nothing.
- The seconds in the first line come from `frames / 24`. Pictures given with `--guide` are not listed there.

## Empty plate

"Remove the [character] completely: [its] body, hair, clothes, [wings], [its] reflection and shadow on the floor. Remove every [floating thing]. Everything that was hidden behind [it] is painted in. Keep everything else exactly as it is, in the same position, size and angle: [list the landmarks of the place, with their side]. The hall is empty."

The list of landmarks is what stops the model from redesigning the place.

## Character on green

"Extract the [character] alone on a plain flat pure green background (#00FF00). Remove [wings, place, floor, loose things]. The whole background is one single uniform bright green with no gradient, no shadow and no glow. Keep [it] exactly as in `<Picture 1>`, same pose, same angle, same proportions and same lighting: [item list]. The whole figure is visible with green margin on every side."

If the character has green parts use another flat colour and change the key in `key.py`.

## Layers of the same pose

- **Body**: "This is a layer for an animation puppet: only the costume layer. Remove the head completely: no face, no hair, no hair strands anywhere, no horns, no neck. Only [garments, arms, hands, legs] remain, like clothes on an invisible mannequin: the collar with its empty dark inside, ... The parts that were hidden behind the hair are painted in completely, with the same rim light."
- **Head**: "... only the head layer. Remove the body completely: no dress, no collar, no arms ... Only the head remains, floating: the face with [expression], [horns] and all the [hair]. The hair that was hidden behind the shoulders is painted in completely as long flowing strands."
- End both with: "Everything that remains stays exactly in the same position, same size, same line art, same colors."

Repeat the word "no" for each thing. "Only the costume" alone leaves strands of hair and ribbons.

## Expressions

"Change only the mouth of the [character]. [Its] mouth is now [exact shape: lips, corners, teeth, line]. Everything else stays exactly the same: [eyes, eyebrows, position, size, hair, clothes, lighting, background]."

## A pose that only exists in the video

`--ref frame.png --ref good_drawing.png`: "Extract the [character] alone on [green] and **redraw [it] in high detail**. Keep [it] exactly as in `<Picture 1>`, same pose, same position and size in the frame, same angle, same proportions: [describe the pose]. Use `<Picture 2>` only as the design reference for [face, hair shine, collar, brooch, lining]."

Repeat it with the same words for every pose in between and change only the description of the pose: `examples/demonia-alada/prompts/pose_22.txt`, `pose_34`, `pose_c` (frame 46), `pose_58`, `pose_70`. Always give the same `<Picture 2>`: that keeps face, jabot and lining equal from one drawing to the next.

## Wings, props, particles

"Extract only the two wings ... only two separate [objects] with a wide green gap between them. Both are complete and fully visible from the joint to the tip, not cropped by the edges, with green margin on every side." For feathers ask for a sheet: "eight separate loose feathers, two rows of four, each one complete, not touching, every one with a different shape".
