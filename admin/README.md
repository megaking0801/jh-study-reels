# 帳號後台（第一版，只能看）
- `python3 admin/build_data.py`：讀 `queue.json`、每日數據、`account.json`，整理成 `admin/data.json`。不改任何檔案。
- `index.html`：畫面，讀同資料夾的 `data.json`。
- `python3 admin/preview.py admin/data.json 預覽.html`：做成一個檔案的預覽。
- 還沒有登入，不要直接放上公開網址。
