#!/usr/bin/env python3
"""一鍵工具（Windows、Mac、Linux 都能跑，只需要 Python 3.10 以上）。
  python factory.py machine                 換一台電腦：裝好出片需要的東西（可重複跑，斷線會接著下載）
  python factory.py doctor                  健康檢查：工具、GitHub、金鑰、佇列還剩幾天
  python factory.py new <資料夾> --handle my.account --name "帳號名" --repo 我的帳號/repo名 [--slots 18:00,21:00] [--rivals 同類1,同類2]
                                            從這個專案複製出一個全新帳號（不帶舊影片、舊佇列、舊數據、舊金鑰）
                                            預設用 Buffer 發片（只要一把金鑰）；加 --direct 改用自己的 Meta／Google 應用程式
  python factory.py golive                  在新帳號資料夾跑：開 GitHub repo、問你金鑰、測試連線
  python factory.py youtube                 （--direct 才需要）開瀏覽器授權 YouTube 頻道，權杖直接存進 GitHub Secrets
  python factory.py make <spec.json> [--voice 整支配音.mp3] [--queue]
                                            出題片要有驗算式 verify；其他題材要有 facts（每個事實寫出處）
                                            驗算 → 配音 → IG/YT 兩版 → 機器檢查 →（--queue）排進下一個空檔
  python factory.py post --text "文案" --to twitter [--media 影片或圖片…] [--at "2026-12-30 12:00"]
                                            排一則貼文：純文字、圖片、或任何做好的影片，自己選要發哪些平台（Buffer 帳號用）
                                            各平台要不同文案：--for twitter="短的" --for instagram="長的"
  python factory.py rivals 同類1,同類2         換同類帳號名單，並請舊帳號的 repo 代查（不用新的 IG 權杖）
金鑰只會送進 GitHub Secrets，不會寫進檔案、也不會印出來。"""
import argparse, base64, datetime, getpass, http.server, importlib.util, json, os, re, secrets, shutil, subprocess, sys, tarfile, tempfile, time, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); GEN = os.path.join(HERE, "tools", "gen")
MODELS = os.environ.get("TTS_DIR") or os.path.join(GEN, "models")
TW = datetime.timezone(datetime.timedelta(hours=8))
for s in (sys.stdout, sys.stderr):
    if hasattr(s, "reconfigure"): s.reconfigure(encoding="utf-8")   # Windows 終端機預設不是 UTF-8
REL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
SENSE = "sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17"
# (放到哪個資料夾, 下載網址, 一定要有的檔)。語音辨識用只含 int8 的小包（163MB，原本的整包約 1GB）
PACKS = [("kokoro-multi-lang-v1_1", REL + "tts-models/kokoro-multi-lang-v1_1.tar.bz2", ["model.onnx", "voices.bin", "tokens.txt", "lexicon-zh.txt", "number-zh.fst"]),
         (SENSE, REL + "asr-models/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2024-07-17.tar.bz2", ["model.int8.onnx", "tokens.txt"])]
PIP = {"sherpa_onnx": "sherpa-onnx", "soundfile": "soundfile", "numpy": "numpy", "sympy": "sympy", "opencc": "opencc-python-reimplemented"}
SECRETS = [("IG_TOKEN", "IG 權杖（Meta 企業管理平台的系統用戶權杖）", True), ("FB_TOKEN", "FB 粉專權杖（可留空＝不發 FB）", False)]

def acc(): return json.load(open(os.path.join(HERE, "account.json"), encoding="utf-8"))
def run(cmd, cwd=HERE, check=True, env=None, **kw):
    exe = shutil.which(cmd[0])
    if not exe: raise SystemExit(f"找不到 {cmd[0]}，先安裝它再重跑。")
    r = subprocess.run([exe] + cmd[1:], cwd=cwd, env={**os.environ, "PYTHONUTF8": "1", **(env or {})}, **kw)
    if check and r.returncode: raise SystemExit(f"這一步失敗：{' '.join(cmd[:4])}…" + (("\n" + (r.stderr or "")[-800:]) if kw.get("capture_output") else ""))
    return r
def out(cmd, cwd=HERE):
    if not shutil.which(cmd[0]): return None
    r = run(cmd, cwd=cwd, check=False, capture_output=True, text=True, encoding="utf-8"); return r.stdout.strip() if r.returncode == 0 else None

# ---------- 換電腦 ----------
def pack_ok(d, need): return all(os.path.getsize(p) > 0 if os.path.exists(p := os.path.join(MODELS, d, n)) else False for n in need)
def download(url, dst):
    for k in range(6):
        have = os.path.getsize(dst) if os.path.exists(dst) else 0
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {}), timeout=60) as r:
                if have and r.status != 206: have = 0
                total = have + int(r.headers["Content-Length"])
                with open(dst, "ab" if have else "wb") as f: shutil.copyfileobj(r, f, 1 << 20)
        except urllib.error.HTTPError as e:
            if e.code == 416: return    # 已經整個下載完
            print("  下載失敗，重試：", e)
        except OSError as e: print("  斷線，接著下載：", e)
        else:
            if os.path.getsize(dst) == total: return
            print("  還沒下載完，接著下載")
        time.sleep(2 * (k + 1))
    raise SystemExit("下載一直中斷，換個網路再跑一次同樣的指令，會從斷掉的地方接著下載。")
