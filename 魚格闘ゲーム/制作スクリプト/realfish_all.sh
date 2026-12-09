#!/bin/bash
# v6 の6種を「なめらか・濡れた質感」用に書き出す（realfish.py）。出力は ../../3D素材/<魚>/<id>_real.glb
cd "$(dirname "$0")"
B=/Applications/Blender.app/Contents/MacOS/Blender
M="$PWD/../../3D素材"
for pair in "tuna:マグロ/tuna_anim" "mola:マンボウ/mola_anim" "eel:デンキウナギ/eel_anim" "angler:チョウチンアンコウ/angler_anim" "puffer:毒ハリセンボン/格闘ゲーム用/pufferfish_fight_anim" "archer:テッポウウオ/archer_anim"; do
  id=${pair%%:*}; f=${pair#*:}; d=$(dirname "$M/$f")
  echo "== $id $($B -b "$M/$f.blend" --python realfish.py -- "$d/${id}_real.glb" 2 2>&1 | grep -i "eye parts\|exported\|error\|Traceback" | tr '\n' ' ')"
done
