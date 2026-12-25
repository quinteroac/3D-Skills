# Music

Three ways: none, the user's song, or a new one.

## What the portrait hears

`music.py listen` writes these signals, and any value of `portrait.json` can follow them.

| Signal | What it is | Good for |
|---|---|---|
| `beat` | a quick pulse on every beat, 0 to 1 | a small bounce of the body, neon |
| `bar` | the same on the first beat of each bar, slower | a push to hair, ears, a glint |
| `sway` | -1 to 1, one side on each beat | tail, shoulders |
| `lean` | -1 to 1, one side every two bars | the whole body, calm songs |
| `hit` | the strongest attacks | sparks, a push to hair |
| `low`, `mid`, `high` | loudness of bass, middle and treble | candle and lights with the bass, dust and stars with the treble |
| `energy` | how loud it is, slowly | wind, amount of particles, light |
| `section` | 0 to 1, how strong this part of the song is compared with the others | smile, snow, a change of light in the chorus |
| `voice` | only with `--voice` | the mouth |
| `breath` | takes a whole number of beats, about the period asked for | everything that breathes |

## How much

The breath rules and the music is added to it. For a character of 2 700 pixels: `beat` 2 to 4 pixels on the chest, `lean` a third of a degree, `sway` 5 degrees on the tip of a tail, `bar` 5 degrees of `kick` on hair. If the head nods on every beat it stops being a portrait: do that only if the user asks for it.

A song that ends needs an ending: closed eyes, a slower breath, light that goes down, with `keys` in the last seconds.

## The user's song

- Look at the picture that `listen` writes. The estimate of beats per minute can be half or double; that hardly matters for `beat` but it does for `sway` and `lean`. Correct it with `--bpm`. If the white lines are not on the strong beat, `--first-bar 1.34`.
- A fragment: `"start": 42.5` in `music` and `"seconds": 20`. Begin on a bar: take the number from `bars` in the JSON.
- The song goes into the video as it is. `render.py` only turns it down when its peaks would crackle, and says so. With `sound` in `portrait.json`, song and place are mixed together to -15 LUFS, the level of most platforms; `"loudness"` changes it.

## A new song

`compose.py` uses [ACE Music](https://acemusic.ai) v1 Flash in ComfyUI. 31 seconds of music took 24 seconds on an RTX 5060 Ti.

- The caption says how it sounds: genre, mood, tempo, key, instruments, how it begins and how it ends. "Ends softly" matters: without it the piece may stop short.
- Without lyrics it is instrumental. With them, tags `[Verse]`, `[Chorus]` on their own lines.
- `--seconds` is a ceiling. The real length is printed and kept in `name_ace.json`, with the plan and the score: `--plan` and `--abc` play them again after editing them by hand.
- **When the structure matters, write the score.** The model rewrites the caption and can forget the sleigh bells or the ending. Take `plan` and `abc` from a `name_ace.json`, edit them and give them back with `--plan` and `--abc`: two bars of introduction, six with drums, a last chord of two bars, and four takes out of four came out with that shape and faded by themselves at the end. At 76 beats per minute ten bars are 31.6 s: cut to 30 with a short fade.
- `--count 3` and let the user choose by ear.
- The tempo asked for is what the model tries; what the portrait follows is what `listen` measures in the result.
- Licence: ACE Music v1 Flash Community License. Commercial use is allowed; above USD 500,000 a year the licensor must be told, and offering music generation to others as a service needs another licence. A tool that uses it must show the link to ACE Music; the videos need none. Read the [text](https://huggingface.co/ACE-Music/ACE-Music-V1-Flash/blob/main/LICENSE) before selling anything.

## A loop with music

`music.py loop song.mp3 loop.wav --bars 8`, then `listen` on the piece, and `"loop": true`. Take an even number of bars, so that `sway` and `lean` close. The join is blended with what sounded before the cut. The `.mp4` repeats without a seam with `--repeat`; a player that repeats a file by itself can add a few hundredths of silence, and that is the player's doing.

## Singing

`eyes` and body follow the music with nothing else. For the mouth:

1. Get the voice alone. No tool here separates it: use any separator the user has, or the original track of the voice.
2. `music.py listen song.mp3 --out musica/song --voice musica/voice.wav`
3. A mouth from `mouth.py`, and `"shapes": {"mouth_open": {"follow": [["voice", 0.6]]}}`.

The mouth opens with the loudness of the voice. It does not know the vowels.