def browser_ok(): return out(["node", "-e", "require('playwright').chromium.launch().then(b=>b.close()).then(()=>console.log('ok'))"], GEN) == "ok"
def machine(_):
    miss = [t for t in ("git", "node", "npm", "ffmpeg", "ffprobe") if not shutil.which(t)]
    if miss:
        how = {"win32": "winget install Git.Git OpenJS.NodeJS.LTS Gyan.FFmpeg GitHub.cli", "darwin": "brew install git node ffmpeg gh"}.get(sys.platform, "sudo apt install git nodejs npm ffmpeg gh")
        raise SystemExit(f"還缺 {miss}。先貼這行安裝，關掉終端機重開，再跑一次：\n  {how}")
    print("1/4 Python 套件"); need = [p for m, p in PIP.items() if not importlib.util.find_spec(m)]
    if need: run([sys.executable, "-m", "pip", "install", "-q", *need])
    print("2/4 字型和公式"); run(["npm", "ci", "--silent"], cwd=GEN)
    print("3/4 出片用的瀏覽器")
    if not browser_ok():
        run(["npm", "install", "--no-save", "--silent", "playwright"], cwd=GEN); run(["npx", "playwright", "install", "chromium"], cwd=GEN)
        if not browser_ok(): raise SystemExit("瀏覽器裝了還是打不開，把上面的訊息貼給 Claude。")
    os.makedirs(MODELS, exist_ok=True)
    for d, url, need in PACKS:
        print("4/4 語音模型", d)
        if pack_ok(d, need): continue
        arc = os.path.join(MODELS, url.split("/")[-1]); download(url, arc)
        with tempfile.TemporaryDirectory(dir=MODELS) as t:    # 先解到暫存，完整了才換上去，不會留下半套
            try:
                with tarfile.open(arc) as f: f.extractall(t, filter="data")
            except (tarfile.TarError, EOFError, OSError) as e:
                os.remove(arc); raise SystemExit(f"壓縮檔壞了，已刪掉，重跑一次就好：{e}")
            shutil.rmtree(os.path.join(MODELS, d), ignore_errors=True); shutil.move(os.path.join(t, os.listdir(t)[0]), os.path.join(MODELS, d))
        os.remove(arc)
        if not pack_ok(d, need): raise SystemExit(f"{d} 少檔案：{need}")
    print("好了，這台電腦可以出片。")

# ---------- 健康檢查 ----------
def files_of(x): return set(x.get("media", [])) if "text" in x else {x["video_file"], "videos/" + x["video_url"].split("/")[-1]}
def slot_dt(x): return datetime.datetime.fromisoformat(x["date"] + "T" + x.get("time", "18:00"))
def doctor(a):
    A = acc(); res = []; now = datetime.datetime.now(TW).replace(tzinfo=None)
    def add(level, what, note=""): res.append({"level": level, "item": what, "note": note})
    for t in ("git", "node", "npm", "ffmpeg", "gh"): add("ok" if shutil.which(t) else "warn", t, "" if shutil.which(t) else "這台沒裝（只影響在這台出片或開帳號，不影響自動發片）")
    for d, _, need in PACKS: add("ok" if pack_ok(d, need) else "warn", "語音模型 " + d[:12], "" if pack_ok(d, need) else "跑 python factory.py machine")
    q = json.load(open(os.path.join(HERE, "queue.json"), encoding="utf-8")); pend = [x for x in q if x["status"] in ("pending", "scheduled", "paused")]
    if A.get("paused"): add("warn", "這個帳號暫停發片中", "account.json 的 paused")
    if pend:
      for s in A.get("services", [""]):
        mine = [x for x in pend if not s or s in x.get("services", A["services"])]
        if not mine: add("warn", f"{s} 沒有排東西"); continue
        last = max(map(slot_dt, mine)); days = (last - now).total_seconds() / 86400
        add("ok" if days >= 3 else "warn", f"{s} 佇列剩 {len(mine)} 則".strip(), f"最後一則 {last:%m/%d %H:%M}" + ("" if days >= 3 else "，不到 3 天，該補片了"))
      if True:
        gone = [x["title"] for x in pend for f in files_of(x) if not os.path.exists(os.path.join(HERE, f))]
        if gone: add("bad", "待發檔案缺檔", str(gone))
        late = [x["title"] for x in pend if x["status"] != "paused" and slot_dt(x) < now - datetime.timedelta(hours=3)]
        if late: add("bad", "過了時間還沒發", f"{late}（也可能只是這台的 repo 還沒 git pull）")
    else: add("bad", "佇列是空的", "沒有片可以發")
    size = sum(e.stat().st_size for e in os.scandir(os.path.join(HERE, "videos")) if e.is_file()) / 1e6 if os.path.isdir(os.path.join(HERE, "videos")) else 0
    add("ok" if size < 700 else "warn", f"影片資料夾 {size:.0f}MB", "" if size < 700 else "GitHub Pages 上限約 1GB，跑 tools/clean_videos.py 清舊片")
    names = out(["gh", "api", f"repos/{A['repo']}/actions/secrets", "--jq", "[.secrets[].name]"])
    if names is None: add("warn", "GitHub Secrets", "這裡讀不到（gh 沒登入或沒有權限），請以 publish-reel 的執行結果為準")
    else:
        for n in ["BUFFER_API_KEY"] if A.get("via") == "buffer" else ["IG_TOKEN"] + (["YT_REFRESH_TOKEN"] if A.get("youtube") else []): add("ok" if n in names else "bad", n, "" if n in names else "沒設定")
    r = out(["gh", "api", f"repos/{A['repo']}/actions/workflows/publish.yml/runs?per_page=1&status=completed", "--jq", ".workflow_runs[0]|[.conclusion,.created_at]|@tsv"])
    if r: add("ok" if r.startswith("success") else "bad", "最近一次發片程式", r.replace("\t", " "))
    if a.json: print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(f"@{A['handle']}")
        for x in res: print({"ok": "✓", "warn": "△", "bad": "✗"}[x["level"]], x["item"], x["note"])
    sys.exit(any(x["level"] == "bad" for x in res))

