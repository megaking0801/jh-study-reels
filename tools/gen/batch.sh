#!/bin/bash
# 批次：./batch.sh sheet|full [id…]   沒給 id 就跑 specs/1*.json 全部
cd "$(dirname "$0")"; MODE="$1"; shift
export TTS_DIR="${TTS_DIR:-$PWD/models}"
IDS="$@"; [ -z "$IDS" ] && IDS=$(ls specs/1*.json | xargs -n1 basename | sed 's/.json//')
for id in $IDS; do
  S=specs/$id.json
  if [ "$MODE" = sheet ]; then
    python3 tts.py $S > out_$id.tts.log 2>&1 || { echo "$id TTS FAIL"; tail -3 out_$id.tts.log; continue; }
    grep -a -e '^!!' -e '^XX' -e 'loudness' -e 'total' out_$id.tts.log | sed "s/^/$id  /"
    node render.js $S --sheet > /dev/null || echo "$id SHEET FAIL"
  else
    node render.js $S | tail -1
    T=$(python3 -c "import json,sys;n=json.load(open('out/$id/narration.json'));s=json.load(open('$S'));c=[x for x in s['scenes'] if x['type']=='cta'][0]['from'];print(round([l for l in n['lines'] if l['id']==c][0]['start']-0.7,2))")
    node render.js $S --variant yt --share $T | tail -1
  fi
done
