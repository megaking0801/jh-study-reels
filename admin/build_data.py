"""把發片佇列和每日數據整理成後台網站要的資料。只讀，不碰金鑰。
用法：python3 admin/build_data.py [輸出檔]（讀這個資料夾的 repo）。server.py 也用 build()，改成從 GitHub 讀。
佇列格式見 README「資料格式」。後台會用到的額外狀態：paused＝暫停中，off＝這個平台不發；發片程式只發 pending，所以都不會被發出去。"""
import csv, datetime, io, json, os, re, subprocess, sys, tempfile, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
TW = datetime.timezone(datetime.timedelta(hours=8))
DIRECT_TIMES = ["12:00", "18:00", "21:00"]   # 直接用 Meta 發的帳號，GitHub 只在這三個時段跑發片程式
def tw(s, naive=datetime.timezone.utc):
    if not s: return None
    d = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=naive)).astimezone(TW).isoformat(timespec="seconds")
def key(x): return x.get("id") or x.get("video_url") or f"{x['date']} {x['title']}"
def default_account(): return {"handle": "jh.study.tw", "name": "國中各科60秒看懂", "slots": ["18:00", "21:00"], "youtube": True}
def local_manual(handle):
    """repo 的 main 還沒有 manual.json 時，用跟程式一起裝到主機的那份（只給同一個帳號用）"""
    try: M = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "manual.json"), encoding="utf-8"))
    except OSError: return {}
    return M if M.get("tiktok", {}).get("handle", "").lstrip("@") == handle.lstrip("@") else {}
def account_services(A): return A.get("services") or ["instagram", "facebook"] + (["youtube"] if A.get("youtube") else [])
def handed(x): return any(b.get("id") for b in x.get("buffer", {}).values())

def states(x, A, fb_from):
    if x["status"] == "cancelled": return {}
    st = lambda v: v if v in ("posted", "paused", "off") else "pending"
    if x.get("buffer") or A.get("via") == "buffer":
        b = x.get("buffer", {}); name = {"sent": "posted", "error": "failed"}
        return {s: name.get(b.get(s, {}).get("state"), "scheduled" if b.get(s, {}).get("id") else st(x["status"])) for s in x.get("services") or account_services(A)}
    r = {"instagram": st(x["status"])}
    if x["date"] >= fb_from: r["facebook"] = ("posted" if x.get("fb_id") else "failed") if x["status"] == "posted" else st(x["status"])
    if x.get("yt_status"): r["youtube"] = st(x["yt_status"])
    return r

def tiktok(handle):
    """讀 TikTok 公開的嵌入頁（不用登入、不是官方 API，改版就可能讀不到）。讀不到回傳 None"""
    try:
        r = urllib.request.Request("https://www.tiktok.com/embed/@" + handle.lstrip("@"), headers={"User-Agent": "Mozilla/5.0"})
        h = urllib.request.urlopen(r, timeout=30).read().decode("utf-8", "replace")
        d = json.loads(re.search(r'id="__FRONTITY_CONNECT_STATE__"[^>]*>(.*?)</script>', h, re.S)[1])["source"]["data"]
        d = next(v for v in d.values() if isinstance(v, dict) and "videoList" in v)
        at = lambda i: datetime.datetime.fromtimestamp(int(i) >> 32, TW).isoformat(timespec="seconds")   # 影片編號的前 32 位是建立時間（排程片是上傳時間，不是發出時間）
        return {"at": datetime.datetime.now(TW).isoformat(timespec="seconds"), "followers": d["userInfo"]["followerCount"],
                "videos": [{"id": v["id"], "created": at(v["id"]), "title": v["desc"].split("#")[0].strip()[:40], "views": v["playCount"]} for v in d["videoList"]]}
    except Exception as e: print("TikTok 讀不到：", e); return None

def tiktok_cached(handle, keep):
    """一小時最多讀一次；讀不到（例如 429 太頻繁）就用上次讀到的，畫面會標上次的時間"""
    now = datetime.datetime.now(TW)
    try: old = json.load(open(keep, encoding="utf-8"))
    except (OSError, ValueError): old = {}
    if old.get("tried") and now - datetime.datetime.fromisoformat(old["tried"]) < datetime.timedelta(hours=1): return old.get("good")
    good = tiktok(handle) or old.get("good")
    json.dump({"tried": now.isoformat(), "good": good}, open(keep, "w", encoding="utf-8"), ensure_ascii=False)
    return good

