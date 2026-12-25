#!/usr/bin/env bash
# render.sh scene.blend out.mp4 START END [WxH] [extra frames.py options]   Splits the range over JOBS Blender processes.
# JOBS=3 by default: lower it if the GPU runs out of memory. KEEP=dir keeps the frames.
# If it stops half way, the same command goes on where it was: the frames of the same scene with the same options are good.
set -e; B=$1; OUT=$2; S=$3; E=$4; R=${5:-720x1280}; shift $(( $# < 5 ? $# : 5 )); J=${JOBS:-3}; H=$(cd "$(dirname "$0")" && pwd); BAKE="$(dirname "$B")/blendcache_$(basename "$B" .blend)"
SIG=$( (sha1sum < "$B"; [ ! -d "$BAKE" ] || ls -lR --time-style=full-iso "$BAKE"; cat "$H/blender/frames.py"; echo "$S $E $R $*") | sha1sum | cut -c1-16); D=${KEEP:-${TMPDIR:-/tmp}/render3d-$SIG}; mkdir -p "$D" "$(dirname "$OUT")"; rm -f "$D"/*.part.png
[ "$(cat "$D/scene.txt" 2>/dev/null)" = "$SIG" ] || rm -f "$D"/[0-9][0-9][0-9][0-9].png; echo "$SIG" > "$D/scene.txt"; HAD=$(find "$D" -name '[0-9][0-9][0-9][0-9].png' | wc -l); [ "$HAD" -eq 0 ] || echo "$HAD frames were already done"
python3 "$H/comfy.py" room || true
N=$(( (E - S + J) / J )); P=()
for ((i=0; i<J; i++)); do a=$((S + i*N)); b=$((a + N - 1)); [ $b -gt $E ] && b=$E; [ $a -gt $E ] && continue
  blender -b "$B" --python-exit-code 1 --python "$H/blender/frames.py" -- --out "$D" --resume --start $a --end $b --first $S --total $((E - S + 1)) --res $R "$@" > "$D/log_$i.txt" 2>&1 & P+=($!); done
for p in "${P[@]}"; do wait $p || { tail -n 4 "$D"/log_*.txt | grep -v '^$'; echo "a render process failed, see $D/log_*.txt. The same command goes on from the frames that are done"; exit 1; }; done
C=$(ls "$D"/[0-9][0-9][0-9][0-9].png | wc -l); [ "$C" -ge $((E - S + 1)) ] || { echo "only $C frames rendered, see $D/log_*.txt"; exit 1; }
ffmpeg -v error -y -framerate 24 -start_number $S -i "$D/%04d.png" -c:v libx264 -crf 17 -pix_fmt yuv420p -movflags +faststart "$OUT"; echo "$OUT ($C frames)"
[ -n "$KEEP" ] || rm -rf "$D"
