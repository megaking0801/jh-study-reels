"""抓 IG 每支 Reels 的成效，寫到 insights.json 並印出表格。用法：python3 insights.py（token 在 ig_token.txt）"""
import json, os, sys, datetime, urllib.request, urllib.parse
HOST, API = "https://graph.facebook.com", "v25.0"
HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN = open(os.path.join(HERE, "ig_token.txt")).read().strip()
UID = os.environ.get("IG_USER_ID", "17841466093914816")

def get(path, **p):
    p["access_token"] = TOKEN
    try:
        with urllib.request.urlopen(f"{HOST}/{API}/{path}?" + urllib.parse.urlencode(p), timeout=60) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        return {"error": e.read().decode()[:300]}

METRICS = ["views", "reach", "likes", "comments", "shares", "saved", "total_interactions",
           "ig_reels_avg_watch_time", "ig_reels_video_view_total_time"]
# 2025-12 起 API 提供：前 3 秒滑走率（估計值）、轉發數。另外單獨抓，抓不到就留空，不影響上面那一批。
EXTRA = ["reels_skip_rate", "reposts"]
media = get(f"{UID}/media", fields="id,caption,timestamp,media_product_type,permalink,like_count,comments_count", limit=50)
if "error" in media: print("media list failed:", media["error"]); sys.exit(0)
rows = []
extra_ok = None   # None＝還沒試過；False＝第一支就兩個指標都抓不到，後面不再逐個試
for m in media.get("data", []):
    row = {"id": m["id"], "time": m["timestamp"], "title": (m.get("caption") or "").split("\n")[0][:30],
           "like_count": m.get("like_count"), "comments_count": m.get("comments_count"), "permalink": m.get("permalink")}
    r = get(f"{m['id']}/insights", metric=",".join(METRICS))
    if "error" in r:
        for k in METRICS:   # 有的指標不支援就逐個試
            one = get(f"{m['id']}/insights", metric=k)
            if "error" in one:
                row[k] = None; row.setdefault("errors", {})[k] = one["error"][:200]
            else: row[k] = one["data"][0]["values"][0]["value"] if one.get("data") else None
    else:
        for d in r.get("data", []): row[d["name"]] = d["values"][0]["value"]
    e = get(f"{m['id']}/insights", metric=",".join(EXTRA))
    if "error" in e and extra_ok is not False:   # 合併請求失敗才逐個試；兩個都不支援就整批跳過，省呼叫次數
        e = {"data": []}
        for k in EXTRA:
            one = get(f"{m['id']}/insights", metric=k)
            if "error" not in one: e["data"] += one.get("data", [])
            else: row.setdefault("errors", {})[k] = one["error"][:200]
        if extra_ok is None: extra_ok = bool(e["data"])
    for d in (e.get("data") or []):
        row[d["name"]] = (d.get("values") or [{}])[0].get("value") if d.get("values") else (d.get("total_value") or {}).get("value")
        extra_ok = True
    rows.append(row)
acct = get(f"{UID}", fields="followers_count,follows_count,media_count")
out = {"fetched_at": datetime.datetime.utcnow().isoformat() + "Z", "account": acct, "media": rows}
json.dump(out, open(os.path.join(HERE, "insights.json"), "w"), ensure_ascii=False, indent=1)
print("account:", acct)
for x in rows[:1]: print("sample errors:", json.dumps(x.get("errors"), ensure_ascii=False)[:900])
for x in rows:
    print(x["time"][:16], x["title"], {k: x.get(k) for k in METRICS})

# ---- 每日快照：附加到 insights_history.csv（日期、帳號追蹤數、每支的指標），用來看 24h／72h 的成長 ----
import csv
hist = os.path.join(HERE, "insights_history.csv")
new = not os.path.exists(hist)
HDR = ["fetched_at", "followers", "media_id", "posted_at", "title", "views", "reach", "likes", "comments", "shares", "saved", "avg_watch_ms",
       "skip_rate", "reposts"]
if not new:   # 舊檔只有 12 欄：把第一行換成 14 欄的表頭，舊資料列不動（新兩欄讀出來是空的）
    with open(hist, encoding="utf-8", newline="") as f: head, _, rest = f.read().partition("\n")
    if "skip_rate" not in head:
        with open(hist, "w", encoding="utf-8", newline="") as f: f.write(",".join(HDR) + "\r\n" + rest)
