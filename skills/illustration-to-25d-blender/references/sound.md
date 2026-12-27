# Sound made by code

`tools/sound.py` writes effects and ambiences with numbers: no recordings, no AI model, nothing to license. A score in JSON says what sounds and when, and the times come from the picture: from a measure of the H3 video, from the lights and swings of the scene, or by hand.

```
$T/sound.py hear video/h3.mp4 --out analisis/golpes.json        when things sound in the video (+ a picture)
$T/sound.py list                                                every sound, with its parameters
$T/sound.py try wings --out /tmp/wings.wav size=1.4 pitch=.8    one alone
$T/sound.py make sonido.json --out renders/sonido.wav           the score -> 48 kHz stereo, exactly as long as the picture
python3 $T/render.py scene.blend renders/final.mp4 1 124 --audio renders/sonido.wav
```

## Which sound: H3's or this one?

| | H3's audio | `sound.py` |
|---|---|---|
| Voices, music, a very particular noise | yes | no |
| Falls on the frame of the Blender scene | on the frame of the video, which can differ | always |
| Change one sound and leave the rest | no | yes, in seconds |
| Loop without a seam, any length | no | yes |
| Shot without a video, or longer than it | no | yes |

They mix well: `"with": {"file": "video/h3.mp4", "level": -6}` puts the audio of the video under the effects. Tell the user which one the film has.

## The score

```json
{"frames": 124, "fps": 24, "space": "street", "loudness": -22, "sounds": [
  {"sound": "rain", "on": "roof", "density": 0.8},
  {"sound": "hum", "level": -9, "pan": 0.5, "ride": {"signal": "analisis/senales.json", "name": "neon"}},
  {"sound": "creak", "level": -7, "pan": -0.4, "at": {"signal": "analisis/senales.json", "name": "farol"}},
  {"sound": "step", "on": "wet", "at": {"beat": "analisis/golpes.json"}, "follow": "analisis/ojos.json"},
  {"file": "voz.wav", "level": 3, "at": [30]}]}
```

Paths are seen from the folder of the score, or from the one where you run the command.

| Field of the score | Meaning |
|---|---|
| `frames` + `fps`, or `seconds` | how long it lasts |
| `unit` | `frames` (default) or `seconds`: the unit of every time in the score. Frames count from 0, as in the video: frame 1 of Blender is 0 here |
| `loop` | the end joins the beginning, tails included |
| `space` | `dry`, `room`, `street`, `forest`, `hall`, `cave`, `cathedral`; `wet` from 0 to about .5 for less or more echo, for the whole score or for one sound |
| `loudness` | of the whole, in LUFS. -20 by default. Quiet scene -26, action -16 |
| `fade` | `[in, out]`, in seconds |
| `with` | another sound over which all this goes: H3's audio or a song |
| `seed` | another version of the same score. The same seed always gives the same samples |

| Field of each sound | Meaning |
|---|---|
| `sound` or `file` | one of `sound.py list`, or a recording of yours |
| `level` | dB. A number, or a curve `{"0": -20, "40": -6}` |
| `pan` | -1 left, 1 right; also a curve |
| `at` | the moments of an effect (below) |
| `from`, `to`, `fade` | the stretch of an ambience |
| `ride` | its loudness follows a measure of `signals.py`: a light, a swing, the steam |
| `follow` | the JSON of `pins.py`: the sound moves and comes closer with the character |
| `vary` | how much each repetition differs. 0.06 by default; 0 for a machine |
| the rest | its own parameters: `size`, `pitch`, `on`, `of`... |

**The moments** (`at`) can be `[40, 62]`; `{"every": 22, "from": 33, "to": 124}`; `{"hits": "golpes.json", "min": .3}` for the hits that were heard in the video, each as strong as it was there; `{"beat": "golpes.json"}` for its regular steps; or `{"signal": "senales.json", "name": "farol"}` for the two ends of each swing, or, with a light, `"when": "on"` or `"off"`.

## A scene in three layers

1. **The place**: one ambience, sometimes two (rain on the roof near, rain on the street far away). It is what stops the shot from sounding empty.
2. **What is seen moving**: every visible movement with weight has its sound. Wings, steps, a creak at the end of each swing, a hum that goes out with the neon.
3. **One accent**, or none: a bell, thunder, a gleam.

Then listen to it with the picture. If something calls attention, it is too loud: ambience 6 to 10 dB below the effects, creaks and cloth lower than seems right.

- A blow is heard **with** the frame where it lands, not where it starts. For wings use the middle of the downstroke.
- Turn a sound into another with `size` and `pitch` first. `wings` with `size=.3` is a pigeon; `bell` with `size=6` is a church.
- `--stems DIR` writes every sound apart, to mix them in another program.

## What it does well and what it does not

The 27 sounds were compared with an audio recognition model (CLAP), asked to choose among all of them. For 19 the right name came first, and for 25 it was among the first three. `city` and `room` stay as murmurs without character: good under others, not alone. `steam`, `stream`, `splash`, `fire`, `tick` and `bell` can be taken for a relative (steam for a stream). They are drawn sounds, and with a drawn picture they fit; for a realistic film, put recordings with `file`.

It does not make voices, animals or music. `drone` holds a chord under the scene, nothing more.
