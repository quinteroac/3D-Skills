#!/usr/bin/env bash
# Vuelve a pedir a MiniMax H3 (ComfyUI) los dibujos de ref/ con las mismas frases y semillas. Sin argumentos los hace todos (24 dibujos, unos 16 min con una RTX 5060 Ti);
# con nombres, solo esos:  scripts/dibujos.sh c_felices gato_cola      Los borradores quedan en borradores/ y el elegido pasa a ref/.
set -e; cd "$(dirname "$0")/.."; T=../../skills/illustration-to-game-character/tools; [ -d $T ] || T=../../tools; mkdir -p borradores ref; quiero=" $* "
# dibujo <nombre en ref> <frase> <tamaño> <semilla elegida> <referencia...>
dibujo() { local n=$1 p=$2 z=$3 s=$4 r=(); shift 4; [ "$quiero" = "  " ] || [[ "$quiero" == *" $n "* ]] || return 0; for x in "$@"; do r+=(--ref ref/$x.png); done; python3 $T/h3.py edit "${r[@]}" --prompt-file prompts/$p.txt --out borradores/r_$n.png --size $z --count 1 --seed $s && cp borradores/r_$n.png ref/$n.png; }
zoom() { [ "$quiero" = "  " ] || [[ "$quiero" == *" $2 "* ]] || return 0; uv run -q --script $T/zoom.py cut ref/$1.png ref/$2.png --box $3 --size $4; }
M=1792x2688
dibujo maestro_12 maestro 1536x2688 12 original                       # sobre verde, con la blusa cerrada
[ ! -e ref/maestro_12.png ] || { ffmpeg -v error -y -f lavfi -i color=0x00FF00:s=$M -i ref/maestro_12.png -filter_complex "[1]scale=1382:2419:flags=lanczos[a];[0][a]overlay=205:269" -frames:v 1 ref/maestro_marco.png; }      # sitio para lo que el encuadre cortaba
dibujo maestro completo $M 21 maestro_marco                            # la cabeza y el cuerpo completos
dibujo mujer mujer $M 32 maestro; dibujo gato gato $M 32 maestro       # cada uno sin el otro
dibujo cara cara $M 52 mujer; dibujo cuerpo cuerpo $M 52 mujer; dibujo pelo_frente pelo_frente $M 51 mujer; dibujo pelo_atras pelo_atras $M 51 mujer
# brazos: recorte basto a mano (dice cuál es la pieza) + el maestro (dice cómo se dibuja)
dibujo brazo_taza brazo_taza $M 91 brazo_taza_basto maestro; dibujo brazo_gato brazo_gato $M 91 brazo_gato_basto maestro
dibujo antebrazo antebrazo_taza $M 101 brazo_taza; dibujo brazo_arriba brazo_arriba $M 101 brazo_taza
# cara ampliada: ojos (la boca la hace mouth.py en capas.sh, sin IA)
zoom cara cara_zoom .28,.13,.75,.44 1536x1536
for p in c_lisa c_sin_iris c_cerrados c_felices; do dibujo $p $p 1536x1536 71 cara_zoom; done
# gato ampliado
zoom gato gato_zoom .20,.575,.88,1.0 1536x1440
for p in gato_cabeza gato_cerrados gato_cuerpo gato_cola; do dibujo $p $p 1536x1440 111 gato_zoom; done
# escenario
dibujo fondo fondo 2688x1536 41 original; dibujo jardin jardin 2688x1536 121 fondo; dibujo banco banco 2688x1536 121 fondo; dibujo jardin_lejos jardin_lejos 2688x1536 131 jardin      # sin el macizo de flores
[ "$quiero" != "  " ] && [[ "$quiero" != *" jardin_lejos "* ]] || python3 $T/geometry.py ref/jardin_lejos.png --out capas/jardin --decimation 8 --edge 0 --fov 58.6616
