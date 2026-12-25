#!/bin/bash
# 第一次使用：裝字型套件、配音與語音辨識模型（都從 npm 和 GitHub 下載，免費、離線可跑）
set -e
cd "$(dirname "$0")"
npm install
pip install -q sherpa-onnx soundfile numpy sympy
mkdir -p models && cd models
B=https://github.com/k2-fsa/sherpa-onnx/releases/download
[ -d kokoro-multi-lang-v1_1 ] || (curl -sL $B/tts-models/kokoro-multi-lang-v1_1.tar.bz2 | tar xj)
[ -d sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17 ] || (curl -sL $B/asr-models/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17.tar.bz2 | tar xj)
echo "OK：./make.sh specs/sq16.json"
