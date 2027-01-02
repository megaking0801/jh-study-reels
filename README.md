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
  預設不限題材（`--template plain`）；要像國中帳號那樣出題、給解答就加 `--template quiz`。
  預設用 Buffer 發片：`--services instagram,twitter,tiktok` 選平台（X 寫 twitter，免費方案最多 3 個），在 Buffer 連接它們，建一把有 `assets:read`、`assets:write` 和發文權限的金鑰，存成 GitHub Secret `BUFFER_API_KEY`。不用申請 Meta 或 Google 的應用程式，repo 可以是私人的。
  加 `--direct` 就和 @jh.study.tw 一樣，用自己的 Meta／Google 應用程式。
- **上線**：在新資料夾跑 `python factory.py golive`，或手動建 repo、加金鑰，再到 Actions 用 `check` 模式跑一次。
- **做片並排進佇列**：`python factory.py make tools/gen/specs/<題>.json --voice 配音.mp3 --queue`。沒有驗算式、驗算不成立、草稿配音、機器檢查沒過，都不會排進去。不是出題的片不用驗算式，改在 spec 寫 `facts`（每個事實附出處）；通用版型用 `card` 場景（大標題、圖片、重點），範例在新帳號的 `001_example.json`。
- **排任何貼文**（用 Buffer 的帳號）：`python factory.py post --text "文案" --to twitter`。`--media` 放一支影片或最多 10 張圖，`--for twitter="短的"` 給某個平台不同文案，`--at "2026-12-30 12:00"` 指定時間，不寫就排進下一個空檔。平台收不下的（IG 沒有圖片或影片、X 超過 280，中文一個字算 2）會當場擋下。
- **推上 GitHub 才會生效**：新帳號的 `queue.json` 一推上 main，就會把 3 天內的交給 Buffer 準時發。

### 資料格式
- `account.json`：`handle`、`name`、`repo`、`via`（`buffer`；沒寫就是直接用 Meta）、`services`（用 Buffer 時要發的平台）、`slots`（時段）、`look`／`colors`／`series`／`length`（畫面）、`rules`（判定標準，例如 `win_reach`）、`rivals`、`paused`（true 時新排的都先標成 paused）。
- `queue.json` 每一則都有 `date`、`time`、`title`、`status`（pending → scheduled → posted；paused＝暫停、off＝不發），可有 `services`（只發這些平台，沒寫就全部）、`pattern`、`imitates`、`variant_of`、`buffer.{平台}`（`id`、`due`、`state`、`link`）。
  - `make` 做的短片：`video_url`、`video_file`、`caption`、`yt_*`。
  - `post` 排的貼文：`id`、`text`（`default` 和各平台專用文案）、`media`（檔案清單，純文字就是空的）。沒有 `video_url`、`caption`、`yt_status`。

## 爆款循環（loop.py）
只讀數據、只給建議，不會發片，也不會改佇列。GitHub 每週一、四自動跑 `scout`、`learn`、`plan`，結果在 `loop/`。
1. **找**：`scout` 用 IG 官方 API 讀 `account.json` 裡同類帳號的公開 Reels，觀看數超過該帳號中位數 3 倍的列出來。
2. **拆**：`python loop.py teardown <短代碼>` 開一張拆解表，看完原片再填。
3. **仿做**：spec 寫 `imitates`（仿哪支）和 `pattern`（題型、版型），`python loop.py check <spec>` 會擋照抄的數字和句子。
4. **發**：`factory.py make … --queue`，照原本的檢查。
5. **看數據**：`learn` 算發片 48 小時觸及 ≥ 3,000 的比例。標準寫死在 `loop.py` 的 `RULES`，要改就在看結果之前改。新帳號不套 3,000，用自己中位數的 2 倍，滿 8 則才開始算；IG、X 等平台分開算。
6. **再做**：`plan` 排下一批，七成做有效的變化版（spec 寫 `variant_of`，每支最多 2 個），三成試新的。

### X 貼文（x_loop.py）
同一套標準，換成文字貼文。不連 X、不發文、不改佇列。
1. **找**：從同類帳號照順序各抄最近 10～15 則（普通的也要）到 CSV，`python x_loop.py scout 表.csv`。X 禁止爬蟲，所以數字要人工抄；個人頁只有讚數，用 `--by likes` 比，爆款再點進去看觀看數。
2. **拆**：`python x_loop.py teardown <貼文編號>`，填第一行的招、結構、為什麼有效、可重用的句型。
3. **仿做**：`python x_loop.py check 稿.json` 擋超過字數、照抄原文連續 6 個字、照用原文數字，並提醒連結、標籤、討讚句。
4. **看數據、再做**：`loop.py learn` 分開算 X 的勝率，`python x_loop.py plan` 排下一批。

寫稿時照 X 公開的演算法（[xai-org/x-algorithm](https://github.com/xai-org/x-algorithm)）：回覆、轉發、引用、私訊分享、點個人頁、追蹤、停留時間都各自計分，被按不感興趣、靜音、封鎖會扣分；同一人連發，後面的會降分。各項的權重數字沒有公開，看到「某項值幾倍」的說法都是推測。

新帳號不用自己的 IG 權杖：`golive` 會把同類名單放進這個 repo 的 `loop/shared/<代號>.json`，由這裡的 `scout` 一起查，新帳號再讀結果。換名單跑 `python factory.py rivals 帳號1,帳號2`。這個 repo 是公開的，名單別人看得到，但看不出是哪個帳號要的。成效由 Buffer 的數字提供。

@jh.study.tw 照舊用 `publish_reel.py`、`yt_upload.py`，沒有改用 Buffer。
