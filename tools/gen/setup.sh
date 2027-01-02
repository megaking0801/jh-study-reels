#!/bin/bash
# 安裝改由 factory.py 負責（Windows 也能跑、斷線會接著下載、壞檔會重抓）
cd "$(dirname "$0")/../.." && exec python3 factory.py machine
