#!/bin/bash
# ver.sh archivo.blend prefijo [frame]  -> cuerpo a 5 ángulos + primeros planos, en paralelo
cd "$(dirname "$0")/.."; T=../../tools; [ -d $T ] || T=../../skills/character-turntable-to-blender/tools; F=${3:+--frame $3}; B=$(python3 $T/find_blender.py) || exit 1; r(){ local o s=0; o=$("$B" -b "$1" --python-exit-code 1 --python $T/blender/shots.py -- "${@:2}" 2>&1) || s=1; grep -E '^(Error|Trace|.*Error:)' <<< "$o"; return $s; }; P=()
r $1 --out $2 --angles 0,45,90 --center 0,0,.81 --scale 1.78 --size 1200 $F & P+=($!); r $1 --out $2 --angles 180,270 --center 0,0,.81 --scale 1.78 --size 1200 $F & P+=($!); r $1 --out $2_cab --angles 0,40,90,180 --center 0,0,1.40 --scale .56 --size 800 $F & P+=($!); for p in "${P[@]}"; do wait $p || exit 1; done
uv run -q --script $T/sheet.py $2_cuerpo.png 1200 $2_000.png $2_045.png $2_090.png $2_180.png & uv run -q --script $T/sheet.py $2_cabeza.png 800 $2_cab_*.png & wait