# ---------- 開新帳號 ----------
DIRECT = ["publish_reel.py", "yt_upload.py", "insights.py", "yt_insights.py", ".github/workflows/publish.yml", ".github/workflows/insights-daily.yml", "tools/clean_videos.py"]
COPY = ["account.py", "factory.py", "loop.py", "x_loop.py", ".github/workflows/scout.yml", "publish_buffer.py", "tools/publish_buffer.yml", ".gitignore"] + ["tools/gen/" + f for f in ("README.md", ".gitignore", "engine.js", "render.js", "style.css", "template.html", "view.py", "tts.py", "tts_lib.py", "split_voice.py", "check_video.py", "package.json", "package-lock.json")]
def cron_for(slots):
    """每個時段在 7 分和 37 分各跑一次（避開整點、第二次當保險），轉成 UTC"""
    t = [datetime.datetime(2000, 1, 2, *map(int, s.split(":"))) - datetime.timedelta(hours=8) for s in slots]
    return "".join(f'    - cron: "{x.minute} {x.hour} * * *"\n' for m in (7, 37) for x in (y + datetime.timedelta(minutes=m) for y in t))
def new(a):
    dst = os.path.abspath(a.folder)
    if os.path.exists(dst) and os.listdir(dst): raise SystemExit(f"{dst} 不是空的，換一個資料夾名稱。")
    if not re.fullmatch(r"[\w-]+/[\w.-]+", a.repo): raise SystemExit("--repo 要寫成 GitHub帳號/repo名")
    if not re.fullmatch(r"[A-Za-z0-9._]{1,30}", a.handle): raise SystemExit("--handle 只能是英文、數字、點、底線，不用加 @")
    slots = a.slots.split(",")
    if not all(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", s) for s in slots): raise SystemExit("--slots 要像 18:00,21:00")
    services = a.services.split(",")
    if bad := set(services) - {"instagram", "tiktok", "youtube", "threads", "facebook", "twitter"}: raise SystemExit(f"--services 不認得 {bad}（X 要寫 twitter）")
    if len(services) > 3 and not a.direct: print("△ 超過 3 個平台，Buffer 免費方案不夠用。")
    old = acc()
    if a.handle == old["handle"] or a.repo.lower() == old["repo"].lower(): raise SystemExit("新帳號的 handle 和 repo 不能和現在這個一樣。")
    for f in COPY + (DIRECT if a.direct else []):
        os.makedirs(os.path.dirname(os.path.join(dst, f)), exist_ok=True); shutil.copy2(os.path.join(HERE, f), os.path.join(dst, f))
    owner, name = a.repo.split("/"); site = a.site or ""
    A = {"handle": a.handle, "name": a.name, "repo": a.repo, "pages_base": f"https://{owner.lower()}.github.io/{name}", "ig_user_id": "", "fb_page_name": a.fb_page or a.name, "youtube": not a.no_youtube,
         "rivals": [x.strip().lstrip("@") for x in (a.rivals or "").split(",") if x.strip()], "slots": slots, "bio_phrase": "連結在個人檔案", "fb_link": site and f"https://{site}/?utm_source=fb&utm_medium=post&utm_content={{tag}}", "yt_default_tags": a.tags.split(",") if a.tags else [a.name],
         "voice": old["voice"], "audio_bitrate": "128k", "foot": {"ig": f"追蹤 @{a.handle}", "yt": "訂閱頻道"}, "site_card": {"url": site, "sub": a.name} if site else {},
         "ad_ig": f"📌 {site}：連結在個人檔案" if site else "", "ad_yt": f"📌 {site}" if site else "",
         "caption_ig": "{ask}\n\n先別往下滑👇 留言你的答案\n\n.\n.\n.\n解答：{ans}\n\n{share}\n追蹤我，每天一題\n\n{ad_ig}\n\n{tags}", "caption_yt": "{ask}\n\n先在留言寫下你的答案。\n\n解答：{ans}\n\n{tags}\n\n{ad_yt}"}
    if a.template == "plain":    # 不限題材：沒有「解答」「每天一題」這種出題帳號的字
        A.update({"look": "plain", "series": "", "colors": {"paper": "#ffffff", "ink": "#1d1d1f", "red": "#d8281b", "hl": "#ffe14d"}, "length": [8, 90], "yt_category": "22", "caption_ig": "{ask}\n\n{ans}\n\n{share}\n\n{ad_ig}\n\n{tags}", "caption_yt": "{ask}\n\n{ans}\n\n{tags}\n\n{ad_yt}"})
    else: A["series"] = "每天一題"
    A["template"] = a.template; A["rules"] = {"win_reach": "auto"}; src = old.get("scout_from") or (old["repo"] if old.get("via") != "buffer" else "")
    if src and not a.direct: A.update({"scout_from": src, "scout_key": secrets.token_hex(4)})       # 找爆款由舊帳號代查；代號看不出是哪個帳號
    if not a.direct: A.update({"via": "buffer", "services": services, "youtube": "youtube" in services, "caption_short": "{ask}" if a.template == "plain" else "{ask}\n\n留言你的答案"}); [A.pop(k) for k in ("ig_user_id", "fb_page_name", "fb_link")]
    w = lambda f, s: (os.makedirs(os.path.dirname(os.path.join(dst, f)) or dst, exist_ok=True), open(os.path.join(dst, f), "w", encoding="utf-8", newline="\n").write(s))
    w("loop/patterns.json", json.dumps({**{k: v for k, v in json.load(open(os.path.join(HERE, "loop", "patterns.json"), encoding="utf-8")).items() if k != "videos"}, "_說明": "題材和版型的分類，第一次用到就會自動加進來", "topics": [], "formats": {}, "videos": {}}, ensure_ascii=False, indent=1) + "\n")
    w("account.json", json.dumps(A, ensure_ascii=False, indent=1) + "\n"); w("queue.json", "[]\n"); w("videos/.gitkeep", "")
    w("index.html", f'<!DOCTYPE html><html lang="zh-Hant"><meta charset="utf-8"><title>{a.name}</title><h1>{a.name}</h1><p>Instagram：<a href="https://www.instagram.com/{a.handle}/">@{a.handle}</a></p></html>\n')
    w("README.md", f"# {a.name}（@{a.handle}）\n\n帳號設定都在 `account.json`，操作都用 `python factory.py`（不加參數會列出說明）。\n")
    p = os.path.join(dst, ".github/workflows/publish.yml")
    if not a.direct: w(".github/workflows/publish.yml", open(os.path.join(HERE, "tools/publish_buffer.yml"), encoding="utf-8").read().replace("__CRON__", "    - cron: \"0 0 1 1 *\"\n"))
    s = open(p, encoding="utf-8").read()
    s, n = re.subn(r"  schedule:\n.*?(?=  (?:push|workflow_dispatch):)", lambda m: "  schedule:\n" + cron_for(slots), s, count=1, flags=re.S); assert n == 1
    y = os.path.join(dst, ".github/workflows/scout.yml"); c = open(y, encoding="utf-8").read(); assert "43 17 * * 0,3" in c
    open(y, "w", encoding="utf-8", newline="\n").write(c.replace("43 17 * * 0,3", "43 19 * * 0,3").replace("01:43，排在每日數據快照之後", "03:43，排在舊帳號代查之後"))
    open(p, "w", encoding="utf-8", newline="\n").write(s)
    # 留一支當範例：拿掉寫死的舊帳號片尾，改由 account.json 帶
    ex = json.load(open(os.path.join(GEN, "specs", "110_catdog.json"), encoding="utf-8")); ex["id"] = "001_example"
    ex["scenes"] = [{k: v for k, v in x.items() if k not in ("foot", "footAt")} for x in ex["scenes"] if x["type"] != "site"]; ex["narration"] = [n for n in ex["narration"] if n["id"] != "LS"]
    ex.pop("series", None); ex["pattern"] = {"topic": "應用題", "format": "判決開場"}; ex["verify"] = ["6 == 3*2", "3*6 != 2"]
    ex["post"] = {"title": "範例：貓是狗的3倍", "ask": "貓有 x 隻、狗有 y 隻，貓的數量是狗的 3 倍。列式是 3x＝y，還是 x＝3y？", "ans": "x＝3y。代一組數字檢查：狗 2 隻，貓就是 6 隻。", "share": "拿去考你爸媽 📤",
                  "tags": "#數學 #應用題", "yt_title": "貓是狗的3倍，寫成3x=y？錯！", "yt_tags": ["數學", "應用題"]}
    if a.template == "plain": ex = {"id": "001_example", "_說明": "通用卡片範例：每個場景是大標題、圖片（image，可省略）、重點。[[ ]] 裡的字會變色。facts 每條寫出處；整支沒有事實就改成 no_facts: true", "voice": ex["voice"], "tag": "",
        "narration": [{"id": "L1", "tts": "這是第一句，先講最重要的事。", "sub": "先講最重要的事"}, {"id": "L2", "tts": "第二句，說原因。", "sub": "說原因"}, {"id": "L3", "tts": "第三句，給一個例子。", "sub": "給一個例子"}, {"id": "L4", "tts": "最後，告訴大家可以怎麼做。", "sub": "可以怎麼做"}],
        "scenes": [{"type": "card", "from": "L1", "headline": ["一句話說完", "[[最重要的事]]"]}, {"type": "card", "from": "L2", "headline": ["為什麼？"], "lines": [{"text": "原因一", "at": "L2"}, {"text": "[[例子]]", "at": "L3"}]}, {"type": "cta", "from": "L4", "lines": ["覺得有用", "[[傳給朋友]]"]}],
        "facts": [{"claim": "範例：片子裡說的事實", "source": "https://"}], "pattern": {"topic": "範例", "format": "重點卡片"}, "post": {"title": "範例", "ask": "第一行文案", "ans": "補充說明", "share": "", "tags": "#標籤", "yt_title": "範例標題", "yt_tags": ["標籤"]}}
    w("tools/gen/specs/001_example.json", json.dumps(ex, ensure_ascii=False, indent=1) + "\n")
    left = [f for r, _, fs in os.walk(dst) for f in (os.path.join(r, x) for x in fs) if re.search(rb"jh\.study|jhstudy|allcorrectlearn|megaking0801|17841466093914816", open(f, "rb").read().replace(f'"scout_from": "{src}"'.encode(), b""))]     # 請誰代查是故意留的
    left = [f for f in left if os.path.relpath(f, dst).replace(os.sep, "/") not in ("factory.py", "tools/gen/engine.js", "tools/gen/README.md")]
    own = {x.lower() for x in (owner, site) if x}
    if left and not (own & {"megaking0801", "allcorrectlearn.com"}): raise SystemExit(f"還留著舊帳號的字，不要用這份：{left}")
    print(f"新帳號資料夾做好了：{dst}\n接著：cd 到那個資料夾，跑 python factory.py golive")

def secret(repo, name, val): run(["gh", "secret", "set", name, "--repo", repo], input=val, text=True, capture_output=True); print("  已存", name)
def rivals(a):
    A = acc(); names = [x.strip().lstrip("@") for x in a.names.split(",") if x.strip()]
    if bad := [x for x in names if not re.fullmatch(r"[A-Za-z0-9._]{1,30}", x)]: raise SystemExit(f"帳號名稱不對：{bad}")
    if len(names) < 3: print("△ 建議至少 3 個同類帳號。")
    A["rivals"] = names; open(os.path.join(HERE, "account.json"), "w", encoding="utf-8", newline="\n").write(json.dumps(A, ensure_ascii=False, indent=1) + "\n"); print("名單已更新：", names); register(A)
def register(A):
    """把同類帳號名單交給舊帳號的 repo 代查：那邊本來就有 IG 權杖，新帳號不用再去 Meta 申請"""
    if not (A.get("scout_from") and A.get("rivals")): return
    p = f"repos/{A['scout_from']}/contents/loop/shared/{A['scout_key']}.json"; sha = out(["gh", "api", p, "--jq", ".sha"])
    body = {"message": "scout: update shared list", "content": base64.b64encode((json.dumps({"rivals": A["rivals"], "rivals_watch": A.get("rivals_watch", [])}) + "\n").encode()).decode(), **({"sha": sha} if sha else {})}
    ok = run(["gh", "api", "-X", "PUT", p, "--input", "-"], check=False, input=json.dumps(body), capture_output=True, text=True).returncode == 0 and run(["gh", "workflow", "run", "scout.yml", "--repo", A["scout_from"]], check=False, capture_output=True, text=True).returncode == 0
    print("  找爆款：已交給舊帳號的 repo 代查，幾分鐘後就有第一份結果。" if ok else f"  △ 找爆款還沒接上（{A['scout_from']} 寫不進去或還沒有 scout），不影響發片。之後跑 python factory.py rivals 名單 再試。")
def golive(_):
    A = acc(); repo = A["repo"]
    if run(["gh", "auth", "status"], check=False, capture_output=True).returncode: run(["gh", "auth", "login", "-w", "-s", "workflow"])
    if out(["gh", "repo", "view", repo, "--json", "name"]) is None:
        pub = A.get("via") != "buffer"; print(f"要開一個{'公開' if pub else '私人'}的 GitHub repo：{repo}" + ("\n（公開是因為 IG 要從公開網址抓影片，免費帳號的 Pages 也只能用公開 repo。影片和文案別人看得到，金鑰看不到。）" if pub else ""))
        if input("輸入 y 繼續：").strip().lower() != "y": raise SystemExit("沒有開 repo。")
        run(["gh", "repo", "create", repo, "--public" if pub else "--private"])
    have = json.loads(out(["gh", "secret", "list", "--repo", repo, "--json", "name", "--jq", "[.[].name]"]) or "[]")
    for n, label, must in [("BUFFER_API_KEY", "Buffer 金鑰（publish.buffer.com/settings/api）", True)] if A.get("via") == "buffer" else SECRETS:     # 先放金鑰再推程式，排程才不會一開始就失敗
        if n in have: print("  已有", n); continue
        v = getpass.getpass(f"貼上 {label}（畫面不會顯示）：").strip()
        if v: secret(repo, n, v)
        elif must: raise SystemExit(f"{n} 一定要有，拿到後再跑一次 golive，會從這裡接著做。")
    if A.get("via") != "buffer" and A.get("youtube") and "YT_REFRESH_TOKEN" not in have: youtube(None)
    if not os.path.isdir(os.path.join(HERE, ".git")): run(["git", "init", "-q", "-b", "main"])
    run(["git", "add", "-A"])
    if run(["git", "diff", "--cached", "--quiet"], check=False).returncode: run(["git", "commit", "-q", "-m", "new account"])
    if not out(["git", "remote"]): run(["git", "remote", "add", "origin", f"https://github.com/{repo}.git"])
    run(["gh", "auth", "setup-git"]); run(["git", "push", "-q", "-u", "origin", "main"])
    if A.get("via") != "buffer" and out(["gh", "api", f"repos/{repo}/pages"]) is None: run(["gh", "api", "-X", "POST", f"repos/{repo}/pages", "-f", "source[branch]=main", "-f", "source[path]=/"], capture_output=True, text=True)
    print("測試授權（不會發片）…"); time.sleep(8)
    run(["gh", "workflow", "run", "publish.yml", "--repo", repo, "-f", "mode=check"]); time.sleep(8)
    rid = out(["gh", "run", "list", "--repo", repo, "--workflow", "publish.yml", "--event", "workflow_dispatch", "-L", "1", "--json", "databaseId", "--jq", ".[0].databaseId"])
    if run(["gh", "run", "watch", rid, "--repo", repo, "--exit-status"], check=False).returncode:
        run(["gh", "run", "view", rid, "--repo", repo, "--log-failed"], check=False); raise SystemExit("授權測試沒過，看上面的訊息。改好後再跑一次 golive。")
    register(A); print("完成。佇列裡有片，時間一到就會自己發。")

# ---------- YouTube 授權 ----------
YT_SCOPES = " ".join("https://www.googleapis.com/auth/" + s for s in ("youtube.upload", "youtube.readonly", "yt-analytics.readonly"))
def yt_exchange(cid, sec, code, redirect, token_url="https://oauth2.googleapis.com/token"):
    d = urllib.parse.urlencode(dict(code=code, client_id=cid, client_secret=sec, redirect_uri=redirect, grant_type="authorization_code")).encode()
    with urllib.request.urlopen(token_url, d, timeout=60) as r: t = json.load(r)
    if not t.get("refresh_token"): raise SystemExit("Google 沒有給長期權杖，再跑一次。")
    return t["refresh_token"]
def youtube(_):
    import webbrowser
    A = acc(); print("YouTube：請沿用原本已經能公開上傳的那個 Google 專案（新專案上傳的影片會被 YouTube 鎖成私人，要先過審核）。")
    cid = input("Google 用戶端 ID（可在 console.cloud.google.com 的憑證頁看到，留空＝先不接 YouTube）：").strip()
    if not cid: print("  先跳過 YouTube，之後跑 python factory.py youtube 再接。"); return
    sec = getpass.getpass("用戶端密鑰（畫面不會顯示）：").strip(); state = secrets.token_urlsafe(16); got = {}
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}
            if q.get("state") == state: got.update(q)
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write("好了，可以關掉這頁。".encode())
        def log_message(self, *a): pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), H); srv.timeout = 300; red = f"http://127.0.0.1:{srv.server_port}"
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(dict(client_id=cid, redirect_uri=red, response_type="code", scope=YT_SCOPES, access_type="offline", prompt="consent", state=state))
    print("瀏覽器會打開，登入後選新帳號的頻道。沒打開就自己貼這個網址：\n", url); webbrowser.open(url)
    end = time.time() + 300
    while not got and time.time() < end: srv.handle_request()
    if "code" not in got: raise SystemExit(f"沒有拿到授權：{got.get('error', '等太久')}")
    tok = yt_exchange(cid, sec, got["code"], red)
    for n, v in (("YT_CLIENT_ID", cid), ("YT_CLIENT_SECRET", sec), ("YT_REFRESH_TOKEN", tok)): secret(A["repo"], n, v)

