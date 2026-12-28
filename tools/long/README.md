# 長片剪輯程式

- `kit.py` 共用工具（字卡、照片、印章、鏡頭、字幕）
- `v1_assets.py`、`v1_shots.py` 第 1 支的素材和分鏡；每一格用旁白文字定位，換配音會自動對時間
- `render.py` 出片：`python3 render.py 稿.md 出檔.mp4`；`--from/--to` 只出一段、`--still 秒,秒` 抽圖、`--times 時間.json --audio 配音.wav` 接配音
- 會動的畫面先補幀：`ffmpeg -i 片1_P02_動.mp4 -vf minterpolate=fps=32:mi_mode=mci 片1_P02_動_順.mp4`
- 需要 numpy、opencv、pillow、ffmpeg；字型資料夾 `LONG_FONTS`、圖片資料夾 `LONG_IMGS`
