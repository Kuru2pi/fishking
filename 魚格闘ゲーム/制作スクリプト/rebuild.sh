#!/bin/bash
# 魚格闘ゲーム.html を作り直す（fight_template.html を直したあとに実行）
# 魚は ../../3D素材/ の各フォルダの *_anim.glb を使う。船・浜辺などの背景はテンプレートの中で作るので glb はいらない
# Meshy 版の素材と HTML は、各フォルダの Meshy版/ と ../旧版/魚格闘ゲーム_meshy版.html に残してある
cd "$(dirname "$0")"
PY=/opt/anaconda3/bin/python3
THREE="/Users/Shared/OneDrive/制作/製作中/808/似顔絵/3D/booth/www/vendor/three"
FONTS="/Users/Shared/OneDrive/制作/製作中/YASUMO/YASUMO/fonts"
M="$PWD/../../3D素材"
TMP=$(mktemp -d)
ln -s "$M/毒ハリセンボン/格闘ゲーム用/pufferfish_fight_anim.glb" "$TMP/puffer.glb"
ln -s "$M/サメ/shark_anim.glb" "$TMP/shark.glb"
ln -s "$M/カジキ/marlin_anim.glb" "$TMP/marlin.glb"
ln -s "$M/デンキウナギ/eel_anim.glb" "$TMP/eel.glb"
ln -s "$M/チョウチンアンコウ/angler_anim.glb" "$TMP/angler.glb"
ln -s "$M/ピラニア/piranha_anim.glb" "$TMP/piranha.glb"
ln -s "$M/トビウオ/flyfish_anim.glb" "$TMP/flyfish.glb"
ln -s "$M/マンボウ/mola_anim.glb" "$TMP/mola.glb"
ln -s "$M/ミノカサゴ/lionfish_anim.glb" "$TMP/lionfish.glb"
ln -s "$M/ナマズ/catfish_anim.glb" "$TMP/catfish.glb"
$PY build_fight.py fight_template.html "$THREE" "$TMP" サムネイル ../魚格闘ゲーム.html "$FONTS/ZenKakuGothicNew-Medium.woff2" "$FONTS/ZenKakuGothicNew-Bold.woff2"
rm -rf "$TMP"