# ---------- 做片、排片 ----------
def verify(spec):
    """spec["verify"] 是一串算式，每一條都要成立，例如 "(-5+1)**2 == 16"。答案不能只靠人看。"""
    import sympy
    ex = spec.get("verify") or []; bad = []
    for e in ex:
        if not re.fullmatch(r"[\w\s+\-*/().,=<>!%]+", e) or "__" in e: raise SystemExit(f"驗算式有不允許的字：{e}")
        if not eval(e, {"__builtins__": {}, **{n: getattr(sympy, n) for n in ("sqrt", "Rational", "Abs", "pi", "sin", "cos", "tan", "rad", "factorial")}}): bad.append(e)
    if bad: raise SystemExit(f"驗算不成立，停下來：{bad}")
    return len(ex)
def queue(it):
    if acc().get("paused"):     # 帳號暫停中（後台網站設的）：新排的也先停著，恢復時一起放行
        it["status"] = "paused"; print("△ 帳號暫停中，這一則先標成暫停。")
        if it.get("yt_status") == "pending": it["yt_status"] = "paused"
    qf = os.path.join(HERE, "queue.json"); q = json.load(open(qf, encoding="utf-8")) + [it]; q.sort(key=slot_dt)
    with open(qf + ".tmp", "w", encoding="utf-8", newline="\n") as f: json.dump(q, f, ensure_ascii=False, indent=1)
    os.replace(qf + ".tmp", qf); print(f"已排進 {it['date']} {it['time']}" + (f"，發到 {'、'.join(it['services'])}" if it.get("services") else "") + "。git commit、push 之後才會生效。")
