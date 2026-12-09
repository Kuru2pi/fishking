#!/bin/bash
# 魚格闘ゲーム.html を作り直す（fight_template.html を直したあとに実行）
# v6：魚は6種。拾ってきたモデル（3D素材/拾った素材/、CC0）を swapmesh.py で今の骨に載せた *_src.glb を使う（テッポウウオは Meshy で写真から作ったもの）
# 使い方: bash rebuild.sh            → ../魚格闘ゲーム.html
#         bash rebuild.sh <out> --debug → テスト用（window.__dbg あり）
# 30種の版は 旧版/rebuild_v5.sh と ../旧版/魚格闘ゲーム_v5.4.html に残してある
cd "$(dirname "$0")"
PY=/opt/anaconda3/bin/python3
THREE="/Users/Shared/OneDrive/制作/製作中/808/似顔絵/3D/booth/www/vendor/three"
FONTS="/Users/Shared/OneDrive/制作/製作中/YASUMO/YASUMO/fonts"
M="$PWD/../../3D素材"
OUT="${1:-../魚格闘ゲーム.html}"; shift 2>/dev/null
TMP=$(mktemp -d)
ln -s "$M/マグロ/tuna_src.glb" "$TMP/tuna.glb"
ln -s "$M/毒ハリセンボン/格闘ゲーム用/puffer_src.glb" "$TMP/puffer.glb"
ln -s "$M/デンキウナギ/eel_src.glb" "$TMP/eel.glb"
ln -s "$M/マンボウ/mola_src.glb" "$TMP/mola.glb"
ln -s "$M/テッポウウオ/archer_src.glb" "$TMP/archer.glb"
ln -s "$M/チョウチンアンコウ/angler_src.glb" "$TMP/angler.glb"
ln -s "$M/釣り人/angler_game.glb" "$TMP/fisher.glb"
$PY build_fight.py fight_template.html "$THREE" "$TMP" サムネイル "$OUT" "$FONTS/ZenKakuGothicNew-Medium.woff2" "$FONTS/ZenKakuGothicNew-Bold.woff2" "$@"
rm -rf "$TMP"
