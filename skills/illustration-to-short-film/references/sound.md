# Sound

`score.py` reads the same plan as the picture. It writes four tracks (music, steps, effects, ambience) that together are the final mix, at -16 LUFS with 3 dB free, so that in OpenFilm Studio each one can be moved or muted.

`score.py list` gives every sound with its options, and `score.py try <sound> --out x.wav size=2` one alone. All of them are made by code, and the same film gives the same samples.

## What already sounds by itself

The steps, in time with the feet and with the ground of each scene. Every transition except `cut` and `fade`, every burst, the glitches, the comet, the take-off, what appears, the text that is typed and the ending. `"sound": false` in any of them silences it; `"sound": {"sound": "pop", "at": [3], "level": -8}` puts another.

## What you add

```json
"music": {"file": "musica/cancion.flac"},
"tune": {"chords": "C Am F G", "beats": 2},
"sounds": [{"sound": "bell", "at": ["b8", "b16"], "size": 0.4, "level": -6, "pan": 0.4}, {"file": "assets/gaviota.mp3", "at": [9.4], "level": -9}],
"space": "street", "loudness": -16, "levels": {"steps": 3, "ambience": -2}
```

- An effect has `at`. An ambience has `from`, `to` and `fade`, or goes in the `ambience` of its scene, and then it starts and ends with it. Both have `level` in dB, `pan` -1 to 1, `wet` (how much of the room), and their own options. A `file` is a recording: it is brought to the same loudness as the rest, and an ambience that is too short is joined to itself.
- `level` and `pan` can change: `{"0": -20, "4": 0}`, seconds and value.
- `space`: `dry room street forest hall cave cathedral`.
- `levels`: a whole track up or down. With music, the steps are 13 dB under it, and the effects and the ambience 7.

**Music.** `level` as a curve, `start` second of the song, `stop` `["b28", 1.2]` the tape that somebody holds, `wobble` 1 a worn cassette, `cut` true: the song ends when the circle closes. The file that `take.py fit` wrote says by how many cents it moved, and everything with notes is tuned to it.

**Instruments.** `play` in a scene: `marimba steel musicbox piano pluck bass pad strings whistle organ square`, and the rhythm `drums snaps shaker sleigh kick`. They follow the `chords` of `tune`, one every `beats` beats from the start of the film. Over a song they colour each place (steel drums on the beach, a music box in the snow) and stay under it. Without `music` they are all the music, and the starter is an example.

The chords must be those of the song. If you do not know them, `name_ace.json`, next to each take, has the score that the model wrote. In doubt, use chords without the third, `C5 A5`: major or minor, they never clash.

## Tricks that worked

- `riser` ends dead: if it lasts 1.9, put it 1.9 seconds before the blow, and on the blow a `braam` or an `impact`.
- Something disturbing: `drone` with two notes a semitone apart, `heart` that quickens, `whisper` very low and to one side, and half a second of nothing before the worst.
- Something cosy: `notes` with the chord of the last bar on the final beat (`"notes": "C4 G4 C5 E5"`), `gleam` when something shines, and few other effects.
- One effect on every beat is a rhythm, and tires. Leave some without.

## Recordings from outside

OpenFilm has a library of effects, most of them CC0: `npx -y openfilm@latest media get sfx-search --prompt "seagull" --limit 5`, and the one you choose with `--take sound/<id>`. It leaves it in `assets/`. Look at its licence, and keep the link.

## Without ears

If you cannot hear, measure: `sound.py hear renders/film.mp4 --out analisis/oido` lists the hits and draws the spectrum in `analisis/oido.png`, and `check.py` compares each step with its beat. Say to the user that it was measured and not listened to, and ask about what no number says: whether the song is the right one.
