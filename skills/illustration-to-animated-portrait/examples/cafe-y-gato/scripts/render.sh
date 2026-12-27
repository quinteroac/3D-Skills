#!/usr/bin/env bash
# Las dos versiones del retrato, a 1080x1620, en la carpeta que se diga:  scripts/render.sh renders [bucle|musica]
set -eo pipefail; mkdir -p "${1:?carpeta de salida}"; OUT=$(cd "$1" && pwd); QUE=${2:-todo}; cd "$(dirname "$0")/.."; T=$(cd ../../tools && pwd); B=$(python3 "$T/find_blender.py"); python3 scripts/crear_retrato.py
hacer() { "$B" -b --factory-startup --python-exit-code 1 --python "$T/blender/portrait.py" -- "$1" --out "$OUT/$2.blend" | grep PORTRAIT; python3 "$T/render.py" "$OUT/$2.blend" --out "$OUT/$2.mp4" --height 1620 "${@:3}"; "$T/check.py" "$OUT/$2.mp4" --plan plan.json; }
[ "$QUE" = musica ] || hacer retrato.json cafe-y-gato-bucle --gif
[ "$QUE" = bucle ] || hacer retrato_musica.json cafe-y-gato-musica
