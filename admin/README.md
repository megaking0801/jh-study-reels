# 帳號後台
看所有帳號的排程、發片結果和數據；可以改單支的時間和平台、改時段、暫停發片。做片留在 Claude。

- `index.html` 畫面；`build_data.py` 整理資料；`server.py` 伺服器（只用 Python 內建套件）。
- 資料就是各帳號 repo 的 `queue.json`、`account.json`，沒有另外的資料庫。每次修改是一筆 commit，可以還原。
- 登入用 oauth2-proxy（Google），只放行 `ADMIN_EMAIL`。金鑰只在主機的 `/etc/admin-site`。
- 暫停＝把待發的 `status`／`yt_status` 改成 `paused`；`off`＝這個平台不發。發片程式只發 `pending`。已交給 Buffer 的停不了。
- 發片程式正在跑時不收修改，避免同一支發兩次。

試跑：`OAUTH2_PROXY=/路徑/oauth2-proxy python3 admin/test/e2e.py`（全部用假的，不碰真 repo）
預覽：`python3 admin/build_data.py data.json && python3 admin/preview.py data.json 預覽.html --sample`（`--sample` 多放一個標明範例的假帳號）
安裝：見 `deploy/install.sh` 開頭。移除：停用 `admin-site`、`admin-site-auth` 兩個服務，刪掉 nginx 的 `admin-site`。
