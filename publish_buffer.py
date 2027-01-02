"""用 Buffer 發片：新帳號不必自己申請 Meta、Google、TikTok 的開發者應用程式，只要一把 BUFFER_API_KEY。
  python publish_buffer.py            把快到時間的片排進 Buffer（Buffer 準時發），並回頭確認前幾支有沒有真的發出去
  python publish_buffer.py --check    只檢查金鑰和已連接的平台，不發片
  python publish_buffer.py --metrics  把每支片的數字附加到 buffer_history.csv
每一則可以只發部分平台（佇列項目寫 services），也可以是純文字、圖片或影片。
檔案直接上傳給 Buffer，所以 repo 可以是私人的，也不用開 GitHub Pages。
文件：https://developers.buffer.com/ （2026-12-29 查）"""
import csv, datetime, json, os, re, sys, unicodedata, urllib.error, urllib.request
import base64
from account import A
HERE = os.path.dirname(os.path.abspath(__file__)); QUEUE = os.environ.get("IG_QUEUE", os.path.join(HERE, "queue.json"))
API = os.environ.get("BUFFER_API", "https://api.buffer.com"); UP = os.environ.get("BUFFER_UPLOADS", "https://uploads.buffer.com/uploads")
KEY = os.environ.get("BUFFER_API_KEY", "").strip(); TW = datetime.timezone(datetime.timedelta(hours=8)); UTC = datetime.timezone.utc
AHEAD = 3        # 提前幾天排進 Buffer；GitHub 排程就算延遲也不會晚發
MAX_WAITING = 10 # Buffer 免費方案每個平台最多同時排 10 支

