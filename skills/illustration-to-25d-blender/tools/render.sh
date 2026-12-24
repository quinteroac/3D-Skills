#!/usr/bin/env bash
# render.sh scene.blend out.mp4 START END [WxH] [more frames.py options]   Splits the range over JOBS Blender processes (default 3).
# AUDIO=file.mp4 adds the sound of that file. KEEP=dir keeps the frames. Lower JOBS if the GPU runs out of memory.
set -e; B=$1; OUT=$2; S=$3; E=$4; R=${5:-1080x1936}; shift $(( $# < 5 ? $# : 5 )); J=${JOBS:-3}; H=$(cd "$(dirname "$0")" && pwd); D=${KEEP:-$(mktemp -d)}; mkdir -p "$D" "$(dirname "$OUT")"
[ -n "$KEEP" ] && rm -f "$D"/[0-9][0-9][0-9][0-9].png; P=()
for ((i=0; i<J; i++)); do blender -b "$B" --python "$H/blender/frames.py" -- --out "$D" --start $((S + i)) --end $E --step $J --res $R "$@" > "$D/log_$i.txt" 2>&1 & P+=($!); done
for p in "${P[@]}"; do wait $p || { echo "a render process failed, see $D/log_*.txt"; exit 1; }; done
C=$(ls "$D"/[0-9]*.png | wc -l); [ "$C" -ge $((E - S + 1)) ] || { echo "only $C frames rendered, see $D/log_*.txt"; exit 1; }
SND=(); [ -n "$AUDIO" ] && SND=(-i "$AUDIO" -map 0:v -map 1:a -c:a aac -b:a 192k -shortest)
ffmpeg -v error -y -framerate 24 -start_number $S -i "$D/%04d.png" "${SND[@]}" -c:v libx264 -crf 15 -preset slow -pix_fmt yuv420p -movflags +faststart "$OUT"; echo "$OUT ($C frames)"
[ -n "$KEEP" ] || rm -rf "$D"