def build(read, runs, keep):
    """read(檔名) 回傳文字或 None；runs(workflow 檔名) 回傳最近一次執行結果或 None；keep 是放 TikTok 上次數字的檔案"""
    now = datetime.datetime.now(TW)
    def load(n, d): t = read(n); return json.loads(t) if t else d
    def rows(n): return list(csv.DictReader(io.StringIO(read(n) or "")))
    has = read("account.json") is not None
    A = load("account.json", default_account()); Q = load("queue.json", []); IG = load("insights.json", {}); YT = load("yt_insights.json", {}); M = load("admin/manual.json", None) or local_manual(A["handle"])
    if M.get("tiktok", {}).get("handle", "").lstrip("@") != A["handle"]: M = {}   # 新帳號是從這個 repo 複製的，不要沿用別人的登記
    if M: M["tiktok"]["live"] = tiktok_cached(A["handle"], keep)
    fb_from = min((x["date"] for x in Q if x.get("fb_id")), default="9999")   # 這天之前還沒開始發 FB，不算漏發
    igm = {m["id"]: m for m in IG.get("media", [])}; ytm = {v["video"]: v for v in YT.get("videos", [])}; posts = []
    for x in Q:
        s = states(x, A, fb_from)
        if not s: continue
        m = igm.get(x.get("media_id"), {}); y = ytm.get(x.get("yt_id"), {}); links = {k: b["link"] for k, b in x.get("buffer", {}).items() if b.get("link")}
        if m.get("permalink"): links["instagram"] = m["permalink"]
        if x.get("yt_id"): links["youtube"] = "https://www.youtube.com/shorts/" + x["yt_id"]
        posts.append({"key": key(x), "at": f"{x['date']}T{x.get('time', '18:00')}:00+08:00", "title": x["title"], "states": s, "links": links, "handed": handed(x),
                      "ig": {k: m.get(k) for k in ("reach", "views", "saved", "shares")} if m else None, "yt": {"views": y.get("views")} if y else None})
    posts.sort(key=lambda p: p["at"]); cut = (now - datetime.timedelta(days=14)).isoformat()
    def daily(rs, col):
        d = {}
        for r in rs:
            if r.get(col): d[tw(r["fetched_at"])[:10]] = int(r[col])
        return [[k, v] for k, v in sorted(d.items())]
    return {"handle": A["handle"], "name": A["name"], "slots": A.get("slots", []), "services": account_services(A), "via": A.get("via", "direct"), "can_slots": has,
        "times": None if A.get("via") == "buffer" else DIRECT_TIMES, "paused": bool(A.get("paused")) or any("paused" in p["states"].values() for p in posts),
        "goal_reach": (A.get("rules") or {}).get("win_reach") or 3000, "stats_at": tw(IG.get("fetched_at")), "yt_stats_at": tw(YT.get("fetched_at")),
        "runs": {f: runs(f) for f in ("publish.yml", "insights-daily.yml")},
        "followers": {"instagram": daily(rows("insights_history.csv"), "followers"), "youtube": daily(rows("yt_channel_history.csv"), "subscriberCount")},
        "posts": [p for p in posts if p["at"] >= cut], "manual": M}
def run_info(w): return {"ok": w["conclusion"] == "success", "at": tw(w["created_at"]), "url": w["html_url"]}

if __name__ == "__main__":
    def read(n):
        p = os.path.join(ROOT, n); return open(p, encoding="utf-8").read() if os.path.exists(p) else None
    repo = json.loads(read("account.json") or "{}").get("repo", "megaking0801/jh-study-reels")
    def runs(f):
        try: return run_info(json.loads(subprocess.run(["gh", "api", f"repos/{repo}/actions/workflows/{f}/runs?per_page=1&status=completed"], capture_output=True, text=True, timeout=60).stdout)["workflow_runs"][0])
        except Exception: return None
    a = build(read, runs, os.path.join(tempfile.gettempdir(), "admin_tiktok.json"))
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "data.json")
    json.dump({"generated_at": datetime.datetime.now(TW).isoformat(timespec="seconds"), "accounts": [a]}, open(out, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(out, len(a["posts"]), "則", {k: v[-1] for k, v in a["followers"].items() if v}, a["runs"])
