#!/usr/bin/env bash
# render.sh scene.blend out.mp4 START END [WxH] [more frames.py options]   Splits the range over JOBS Blender processes (default 3).
# AUDIO=file adds the sound of that file: the H3 video, or the .wav of sound.py. KEEP=dir keeps the frames. Lower JOBS if the GPU runs out of memory.
# If it stops half way, the same command goes on where it was: the frames of the same scene with the same options are good. FPS=24 by default.
set -e; B=$1; OUT=$2; S=$3; E=$4; R=${5:-1080x1936}; shift $(( $# < 5 ? $# : 5 )); J=${JOBS:-3}; H=$(cd "$(dirname "$0")" && pwd)
SIG=$( (sha1sum < "$B"; cat "$H/blender/frames.py"; echo "$S $E $R $*") | sha1sum | cut -c1-16); D=${KEEP:-${TMPDIR:-/tmp}/render25d-$SIG}; mkdir -p "$D" "$(dirname "$OUT")"; rm -f "$D"/*.part.png
[ "$(cat "$D/scene.txt" 2>/dev/null)" = "$SIG" ] || rm -f "$D"/[0-9][0-9][0-9][0-9].png; echo "$SIG" > "$D/scene.txt"; HAD=$(find "$D" -name '[0-9][0-9][0-9][0-9].png' | wc -l); [ "$HAD" -eq 0 ] || echo "$HAD frames were already done"; P=()
python3 "$H/comfy.py" room || true
for ((i=0; i<J; i++)); do blender -b "$B" --python-exit-code 1 --python "$H/blender/frames.py" -- --out "$D" --resume --start $((S + i)) --end $E --step $J --res $R "$@" > "$D/log_$i.txt" 2>&1 & P+=($!); done
for p in "${P[@]}"; do wait $p || { tail -n 4 "$D"/log_*.txt | grep -v '^$'; echo "a render process failed, see $D/log_*.txt. The same command goes on from the frames that are done"; exit 1; }; done
C=$(ls "$D"/[0-9]*.png | wc -l); [ "$C" -ge $((E - S + 1)) ] || { echo "only $C frames rendered, see $D/log_*.txt"; exit 1; }
SND=(); [ -n "$AUDIO" ] && SND=(-i "$AUDIO" -map 0:v -map 1:a -c:a aac -b:a 192k -shortest)
ffmpeg -v error -y -framerate "${FPS:-24}" -start_number $S -i "$D/%04d.png" "${SND[@]}" -c:v libx264 -crf 15 -preset slow -pix_fmt yuv420p -movflags +faststart "$OUT"; echo "$OUT ($C frames)"
[ -n "$KEEP" ] || rm -rf "$D"