def share_slots(A, q, to):
    """只有發到同一個平台的才算佔用時段：X 的文字貼文不會擋到 IG 的影片"""
    return [x for x in q if set(to) & set(x.get("services") or A.get("services", to))]
def post(a):
    """不限題材：純文字、圖片、任何來源做好的影片，都進同一個佇列。只在用 Buffer 的帳號能用。"""
    A = acc()
    if A.get("via") != "buffer": raise SystemExit("這個帳號不是用 Buffer 發，發片程式只認得 make 做的短片。")
    import publish_buffer as B
    q = json.load(open(os.path.join(HERE, "queue.json"), encoding="utf-8")); to = a.to.split(",") if a.to else A["services"]; text = {}
    if a.text: text["default"] = a.text.replace("\\n", "\n")
    for x in a.each or []:
        s, eq, t = x.partition("=")
        if not eq or s not in to: raise SystemExit(f"--for 要寫成 平台=文案，而且平台要在 --to 裡：{x[:40]}")
        text[s] = t.replace("\\n", "\n")
    title = a.title or next((l.strip() for t in text.values() for l in t.split("\n") if l.strip()), "")[:60]
    if not title: raise SystemExit("至少要有 --text 或 --title。")
    now = datetime.datetime.now(TW).replace(tzinfo=None); sid = "p" + now.strftime("%y%m%d%H%M%S")
    if a.at:
        try: t = datetime.datetime.strptime(a.at, "%Y-%m-%d %H:%M")
        except ValueError: raise SystemExit('--at 要寫成 "2026-12-30 12:00"（台灣時間）')
        if t < now + datetime.timedelta(minutes=15): raise SystemExit("--at 至少要在 15 分鐘之後。")
        date, slot = t.strftime("%Y-%m-%d"), t.strftime("%H:%M")
    else: date, slot = next(free_slots(share_slots(A, q, to), A["slots"], now))
    src = [os.path.abspath(f) for f in a.media or []]; it = {"id": sid, "date": date, "time": slot, "title": title, "services": to, "text": text, "media": src, "status": "pending"}
    if a.yt_title: it["yt_title"] = a.yt_title
    if a.source: it["sources"] = a.source
    if a.topic or a.format: it["pattern"] = {"topic": a.topic or "未分類", "format": a.format or "未分類"}
    it.update({k: v for k, v in (("imitates", a.imitates), ("variant_of", a.variant_of)) if v}); err = B.problems(it)
    seen = {(s, B.text_for(s, x)) for x in q if "text" in x for s in B.services(x)}
    err += [f"{s} 已經排過一模一樣的文案" for s in to if (s, B.text_for(s, it)) in seen]
    if err: raise SystemExit("這一則排不進去：\n  " + "\n  ".join(err))
    if a.imitates:      # 仿做的文案也要過同一個照抄檢查
        with tempfile.TemporaryDirectory() as t:
            json.dump({"imitates": a.imitates, "pattern": it.get("pattern"), "texts": [title, *text.values()]}, open(p := os.path.join(t, "s.json"), "w", encoding="utf-8"), ensure_ascii=False); run([sys.executable, os.path.join(HERE, "loop.py"), "check", p])
    if not a.source and any(re.search(r"\d", t) for t in text.values()): print("△ 文案裡有數字，但沒寫出處（--source 網址）。發之前先確認是對的。")
    os.makedirs(os.path.join(HERE, "videos"), exist_ok=True); it["media"] = []
    for k, f in enumerate(src): n = f"videos/{sid}_{k + 1}{os.path.splitext(f)[1].lower()}"; shutil.copy2(f, os.path.join(HERE, n)); it["media"].append(n)
    if a.topic or a.format: learn_tags(it["pattern"])
    queue(it)
