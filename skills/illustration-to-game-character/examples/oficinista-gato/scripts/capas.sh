#!/usr/bin/env bash
# Corta todas las capas del personaje a partir de los dibujos de ref/ y las deja en capas/ (sin IA; unos 20 s)
set -e; cd "$(dirname "$0")/.."; T=../../skills/illustration-to-game-character/tools; [ -d $T ] || T=../../tools; run() { uv run -q --script $T/"$@"; }
TODO="--canvas 1792x2688"; CARA="--place 0.280134,0.128348,0.750000,0.441592 $TODO"; GATO="--place 0.199777,0.575149,0.880022,1.000000 $TODO"; tmp=$(mktemp -d); trap 'rm -r -- "${tmp:?}"' EXIT; mkdir -p capas/ojos
# ojos: blanco, iris, párpado y pestaña de cada uno, y la cara con los huecos
(run eyes.py --open ref/cara_zoom.png --empty ref/c_sin_iris.png --closed ref/c_cerrados.png --plain ref/c_lisa.png --out capas/ojos $CARA --names i,d --face ref/cara_lisa.png; run key.py capas/ojos/face_green.png capas/cara.png --holes capas/ojos/face_holes.png) &
# pelo de delante: lo que del dibujo completo es pelo y no traje, sin los mechones que cuelgan al lado del cuerpo (son de la capa de atrás)
(run key.py ref/mujer.png $tmp/mujer.png --full & run key.py ref/pelo_frente.png $tmp/pelo.png --full & run key.py ref/cuerpo.png $tmp/cuerpo.png --full & wait
 run front.py $tmp/mujer.png $tmp/pelo.png $tmp/cuerpo.png $tmp/no.png --alt $tmp/pelo.png $tmp/frente.png --drop "0,.405 .275,.405 .31,.50 .32,.75 0,.75" --drop ".72,.53 1,.53 1,.75 .70,.75"
 run mask.py $tmp/frente.png capas/pelo_frente.png --drop "0,.655 .42,.655 .42,1 0,1" --soft 5) &
# cuerpo, pelo de atrás (sin la coronilla, que asomaría sobre la de delante) y brazos
run key.py ref/cuerpo.png capas/cuerpo.png &
(run key.py ref/pelo_atras.png $tmp/atras.png; run mask.py $tmp/atras.png capas/pelo_atras.png --drop "0,0 1,0 1,.17 .70,.20 .66,.25 .37,.25 .32,.20 0,.17" --soft 24) &
run key.py ref/brazo_gato.png capas/brazo_gato.png & run key.py ref/antebrazo.png capas/antebrazo.png &
(run key.py ref/brazo_arriba.png $tmp/arriba.png; run mask.py $tmp/arriba.png capas/brazo_arriba.png --drop ".275,.30 .285,.395 .305,.50 .31,.62 .50,.62 .50,.30" --soft 5) &
# gato
for p in cabeza cuerpo cola; do run key.py ref/gato_$p.png capas/gato_$p.png $GATO & done; run patch.py ref/gato_cabeza.png ref/gato_cerrados.png capas/gato_ojos_cerrados.png --box .20,.27,.43,.40 $GATO &
wait
# boca: una sola malla que se abre, sonríe y se redondea, medida sobre la línea del dibujo. Cejas y ojos felices: parches con lo que cambia respecto a la cara lisa
run mouth.py ref/cara_zoom.png capas/boca.png --box .46,.70,.60,.76 $CARA & run patch.py ref/c_lisa.png ref/cara_zoom.png capas/ceja_i.png --box .10,.36,.42,.455 --biggest $CARA & run patch.py ref/c_lisa.png ref/cara_zoom.png capas/ceja_d.png --box .45,.28,.76,.385 --biggest $CARA &
run patch.py ref/cara_zoom.png ref/c_felices.png capas/ojos_felices.png --box .15,.36,.82,.62 $CARA &
# escenario: flores y banco recortados delante del jardín (la malla del jardín sale de dibujos.sh). Las flores son lo que cambia entre el jardín con y sin ellas
run key.py ref/banco.png capas/banco.png & run patch.py ref/jardin_lejos.png ref/jardin.png capas/flores.png --box 0,.12,.52,.70 --grow 2 --feather 2 & wait
run scenery.py --mesh capas/jardin.glb --card capas/flores.png=7.1 --card capas/banco.png=2.95 --out export/escenario.glb
