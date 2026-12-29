"""把發片佇列和每日數據整理成後台網站要的 data.json。只讀，不改任何檔案、不碰金鑰。
用法：python3 admin/build_data.py [輸出檔]
佇列兩種格式都讀：@jh.study.tw 的 status／yt_status／fb_id，和 Buffer 版的 buffer.{平台}.state。"""
import csv, datetime, json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
TW = datetime.timezone(datetime.timedelta(hours=8)); NOW = datetime.datetime.now(TW)
def load(name, default=None):
    p = os.path.join(ROOT, name)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else default
def rows(name):
    p = os.path.join(ROOT, name)
    return list(csv.DictReader(open(p, encoding="utf-8", newline=""))) if os.path.exists(p) else []
def tw(s, naive=datetime.timezone.utc):
    if not s: return None
    d = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=naive)).astimezone(TW).isoformat(timespec="seconds")

A = load("account.json", {"handle": "jh.study.tw", "name": "國中各科60秒看懂", "slots": ["18:00", "21:00"], "youtube": True})
Q = load("queue.json", []); IG = load("insights.json", {}); YT = load("yt_insights.json", {}); M = load("admin/manual.json", {})
REPO = A.get("repo", "megaking0801/jh-study-reels")
services = A.get("services") or ["instagram", "facebook"] + (["youtube"] if A.get("youtube") else [])
fb_from = min((x["date"] for x in Q if x.get("fb_id")), default="9999")   # 這天之前還沒開始發 FB，不算漏發
igm = {m["id"]: m for m in IG.get("media", [])}; ytm = {v["video"]: v for v in YT.get("videos", [])}

def states(x):
    if x["status"] == "cancelled": return {}
    if x.get("buffer") or A.get("via") == "buffer":
        b = x.get("buffer", {}); name = {"sent": "posted", "error": "failed"}
        return {s: name.get(b.get(s, {}).get("state"), "scheduled" if b.get(s, {}).get("id") else "pending") for s in x.get("services") or services}
    r = {"instagram": "posted" if x["status"] == "posted" else "pending"}
    if x["date"] >= fb_from: r["facebook"] = "posted" if x.get("fb_id") else "failed" if x["status"] == "posted" else "pending"
    if x.get("yt_status"): r["youtube"] = "posted" if x["yt_status"] == "posted" else "pending"
    return r

posts = []
for x in Q:
    s = states(x)
    if not s: continue
    m = igm.get(x.get("media_id"), {}); y = ytm.get(x.get("yt_id"), {}); links = {}
    if m.get("permalink"): links["instagram"] = m["permalink"]
    links.update({k: b["link"] for k, b in x.get("buffer", {}).items() if b.get("link")})
    if x.get("yt_id"): links["youtube"] = "https://www.youtube.com/shorts/" + x["yt_id"]
    posts.append({"at": f"{x['date']}T{x.get('time', '18:00')}:00+08:00", "title": x["title"], "states": s, "links": links,
                  "ig": {k: m.get(k) for k in ("reach", "views", "saved", "shares")} if m else None, "yt": {"views": y.get("views")} if y else None})
posts.sort(key=lambda p: p["at"])
cut = (NOW - datetime.timedelta(days=14)).isoformat()

def daily(rs, col):
    d = {}
    for r in rs:
        if r.get(col): d[tw(r["fetched_at"])[:10]] = int(r[col])
    return [[k, v] for k, v in sorted(d.items())]
def runs():
    """最近一次發片和抓數據的程式有沒有成功；讀不到就回傳 None，畫面會寫讀不到"""
    out = {}
    for f in ("publish.yml", "insights-daily.yml"):
        try:
            r = subprocess.run(["gh", "api", f"repos/{REPO}/actions/workflows/{f}/runs?per_page=1&status=completed"], capture_output=True, text=True, timeout=60)
            w = json.loads(r.stdout)["workflow_runs"][0]; out[f] = {"ok": w["conclusion"] == "success", "at": tw(w["created_at"]), "url": w["html_url"]}
        except Exception: out[f] = None
    return out

def tiktok(handle):
    """讀 TikTok 公開的嵌入頁（不用登入、不是官方 API，改版就可能讀不到）。讀不到回傳 None"""
    import re, urllib.request
    try:
        r = urllib.request.Request("https://www.tiktok.com/embed/@" + handle.lstrip("@"), headers={"User-Agent": "Mozilla/5.0"})
        h = urllib.request.urlopen(r, timeout=30).read().decode("utf-8", "replace")
        d = json.loads(re.search(r'id="__FRONTITY_CONNECT_STATE__"[^>]*>(.*?)</script>', h, re.S)[1])["source"]["data"]
        d = next(v for v in d.values() if isinstance(v, dict) and "videoList" in v)
        at = lambda i: datetime.datetime.fromtimestamp(int(i) >> 32, TW).isoformat(timespec="seconds")   # 影片編號的前 32 位是建立時間（排程片是上傳時間，不是發出時間）
        return {"at": NOW.isoformat(timespec="seconds"), "followers": d["userInfo"]["followerCount"],
                "videos": [{"id": v["id"], "created": at(v["id"]), "title": v["desc"].split("#")[0].strip()[:40], "views": v["playCount"]} for v in d["videoList"]]}
    except Exception as e: print("TikTok 讀不到：", e); return None
if M.get("tiktok"): M["tiktok"]["live"] = tiktok(M["tiktok"]["handle"])

data = {"generated_at": NOW.isoformat(timespec="seconds"), "accounts": [{
    "handle": A["handle"], "name": A["name"], "slots": A.get("slots", []), "services": services, "goal_reach": 3000,
    "stats_at": tw(IG.get("fetched_at")), "yt_stats_at": tw(YT.get("fetched_at")), "runs": runs(),
    "followers": {"instagram": daily(rows("insights_history.csv"), "followers"), "youtube": daily(rows("yt_channel_history.csv"), "subscriberCount")},
    "posts": [p for p in posts if p["at"] >= cut], "manual": M}]}
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "data.json")
json.dump(data, open(out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
a = data["accounts"][0]; print(out, len(a["posts"]), "則", {k: v[-1] for k, v in a["followers"].items() if v}, a["runs"])
