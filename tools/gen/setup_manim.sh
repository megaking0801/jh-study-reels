#!/bin/bash
# 選用：安裝 Manim（數學動畫）。只有要做幾何、面積、函數圖形的動畫才需要，平常出片不用跑。
# 適用 Debian／Ubuntu 的雲端環境。裝在 tools/gen/manim/venv，不影響其他 Python 套件。
set -e
cd "$(dirname "$0")/manim"
SUDO=""; [ "$(id -u)" = 0 ] || SUDO=sudo
$SUDO apt-get update -qq || true
# 前四個是 Manim 需要的；後三個是 MathTex（分數、根號）排版用的 LaTeX
$SUDO apt-get install -y -qq libpango1.0-dev libcairo2-dev pkg-config build-essential \
  texlive-latex-base texlive-latex-extra dvisvgm
[ -d venv ] || python3 -m venv venv
venv/bin/pip install -q "manim==0.22.1"
venv/bin/manim --version
echo "OK：cd manim && venv/bin/manim square_area.py SquareArea"
