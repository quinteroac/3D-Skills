#!/usr/bin/env bash
# check.sh scene.blend reference.mp4 out.jpg "1,29,37,47" [WxH]   Quick look: the reference on top, the same frames of the scene below.
# Frames count from 1, as in Blender. Takes seconds; run it after every change.
set -e; H=$(cd "$(dirname "$0")" && pwd); D=$(mktemp -d); IFS=, read -ra F <<< "$4"; N=${#F[@]}; J=2; P=(); BLENDER=$(python3 "$H/find_blender.py"); python3 "$H/comfy.py" room || true
for ((i=0; i<J; i++)); do L=(); for ((k=i; k<N; k+=J)); do L+=("${F[$k]}"); done
  [ ${#L[@]} -eq 0 ] || "$BLENDER" -b "$1" --python-exit-code 1 --python "$H/blender/frames.py" -- --out "$D" --only "$(IFS=,; echo "${L[*]}")" --res "${5:-432x774}" --samples 16 > "$D/log$i.txt" 2>&1 & P+=($!); done
for p in "${P[@]}"; do wait $p || { tail -n 20 "$D"/log*.txt; exit 1; }; done
S=$(for f in "${F[@]}"; do printf "eq(n\\,%d)+" $((f - 1)); done); I=(); for f in "${F[@]}"; do p=$(printf "%s/%04d.png" "$D" "$f"); [ -s "$p" ] || { tail -n 20 "$D"/log*.txt; exit 1; }; I+=(-i "$p"); done
W=$((2000 / N)); T=""; for ((i=0; i<N; i++)); do T+="[$((i + 1))]scale=$W:-2,setsar=1[b$i];"; done; M=$(for ((i=0; i<N; i++)); do printf "[b%d]" $i; done)
[ "$N" -gt 1 ] && ROW="${M}hstack=$N[bb]" || ROW="[b0]null[bb]"
ffmpeg -v error -y -i "$2" "${I[@]}" -filter_complex "[0]select='${S%+}',scale=$W:-2,setsar=1,tile=${N}x1[a];$T$ROW;[a][bb]vstack" -frames:v 1 "$3"; rm -rf "$D"; echo "$3"