def http(url, data, headers):
    req = urllib.request.Request(url, data=data, headers={"Authorization": "Bearer " + KEY, "User-Agent": "reel-factory", **headers}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as r: return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e: raise RuntimeError(f"Buffer {e.code}：{e.read().decode(errors='replace')[:400]}")
def gql(q, **v):
    r = http(API, json.dumps({"query": q, "variables": v}).encode(), {"Content-Type": "application/json"})
    if r.get("errors"): raise RuntimeError("Buffer：" + json.dumps(r["errors"], ensure_ascii=False)[:400])
    return r["data"]

def channels():
    """回傳 (organizationId, {平台: 頻道})。一個 Buffer 帳號底下有好幾個同平台帳號時，用 account.json 的 buffer_channels 指定名稱"""
    want = A.get("buffer_channels", {}); hit = {}
    for o in gql("{ account { organizations { id name } } }")["account"]["organizations"]:
        cs = gql("query($i: ChannelsInput!) { channels(input: $i) { id name displayName service isDisconnected isLocked } }", i={"organizationId": o["id"]})["channels"]
        for c in cs:
            s = c["service"]
            if s not in A["services"]: continue
            names = {str(c["name"]).lstrip("@").lower(), str(c.get("displayName")).lstrip("@").lower()}
            ok = want.get(s, A["handle"]).lstrip("@").lower() in names
            hit.setdefault(s, []).append((ok, o["id"], c))
    got = {}; org = None
    for s, xs in hit.items():
        exact = [x for x in xs if x[0]]
        if len(exact) == 1: x = exact[0]
        elif len(xs) == 1 and s not in want: x = xs[0]; print(f"△ {s} 用的是「{x[2]['name']}」，名稱和 @{A['handle']} 不同，請確認是對的帳號")
        else: raise SystemExit(f"{s} 不知道要發到哪一個：{[y[2]['name'] for y in xs]}。在 account.json 的 buffer_channels 寫清楚。")
        if org not in (None, x[1]): raise SystemExit("這些平台分散在 Buffer 的不同組織，請放在同一個。")
        org = x[1]; got[s] = x[2]
    return org, got

def upload(path, org):
    size = os.path.getsize(path); b = lambda s: base64.b64encode(s.encode()).decode()
    if size > 100_000_000: raise RuntimeError("檔案超過 100MB，單次上傳不收")
    with open(path, "rb") as f:
        r = http(UP, f.read(), {"Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream", "Upload-Length": str(size),
                                "Upload-Metadata": f"filename {b(os.path.basename(path))},organizationId {b(org)}"})
    a = r.get("asset") or r
    if not a.get("id"): raise RuntimeError(f"上傳後沒有拿到編號：{str(r)[:200]}")
    return a["id"]

# ---------- 一般貼文（factory.py post 排的）：text 是 {"default": 文案, 平台: 該平台專用文案}，media 是檔案清單，可以是空的 ----------
VIDEO, IMAGE = (".mp4", ".mov"), (".jpg", ".jpeg", ".png", ".webp", ".gif")
LIMIT = {"instagram": 2200, "tiktok": 2200, "threads": 500, "facebook": 5000, "youtube": 5000, "twitter": 280}   # Buffer 文件 2026-12-29；X 是免費帳號的上限
def services(item): return item.get("services") or A["services"]
def is_video(f): return f.lower().endswith(VIDEO)
def text_for(s, item): return item["text"].get(s, item["text"].get("default", ""))
def length(s, t):
    if s != "twitter": return len(t.encode("utf-16-le")) // 2
    t = unicodedata.normalize("NFC", t); t, n = re.subn(r"https?://\S+", "", t)      # X：網址一律算 23，中文、日文、表情符號算 2
    return n * 23 + sum(1 if ord(c) <= 0x10FF or 0x2000 <= ord(c) <= 0x200D or 0x2010 <= ord(c) <= 0x201F or 0x2032 <= ord(c) <= 0x2037 else 2 for c in t)
def problems(item, root=HERE):
    """排進佇列之前先查：哪個平台會收不下這一則"""
    err = []; m = item.get("media", []); vid = [f for f in m if is_video(f)]; top = int(A.get("x_limit", 280))
    if bad := [f for f in m if not f.lower().endswith(VIDEO + IMAGE)]: err.append(f"不支援的檔案：{bad}")
    if vid and len(m) > 1: err.append("一則只能放一支影片，不能再加別的檔案")
    if len(m) > 10: err.append("圖片最多 10 張")
    for s in services(item):
        t = text_for(s, item); lim = top if s == "twitter" else LIMIT.get(s)
        if s not in A["services"]: err.append(f"account.json 的 services 沒有 {s}"); continue
        if lim is None: err.append(f"還沒支援 {s}"); continue
        if s == "youtube" and not vid: err.append("YouTube 一定要有影片")
        elif s in ("instagram", "tiktok") and not m: err.append(f"{s} 不能只發文字，要有圖片或影片")
        elif not m and not t.strip(): err.append(f"{s} 沒有文字也沒有檔案")
        if length(s, t) > lim: err.append(f"{s} 的文案 {length(s, t)} 字，上限 {lim}" + ("（中文一個字算 2）" if s == "twitter" else ""))
        if s == "instagram" and t.count("#") > 30 or s == "tiktok" and t.count("#") > 5: err.append(f"{s} 的標籤太多")
        for f in m:
            p = os.path.join(root, f); mb = os.path.getsize(p) / 1e6 if os.path.exists(p) else 0
            if not os.path.exists(p): err.append(f"找不到檔案 {f}")
            elif mb > (100 if is_video(f) else 5 if s == "twitter" else 40): err.append(f"{f} 有 {mb:.0f}MB，{s} 收不下")
    return list(dict.fromkeys(err))
def post_payload(s, item):
    if e := problems({**item, "services": [s]}): raise RuntimeError("；".join(e))
    m = item.get("media", []); vid = any(map(is_video, m)); meta = None
    if s == "instagram": meta = {"instagram": {"type": "reel" if vid else "post", "shouldShareToFeed": True}}
    if s == "facebook": meta = {"facebook": {"type": "reel" if vid else "post"}}
    if s == "youtube": meta = {"youtube": {"title": (item.get("yt_title") or item["title"])[:100], "categoryId": A.get("yt_category", "27"), "type": "short", "privacy": "public", "madeForKids": False}}
    return m, text_for(s, item), meta
def payload(s, item):
    """回傳 (要上傳的檔案清單, 文案, metadata)"""
    if "text" in item: return post_payload(s, item)
    f, text, meta = reel_payload(s, item); return [f], text, meta

def reel_payload(s, item):
    """factory.py make 做的短片：各平台的文案和必填欄位。回傳 (用哪個影片檔, 文案, metadata)"""
    ig, yt = "videos/" + item["video_url"].split("/")[-1], item["video_file"]
    if s == "instagram":
        m = {"type": "reel", "shouldShareToFeed": not item.get("trial")}
        if item.get("trial"): m["trialReelGraduationStrategy"] = "automatic" if item["trial"] == "SS_PERFORMANCE" else "manual"
        return ig, item["caption"], {"instagram": m}
    if s == "youtube": return yt, item["yt_description"], {"youtube": {"title": item["yt_title"][:100], "categoryId": A.get("yt_category", "27"), "type": "short", "privacy": "public", "madeForKids": False}}
    if s == "facebook": return ig, item["caption"], {"facebook": {"type": "reel"}}
    if s == "tiktok":   # TikTok 最多 5 個標籤
        n = 0; words = []
        for w in item["caption"].split(" "):
            n += w.startswith("#")
            if not w.startswith("#") or n <= 5: words.append(w)
        return ig, " ".join(words)[:2200], None
    short = item.get("short") or item["title"]      # Threads 500 字、X 免費帳號 280（中文算 2）
    if len(short) > 140: raise RuntimeError(f"{s} 用的短文案超過 140 字")
    return ig, short, None

CREATE = "mutation($i: CreatePostInput!) { createPost(input: $i) { __typename ... on PostActionSuccess { post { id } } ... on MutationError { message } } }"
def save(q):
    with open(QUEUE + ".tmp", "w", encoding="utf-8", newline="\n") as f: json.dump(q, f, ensure_ascii=False, indent=1)
    os.replace(QUEUE + ".tmp", QUEUE)
def when(x): return datetime.datetime.fromisoformat(x["date"] + "T" + x.get("time", "18:00")).replace(tzinfo=TW)

def main():
    if not KEY: raise SystemExit("沒有 BUFFER_API_KEY。到 Buffer 的 Settings → API 建一把，存進 GitHub Secrets。")
    org, ch = channels(); lost = [s for s in A["services"] if s not in ch]; off = [s for s, c in ch.items() if c["isDisconnected"] or c["isLocked"]]
    print("已連接：", {s: c["name"] for s, c in ch.items()})
    if lost: print("✗ 還沒在 Buffer 連接：", lost)
    if off: print("✗ 需要在 Buffer 重新連接：", off)
    if "--check" in sys.argv: sys.exit(bool(lost or off))
    q = json.load(open(QUEUE, encoding="utf-8")); now = datetime.datetime.now(UTC); fail = bool(lost or off)
    if "--metrics" in sys.argv: return metrics(q, now)
    # 1. 已經交給 Buffer、時間也過了的，確認真的發出去
    for x in q:
        for s, b in x.get("buffer", {}).items():
            if b.get("state") == "sent" or not b.get("id") or datetime.datetime.fromisoformat(b["due"]) > now: continue
            p = gql("query($i: PostInput!) { post(input: $i) { id status externalLink } }", i={"id": b["id"]})["post"]
            b["state"] = p["status"]; b["link"] = p.get("externalLink")
            print(p["status"], s, x["title"], b["link"] or "")
            if p["status"] == "error": fail = True
        if x["status"] == "scheduled" and all(b.get("state") == "sent" for b in x["buffer"].values()) and set(x["buffer"]) >= set(services(x)): x["status"] = "posted"
    save(q)
    # 2. 接下來幾天的片交給 Buffer；每個平台各記一筆，失敗的下次只補那一個平台
    waiting = {s: sum(1 for x in q if x.get("buffer", {}).get(s, {}).get("id") and x["buffer"][s].get("state") not in ("sent", "error")) for s in ch}; late = 0
    for x in sorted((x for x in q if x["status"] in ("pending", "scheduled")), key=when):
        todo = [s for s in services(x) if s in ch and s not in off and not x.get("buffer", {}).get(s, {}).get("id")]
        if not todo or when(x) > now + datetime.timedelta(days=AHEAD): continue
        due = when(x).astimezone(UTC)
        if due < now + datetime.timedelta(minutes=10):
            if late: continue            # 過期的一次只補一支，不要一口氣洗版
            late = 1; due = now + datetime.timedelta(minutes=10)
        assets = {}
        for s in todo:
            if waiting[s] >= MAX_WAITING: continue
            try:
                files, text, meta = payload(s, x)
                for f in files:
                    if f not in assets: assets[f] = upload(os.path.join(HERE, f), org)
                i = {"channelId": ch[s]["id"], "text": text, "schedulingType": "automatic", "mode": "customScheduled", "dueAt": due.strftime("%Y-%m-%dT%H:%M:%S.000Z"), "needsApproval": False}
                if files: i["assets"] = [{"video" if is_video(f) else "image": {"id": assets[f]}} for f in files]
                if meta: i["metadata"] = meta
                r = gql(CREATE, i=i)["createPost"]
                if not r.get("post"): raise RuntimeError(r.get("message") or r["__typename"])
            except (RuntimeError, OSError) as e: fail = True; print("✗", s, x["title"], e); continue
            x.setdefault("buffer", {})[s] = {"id": r["post"]["id"], "due": due.isoformat(timespec="seconds")}; x["status"] = "scheduled"; waiting[s] += 1
            save(q); print("已排", s, due.astimezone(TW).strftime("%m/%d %H:%M"), x["title"])    # 每成功一個就存檔，中途斷掉也不會重發
    sys.exit(fail)      # 有任何失敗就讓 GitHub 寄通知信

def metrics(q, now):
    path = os.path.join(HERE, "buffer_history.csv"); new = not os.path.exists(path); n = 0
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new: w.writerow(["fetched_at", "service", "post_id", "due", "title", "metric", "value"])
        for x in q:
            for s, b in x.get("buffer", {}).items():
                if b.get("state") != "sent" or now - datetime.datetime.fromisoformat(b["due"]) > datetime.timedelta(days=30): continue
                p = gql("query($i: PostInput!) { post(input: $i) { id metrics { type value } } }", i={"id": b["id"]})["post"]
                for m in p.get("metrics") or []: w.writerow([now.isoformat(timespec="seconds"), s, b["id"], b["due"], x["title"], m["type"], m["value"]]); n += 1
    print("數字", n, "筆")

if __name__ == "__main__": main()