def learn_tags(g):
    """新題材、新版型第一次出現就記下來，loop.py 才認得"""
    pf = os.path.join(HERE, "loop", "patterns.json"); p = json.load(open(pf, encoding="utf-8")); old = json.dumps(p)
    if g["topic"] not in p["topics"]: p["topics"].append(g["topic"])
    p["formats"].setdefault(g["format"], {})
    if json.dumps(p) != old: open(pf, "w", encoding="utf-8", newline="\n").write(json.dumps(p, ensure_ascii=False, indent=1) + "\n")
def free_slots(q, slots, now):
    used = {(x["date"], x.get("time", "18:00")) for x in q}; d = now.date()
    while True:
        for s in sorted(slots):
            if (d.isoformat(), s) not in used and datetime.datetime.fromisoformat(f"{d}T{s}") > now + datetime.timedelta(hours=1): yield d.isoformat(), s
        d += datetime.timedelta(days=1)
def build_item(A, sid, p, date, t):
    f = {**{k: p.get(k, "") for k in ("ask", "ans", "share", "tags")}, "ad_ig": A["ad_ig"], "ad_yt": A["ad_yt"]}
    tidy = lambda s: re.sub(r"\n{3,}", "\n\n", s).strip()
    it = {"date": date, "time": t, "title": p["title"], "video_url": f"{A.get('pages_base', '')}/videos/{sid}.mp4", "caption": tidy(A["caption_ig"].format(**f)), "status": "pending", "video_file": f"videos/{sid}_yt.mp4",
          "yt_status": "pending" if A.get("youtube") else "off", "yt_title": p["yt_title"], "yt_description": tidy(A["caption_yt"].format(**f)), "yt_tags": p["yt_tags"]}
    if p.get("services"): it["services"] = p["services"]
    if extra := set(it.get("services", [])) - set(A.get("services", [])): raise SystemExit(f"account.json 的 services 沒有 {extra}")
    if A.get("caption_short"): it["short"] = A["caption_short"].format(**f)
    err = []
    if len(it.get("short", "")) > 140 and {"threads", "twitter"} & set(it.get("services") or A.get("services", [])): err.append("題目太長，Threads／X 的短文案超過 140 字")
    if len(it["caption"]) > 2200: err.append("IG 文案超過 2,200 字")
    if it["caption"].count("#") > 30: err.append("IG 標籤超過 30 個")
    if len(it["yt_title"]) > 100: err.append("YT 標題超過 100 字")
    if len(it["yt_description"].encode()) > 5000: err.append("YT 說明太長")
    if err: raise SystemExit("；".join(err))
    return it
