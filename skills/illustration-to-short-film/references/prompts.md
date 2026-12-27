# Prompts that worked

They are for MiniMax H3 (`h3.py`), in English, one paragraph, one file each in `prompts/`. With another model, keep what they say and forget the wording. All those of the example are in [examples/gato-caminante/prompts](../examples/gato-caminante/prompts).

What is in *italics* changes with each film.

## The character alone, on green

`--ref` is the illustration, or a cut of it where the figure is large; `--size` 1088x1920. Two or three, and choose: whole feet, arms apart from the body, side view or three quarters **towards where it is going to walk**.

> Extract the *cat* alone on a plain flat pure green background (#00FF00) and redraw it in high detail. Remove the place, the floor, the shadow and every other object. The whole background is one single uniform bright green with no gradient, no shadow and no glow.
>
> Keep the *cat* exactly as in <Picture 1>, same *simple childlike doodle* style, same proportions: *(describe it from head to feet: shape of the head, eyes, mouth, body, arms, legs in the middle of a big step to the right, tail)*. *Black hand-drawn marker outlines of even thickness, filled with flat pale mauve grey.* The whole figure is visible, centred, with green margin on every side.

If the character is green, `#FF00FF` and "magenta" in the place of green, also in the video.

## The walk

The same picture as `--first` and `--last`. The first paragraph is how H3 is told what each picture is: for 124 frames, 5.17 seconds.

> How the reference pictures align with the target video — Picture 1 (from Shot 1) aligns with the 0.00-second mark of the target video; Picture 2 (from Shot 1) aligns with the 5.17-second mark of the target video.
>
> integrated_multimodal_description: [Shot 1] *Simple 2D hand-drawn doodle animation, black marker outlines, pale mauve grey fill,* on one uniform flat pure green background. The same *tall thin cat that stands on two legs like a person* walks cheerfully in place, as on a treadmill, facing right, always in the same position in the centre of the frame and always the same size. A classic looping cartoon walk cycle, two steps per second, regular as a clock: the *long thin* legs swing one after the other with bending knees, the feet pass each other and land on the heel, the body bobs up and down a little on every step, the arms swing opposite to the legs, *the tail sways*, the head stays towards the viewer with the same *tiny smile*. The outlines keep the same thickness and the drawing stays simple. The camera holds a completely static shot, the background stays plain uniform green with no floor and no shadow. One single continuous shot with no cuts, no text.
>
> overall_soundscape: Soft light footsteps.
>
> non_diegetic_music: None.

"In place, as on a treadmill", "always in the same position" and "regular as a clock" are the words that matter. "Two steps per second" came out as 1.6, which is 96 beats per minute: measure, do not trust it. For a run, "a light bouncy run cycle, three steps per second"; for a dance, say the movement and that it repeats every two beats. An animal on four legs: "a trot", and `loop.py --steps 4`.

## A shot that fills the picture

For a `clip`: a face that changes, a hand, an eye. `--first` and `--last` are two pictures of the same framing (the calm one and the terrible one), and the text says how one becomes the other. Without a speed-up LoRA the expressions are richer. H3 leaves out a frame about every two seconds: under `ascii` or a glitch it is not seen; in clean drawing, choose a stretch without it (`loop.py --whole --from --to`).

## The scenery

`--ref` is always an illustration **of the user**: the style comes from there. Say the style again in words, the same words in every prompt. Sizes: 1920x1088 for a row or a landscape.

The sentence of the style, to repeat:

> Same *simple childlike doodle* style as <Picture 1>: *loose black hand-drawn marker outlines of even thickness with small gaps, filled with soft pastel marker color in pale pink, lilac, light blue, peach and pale yellow, slightly outside the lines, lots of white, flat, cute, minimal, naive.*

**Things** (`cutouts.py things`), four to eight in one sheet:

> Edit <Picture 1>. A row of six separate *beach* drawings with wide green gaps between them, all standing on the same line: *a tall leaning palm tree, a small wooden beach hut with a striped roof, …* (style). The whole background around and between the drawings is one single uniform flat pure bright green (#00FF00), with no gradient, no shadow and no glow. No cat, no person, no text.

**A street** (`cutouts.py strip`):

> Edit <Picture 1>. Draw a long horizontal street of small *Japanese arcade shops*, one next to the other, filling the picture from the left edge to the right edge. (style) Seen straight from the side, flat, with no perspective, like a scrolling background of a side-scrolling cartoon. From left to right: *…* All the shops stand on the same straight horizontal ground line near the bottom, different heights. (green) Above the roofs and below the ground line there is only green.

**What is far away** (`cutouts.py far`), on white and without black lines, so that it does not compete with the character:

> Edit <Picture 1>. Draw only *a very distant city skyline*, filling the picture from the left edge to the right edge, drawn only with thin pale lilac, pale pink and pale blue lines and very light washes, no black lines at all. Seen straight from the side, flat, with no perspective. Pure white sky above *with two simple pale pink clouds*, and pure white below. No cat, no people, no street, no text.

**The user's own place without the character**, when an illustration is already a good background: "Remove the *cat* and its shadow completely and show the same *beach at sunset* as a wide horizontal panorama of only *the sky and the sea*." Say what is not wanted: "No sand, no cat, no person, no text".

## Music

ACE Music v1 Flash (`compose.py`). The mood, the tempo, the key and the metre, the instruments and what each one does, how it starts and how it ends:

> Cheerful cozy instrumental lo-fi pop, 96 bpm, C major, 4/4. Bouncy ukulele strums, soft felt piano, playful glockenspiel melody, whistled hook, round upright bass walking on every beat, light finger snaps and brushed drums with a gentle shuffle. Warm, sunny, cute, carefree, *a happy stroll of a little cat*. Starts immediately on the first beat with ukulele and whistle, clear and steady pulse, small melodic variation every three bars, ends softly with one last warm chord and a glockenspiel sparkle. No vocals.

"Starts immediately on the first beat" and "clear and steady pulse" are for `take.py`. Ask for the length of the film plus one second. For something disturbing, say it with instruments: "low detuned strings, a music box a semitone out of tune, distant metallic scrapes, no drums, no melody".
