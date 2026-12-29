# jh-study-reels
@jh.study.tw 的 Reels 自動排程。`queue.json` 是發文佇列（date、video_url、caption、status），
`.github/workflows/publish.yml` 每天 20:00（台灣）跑 `publish_reel.py`，發第一支到期的 pending 影片。
影片放 `videos/`，由 GitHub Pages 對外提供網址。權杖存在 repo secret `IG_TOKEN`，不放在檔案裡。

## YouTube Shorts
同一支影片也由 `yt_upload.py` 上傳到 YouTube（Shorts 自動判定：9:16、3 分鐘內）。
Secrets：`YT_CLIENT_ID`、`YT_CLIENT_SECRET`、`YT_REFRESH_TOKEN`。佇列欄位：`video_file`、`yt_title`、`yt_description`、`yt_tags`、`yt_status`。
手動執行 workflow 可選 mode：check（只驗證授權）、yt-test（不公開測試上傳）、normal（照排程發）。

## 換電腦、開新帳號（factory.py）
帳號的設定（名稱、IG 編號、發片時段、文案範本、配音）都在 `account.json`，程式不寫死帳號。

- **換電腦**：`git clone` 後跑 `python factory.py machine`。自動發片跑在 GitHub，不靠任何一台電腦；要在新電腦上出片才需要這步。
- **健康檢查**：`python factory.py doctor`（佇列剩幾天、缺檔、最近一次發片有沒有成功）。
- **開新帳號**：`python factory.py new ../新資料夾 --handle 帳號 --name 名稱 --repo GitHub帳號/新repo`。
  預設用 Buffer 發片：在 Buffer 連接 IG、TikTok、YouTube，建一把有 `assets:read`、`assets:write` 和發文權限的金鑰，存成 GitHub Secret `BUFFER_API_KEY`。不用申請 Meta 或 Google 的應用程式，repo 可以是私人的。
  加 `--direct` 就和 @jh.study.tw 一樣，用自己的 Meta／Google 應用程式。
- **上線**：在新資料夾跑 `python factory.py golive`，或手動建 repo、加金鑰，再到 Actions 用 `check` 模式跑一次。
- **做片並排進佇列**：`python factory.py make tools/gen/specs/<題>.json --voice 配音.mp3 --queue`。沒有驗算式、驗算不成立、草稿配音、機器檢查沒過，都不會排進去。

@jh.study.tw 照舊用 `publish_reel.py`、`yt_upload.py`，沒有改用 Buffer。
