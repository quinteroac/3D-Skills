#!/usr/bin/env bash
# El puesto de ramen de principio a fin, en la carpeta que se diga:  scripts/hacer.sh /tmp/puesto [ver]     ver = solo la comparación con el vídeo
set -eo pipefail; OUT=$(realpath -m "${1:?carpeta de salida}"); cd "$(dirname "$0")/.."; T=$(realpath ../../tools); mkdir -p "$OUT"
"$T/signals.py" video/h3.mp4 scripts/medir.json --out "$OUT/senales.json"                                              # se puede comparar con analisis/senales.json
blender -b --factory-startup --python-exit-code 1 --python scripts/escena.py -- "$OUT/puesto.blend" | grep -i saved
"$T/check.sh" "$OUT/puesto.blend" video/h3.mp4 "$OUT/comparacion.jpg" 1,20,34,53,86,120 540x960; [ "$2" != ver ] || exit 0
"$T/sound.py" make scripts/sonido.json --out "$OUT/sonido.wav"
AUDIO="$OUT/sonido.wav" "$T/render.sh" "$OUT/puesto.blend" "$OUT/puesto.mp4" 1 124 1080x1920
