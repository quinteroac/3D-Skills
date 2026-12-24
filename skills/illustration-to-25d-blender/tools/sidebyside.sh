#!/usr/bin/env bash
# sidebyside.sh reference.mp4 blender.mp4 out.mp4 [out_sheet.jpg]   Both videos next to each other, and a contact sheet with the reference on top.
set -e; H=968; ffmpeg -v error -y -i "$1" -i "$2" -filter_complex "[0:v]scale=-2:$H,setsar=1[a];[1:v]scale=-2:$H,setsar=1[b];[a][b]hstack" -map 0:a? -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a copy -shortest "$3"; echo "$3"
[ -z "$4" ] || { ffmpeg -v error -y -i "$1" -i "$2" -filter_complex "[0:v]scale=200:-2,setsar=1,select='not(mod(n,12))',tile=11x1[a];[1:v]scale=200:-2,setsar=1,select='not(mod(n,12))',tile=11x1[b];[a][b]scale2ref[a2][b2];[a2][b2]vstack" -frames:v 1 "$4"; echo "$4"; }
