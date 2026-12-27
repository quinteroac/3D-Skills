#!/usr/bin/env bash
# puppet.json + capas -> export/: oficinista.glb y .json (para el motor), .blend, la demo .html y el proyecto de Godot. Unos 15 s
set -eo pipefail; cd "$(dirname "$0")/.."; T=../../skills/illustration-to-game-character/tools; [ -d $T ] || T=../../tools; B=$(python3 $T/find_blender.py); python3 scripts/crear_puppet.py
"$B" -b --python-exit-code 1 --python $T/blender/puppet.py -- puppet.json --out export/oficinista --blend export/oficinista.blend | grep PUPPET
$T/check.py export/oficinista
python3 $T/web/page.py scripts/escena.json --puppet export/oficinista --background export/escenario.glb --out export/oficinista.html
python3 $T/godot/project.py scripts/escena.json --puppet export/oficinista --background export/escenario.glb --out export/godot