with open(hist, "a", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    if new: w.writerow(HDR)
    for x in rows:
        w.writerow([out["fetched_at"], (acct or {}).get("followers_count"), x["id"], x["time"], x["title"], x.get("views"), x.get("reach"), x.get("likes"),
                    x.get("comments"), x.get("shares"), x.get("saved"), x.get("ig_reels_avg_watch_time"),
                    x.get("reels_skip_rate"), x.get("reposts")])
print("history rows appended:", len(rows))

# ---- 帳號層級：前一天（台灣時間）的個人檔案連結點擊等，寫到 acct_history.csv ----
tw = datetime.timezone(datetime.timedelta(hours=8))
today = datetime.datetime.now(tw).replace(hour=0, minute=0, second=0, microsecond=0)
day0 = today - datetime.timedelta(days=1)
ACCT_METRICS = ["profile_links_taps", "views", "reach", "accounts_engaged", "follows_and_unfollows"]
acct_row = {"day": day0.strftime("%Y-%m-%d")}
for k in ACCT_METRICS:
    r = get(f"{UID}/insights", metric=k, period="day", metric_type="total_value",
            since=int(day0.timestamp()), until=int(today.timestamp()))
    if "error" in r or not r.get("data"):
        acct_row[k] = None; print("acct metric failed:", k, (r.get("error") or "no data")[:200])
    else:
        acct_row[k] = (r["data"][0].get("total_value") or {}).get("value")
print("acct:", acct_row)
ah = os.path.join(HERE, "acct_history.csv"); newa = not os.path.exists(ah)
with open(ah, "a", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    if newa: w.writerow(["fetched_at", "day"] + ACCT_METRICS)
    w.writerow([out["fetched_at"], acct_row["day"]] + [acct_row[k] for k in ACCT_METRICS])

# ---- 還在線上的限動（24 小時內）：每則的指標，寫到 stories_history.csv ----
ST_METRICS = ["views", "reach", "navigation", "profile_visits", "profile_activity", "shares", "replies", "total_interactions"]
st = get(f"{UID}/stories", fields="id,timestamp,permalink")
srows = []
for s in (st.get("data") or []):
    row = {"id": s["id"], "time": s.get("timestamp")}
    for k in ST_METRICS:
        r = get(f"{s['id']}/insights", metric=k)
        if "error" in r or not r.get("data"): row[k] = None
        else:
            d = r["data"][0]; row[k] = (d.get("total_value") or {}).get("value") if d.get("total_value") else (d.get("values") or [{}])[0].get("value")
    srows.append(row)
print("stories:", srows if srows else st.get("error", "none live"))
sh = os.path.join(HERE, "stories_history.csv"); news = not os.path.exists(sh)
with open(sh, "a", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    if news: w.writerow(["fetched_at", "story_id", "posted_at"] + ST_METRICS)
    for x in srows: w.writerow([out["fetched_at"], x["id"], x["time"]] + [x[k] for k in ST_METRICS])

# ---- 每支 Reels／限動：看完後點了個人檔案連結（BIO_LINK_CLICKED）幾次；限動另抓 link_clicks ----
# 註：帳號層級的 profile_links_taps 只算聯絡按鈕（電話、email 等），不含個人檔案的網站連結，所以另外抓這個。
def bio_clicks(mid):
    r = get(f"{mid}/insights", metric="profile_activity", breakdown="action_type")
    if "error" in r or not r.get("data"): return None
    for b in ((r["data"][0].get("total_value") or {}).get("breakdowns") or []):
        for res in b.get("results", []):
            if "BIO_LINK_CLICKED" in (res.get("dimension_values") or []): return res.get("value")
    return 0
bh = os.path.join(HERE, "link_clicks_history.csv"); newb = not os.path.exists(bh)
with open(bh, "a", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    if newb: w.writerow(["fetched_at", "kind", "media_id", "posted_at", "title", "bio_link_clicked", "story_link_clicks"])
    # Reels 不支援 profile_activity（12/19 實測 50 支全部空白），只記限動
    for x in srows:
        lc = get(f"{x['id']}/insights", metric="link_clicks")
        lcv = None if ("error" in lc or not lc.get("data")) else ((lc["data"][0].get("total_value") or {}).get("value") if lc["data"][0].get("total_value") else (lc["data"][0].get("values") or [{}])[0].get("value"))
        w.writerow([out["fetched_at"], "story", x["id"], x["time"], "", bio_clicks(x["id"]), lcv])
print("story link rows:", len(srows))