def make(a):
    A = acc(); path = os.path.abspath(a.spec); spec = json.load(open(path, encoding="utf-8")); sid = spec["id"]; qf = os.path.join(HERE, "queue.json"); q = json.load(open(qf, encoding="utf-8"))
    if not re.fullmatch(r"[\w-]+", sid): raise SystemExit("spec 的 id 只能用英文、數字、底線")
    n = verify(spec); print(f"驗算 {n} 條，都成立" if n else "這支沒有驗算式")
    facts = spec.get("facts") or []; nosrc = [f for f in facts if not (isinstance(f, dict) and f.get("claim") and f.get("source"))]
    if a.queue:     # 會被擋下的事先檢查，不要等片子算完才說
        if not a.voice and not a.reuse: raise SystemExit("內建配音只能當草稿，不能發。用 --voice 給正式配音檔。")
        if nosrc: raise SystemExit(f"facts 每一條都要有 claim（說了什麼）和 source（出處網址）：{nosrc}")
        if not n and not facts and not (spec.get("no_facts") and A.get("template") != "quiz"): raise SystemExit("要排片的 spec 一定要有 verify 驗算式，或 facts 事實出處" + ("。" if A.get("template", "quiz") == "quiz" else "；整支都是心情或意見、沒有事實，就寫 \"no_facts\": true。"))
        if spec.get("imitates"): run([sys.executable, os.path.join(HERE, "loop.py"), "check", path])     # 仿做的片，先確認沒有照抄原片
        if "post" not in spec: raise SystemExit("spec 少了 post（文案、標籤、YT 標題）。")
        if any(x.get("video_url", "").endswith(f"/{sid}.mp4") or x["title"] == spec["post"]["title"] for x in q): raise SystemExit("這支已經在佇列裡（同檔名或同標題）。")
        build_item(A, sid, spec["post"], "2000-01-01", "18:00")
    py = sys.executable
    draft = os.path.join(GEN, "out", sid, "DRAFT_VOICE")    # 記住 out/ 裡的配音是不是內建草稿，免得 --reuse 把草稿發出去
    if a.queue and not a.voice and os.path.exists(draft): raise SystemExit("out/ 裡是內建的草稿配音，不能發。用 --voice 給正式配音檔。")
    if a.voice: run([py, "split_voice.py", path, os.path.abspath(a.voice)], cwd=GEN); os.path.exists(draft) and os.remove(draft)
    elif not a.reuse: os.makedirs(os.path.dirname(draft), exist_ok=True); open(draft, "w").close()
    r = run([py, "tts.py", path] + (["--reuse"] if a.voice or a.reuse else []), cwd=GEN, stdout=subprocess.PIPE, text=True, encoding="utf-8"); print(r.stdout)
    o = os.path.join(GEN, "out", sid); nar = json.load(open(os.path.join(o, "narration.json"), encoding="utf-8")); wrong = [l["id"] for l in nar["lines"] if not l["asr_ok"]]
    if wrong and a.queue and not a.heard: raise SystemExit(f"這幾句回聽的數字對不上：{wrong}。聽過確認沒問題再加 --heard。")
    run(["node", "render.js", path], cwd=GEN)
    cta = next((x["from"] for x in reversed(spec["scenes"]) if x["type"] == "cta"), None); t = max(0, round(next(l["start"] for l in nar["lines"] if l["id"] == cta) - 0.7, 2)) if cta else 0     # 沒有片尾就兩版都整支畫
    run(["node", "render.js", path, "--variant", "yt", "--share", str(t)], cwd=GEN); run(["node", "render.js", path, "--sheet"], cwd=GEN, stdout=subprocess.DEVNULL)
    mp4 = [os.path.join(o, sid + s + ".mp4") for s in ("", "_yt")]; ok = run([py, "check_video.py", *mp4], cwd=GEN, check=False).returncode == 0
    print("總覽圖：", os.path.join(o, "sheet.jpg"))
    if not a.queue: return
    if not ok: raise SystemExit("機器檢查沒過，沒有排進佇列。")
    date, slot = next(free_slots(share_slots(A, q, spec["post"].get("services") or A.get("services", [""])), A["slots"], datetime.datetime.now(TW).replace(tzinfo=None)))
    os.makedirs(os.path.join(HERE, "videos"), exist_ok=True)
    for f in mp4: shutil.copy2(f, os.path.join(HERE, "videos"))
    it = build_item(A, sid, spec["post"], date, slot); it.update({k: spec[k] for k in ("pattern", "variant_of", "imitates") if spec.get(k)})     # loop.py learn 靠這些算哪種做法有效
    if it.get("pattern"): learn_tags(it["pattern"])
    queue(it)

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="c")
    s.add_parser("machine").set_defaults(f=machine); s.add_parser("golive").set_defaults(f=golive); s.add_parser("youtube").set_defaults(f=youtube)
    d = s.add_parser("doctor"); d.add_argument("--json", action="store_true"); d.set_defaults(f=doctor)
    n = s.add_parser("new"); n.add_argument("folder"); n.set_defaults(f=new)
    for k in ("handle", "name", "repo"): n.add_argument("--" + k, required=True)
    n.add_argument("--slots", default="18:00,21:00"); n.add_argument("--site", help="導流網站，例如 example.com"); n.add_argument("--fb-page"); n.add_argument("--rivals", help="同類帳號，逗號分開，找爆款用"); n.add_argument("--tags", help="YT 預設標籤，逗號分開"); n.add_argument("--no-youtube", action="store_true"); n.add_argument("--direct", action="store_true"); n.add_argument("--template", choices=["plain", "quiz"], default="plain", help="plain＝不限題材（預設）；quiz＝像國中帳號那樣出題、給解答"); n.add_argument("--services", default="instagram,tiktok,youtube", help="Buffer 免費方案最多 3 個；可選 instagram,tiktok,youtube,threads,facebook,twitter")
    m = s.add_parser("make"); m.add_argument("spec"); m.add_argument("--voice"); m.add_argument("--reuse", action="store_true", help="用 out/ 裡已切好的配音"); m.add_argument("--queue", action="store_true"); m.add_argument("--heard", action="store_true"); m.set_defaults(f=make)
    t = s.add_parser("post"); t.set_defaults(f=post)
    for k, h in (("text", "各平台共用的文案，換行寫 \\n"), ("to", "發到哪些平台，逗號分開；不寫就全部"), ("title", "自己看的標題"), ("yt-title", "YouTube 標題"), ("at", "指定時間；不寫就排進下一個空檔"), ("topic", "題材分類，算成效用"), ("format", "版型分類，算成效用"), ("imitates", "仿哪一支（短代碼）"), ("variant-of", "是哪一則的變化版")): t.add_argument("--" + k, help=h)
    t.add_argument("--for", dest="each", action="append", metavar="平台=文案"); t.add_argument("--media", nargs="+"); t.add_argument("--source", nargs="+", help="文案裡事實的出處網址")
    r = s.add_parser("rivals"); r.add_argument("names"); r.set_defaults(f=rivals)
    a = p.parse_args(); a.f(a) if a.c else p.print_help()
if __name__ == "__main__": main()
