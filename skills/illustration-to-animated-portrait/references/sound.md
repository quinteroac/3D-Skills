# Sound made by code

`tools/sound.py` writes effects and ambiences with numbers: no recordings, no AI model, nothing to license. The score goes in `portrait.json`, as `"sound"`, and `render.py` makes the sound and puts it in the video. Its length, its loop and the song are those of the portrait.

```
$T/sound.py list                                                every sound, with its parameters
$T/sound.py try rain --out /tmp/rain.wav on=window              one alone
$T/sound.py make renders/name_sound.json --out /tmp/x.wav       the sound of a portrait without rendering it again (portrait.py writes that score)
```

## The score

```json
"sound": {"space": "room", "loudness": -24, "sounds": [
  {"sound": "rain", "on": "window"},
  {"sound": "fire", "level": -5, "pan": -0.4},
  {"sound": "cloth", "level": -9, "at": "breaths"},
  {"sound": "bell", "size": 0.3, "level": -12, "at": [7.4]},
  {"file": "ronroneo.wav", "level": -6}]}
```

Paths are seen from the folder of `portrait.json`, and all the times are in seconds.

| Field of the score | Meaning |
|---|---|
| `space` | `dry`, `room`, `street`, `forest`, `hall`, `cave`, `cathedral`; `wet` from 0 to about .5 for less or more echo, for the whole score or for one sound |
| `loudness` | of the whole, in LUFS. -20 by default, -15 with a song. A quiet portrait -26 |
| `fade` | `[in, out]`, in seconds |
| `with` | the song, by itself if the portrait has `music`: `{"file": ..., "start": 0, "level": 10}` |
| `seed` | another version of the same score. The same seed always gives the same samples |

| Field of each sound | Meaning |
|---|---|
| `sound` or `file` | one of `sound.py list`, or a recording of yours |
| `level` | dB. A number, or a curve `{"0": -20, "40": -6}` |
| `pan` | -1 left, 1 right; also a curve |
| `at` | the moments of an effect (below) |
| `from`, `to`, `fade` | the stretch of an ambience |
| `vary` | how much each repetition differs. 0.06 by default; 0 for a machine |
| the rest | its own parameters: `size`, `pitch`, `on`, `of`... |

**The moments** (`at`) can be `[1.2, 7.4]`; `{"every": 4, "from": 1}`; `"breaths"`, when each breath begins; or `"blinks"`.

## A portrait in three layers

1. **The place**: one ambience, sometimes two (rain on the window near, wind far away). It is what makes the loop feel alive.
2. **One thing that is seen**: the candle, the clothes with the breath, the purr or the bell of the cat.
3. **One accent**, or none, once in the whole loop. Something that is heard every twelve seconds gives the loop away: keep it 10 dB below.

Then listen to it with the picture, twice in a row. If something calls attention, it is too loud.

- Turn a sound into another with `size` and `pitch` first. `fire` with `roar=.1` and `crackle=.2` is a candle; `bell` with `size=.3` is the one of a cat.
- `--stems DIR` writes every sound apart, to mix them in another program.

## What it does well and what it does not

The 27 sounds were compared with an audio recognition model (CLAP), asked to choose among all of them. For 19 the right name came first, and for 25 it was among the first three. `city` and `room` stay as murmurs without character: good under others, not alone. `steam`, `stream`, `splash`, `fire`, `tick` and `bell` can be taken for a relative (steam for a stream). They are drawn sounds, and with a drawn picture they fit; for a realistic film, put recordings with `file`.

It does not make voices, animals or music. `drone` holds a chord under the scene, nothing more.
