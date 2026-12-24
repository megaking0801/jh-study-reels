#!/bin/bash
# 一條指令出片： ./make.sh specs/sq16.json          （離線配音＋渲染）
#               ./make.sh specs/sq16.json --reuse  （沿用 out/<id>/audio/ 裡的音檔，換配音時用）
set -e
cd "$(dirname "$0")"
SPEC="$1"; shift || true
python3 tts.py "$SPEC" "$@"
node render.js "$SPEC"
