#!/usr/bin/env bash
# render.sh scene.blend out.mp4 START END [WxH] [extra frames.py options]   Splits the range over JOBS Blender processes.
# JOBS=3 by default: lower it if the GPU runs out of memory. KEEP=dir keeps the frames.
set -e; B=$1; OUT=$2; S=$3; E=$4; R=${5:-720x1280}; shift $(( $# < 5 ? $# : 5 )); J=${JOBS:-3}; H=$(cd "$(dirname "$0")" && pwd); D=${KEEP:-$(mktemp -d)}; mkdir -p "$D"
N=$(( (E - S + J) / J )); P=()
for ((i=0; i<J; i++)); do a=$((S + i*N)); b=$((a + N - 1)); [ $b -gt $E ] && b=$E; [ $a -gt $E ] && continue
  blender -b "$B" --python "$H/blender/frames.py" -- --out "$D" --start $a --end $b --first $S --total $((E - S + 1)) --res $R "$@" > "$D/log_$i.txt" 2>&1 & P+=($!); done
for p in "${P[@]}"; do wait $p; done
C=$(ls "$D"/*.png | wc -l); [ "$C" -ge $((E - S + 1)) ] || { echo "only $C frames rendered, see $D/log_*.txt"; exit 1; }
ffmpeg -v error -y -framerate 24 -start_number $S -i "$D/%04d.png" -c:v libx264 -crf 17 -pix_fmt yuv420p -movflags +faststart "$OUT"; echo "$OUT ($C frames)"
[ -n "$KEEP" ] || rm -rf "$D"
