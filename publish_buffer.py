"""用 Buffer 發片：新帳號不必自己申請 Meta、Google、TikTok 的開發者應用程式，只要一把 BUFFER_API_KEY。
  python publish_buffer.py            把快到時間的片排進 Buffer（Buffer 準時發），並回頭確認前幾支有沒有真的發出去
  python publish_buffer.py --check    只檢查金鑰和已連接的平台，不發片
  python publish_buffer.py --metrics  把每支片的數字附加到 buffer_history.csv
影片直接上傳給 Buffer，所以 repo 可以是私人的，也不用開 GitHub Pages。
文件：https://developers.buffer.com/ （2026-12-29 查）"""
import csv, datetime, json, os, sys, time, urllib.error, urllib.request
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
    if size > 100_000_000: raise RuntimeError("影片超過 100MB，單次上傳不收")
    with open(path, "rb") as f:
        r = http(UP, f.read(), {"Tus-Resumable": "1.0.0", "Content-Type": "application/offset+octet-stream", "Upload-Length": str(size),
                                "Upload-Metadata": f"filename {b(os.path.basename(path))},organizationId {b(org)}"})
    a = r.get("asset") or r
    if not a.get("id"): raise RuntimeError(f"上傳後沒有拿到編號：{str(r)[:200]}")
    return a["id"]

def payload(s, item):
    """各平台的文案和必填欄位。回傳 (用哪個影片檔, 文案, metadata)"""
    ig, yt = "videos/" + item["video_url"].split("/")[-1], item["video_file"]
    if s == "instagram":
        m = {"type": "reel", "shouldShareToFeed": not item.get("trial")}
        if item.get("trial"): m["trialReelGraduationStrategy"] = "automatic" if item["trial"] == "SS_PERFORMANCE" else "manual"
        return ig, item["caption"], {"instagram": m}
    if s == "youtube": return yt, item["yt_description"], {"youtube": {"title": item["yt_title"][:100], "categoryId": "27", "type": "short", "privacy": "public", "madeForKids": False}}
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
        if x["status"] == "scheduled" and all(b.get("state") == "sent" for b in x["buffer"].values()) and set(x["buffer"]) >= set(A["services"]): x["status"] = "posted"
    save(q)
    # 2. 接下來幾天的片交給 Buffer；每個平台各記一筆，失敗的下次只補那一個平台
    waiting = {s: sum(1 for x in q if x.get("buffer", {}).get(s, {}).get("id") and x["buffer"][s].get("state") not in ("sent", "error")) for s in ch}; late = 0
    for x in sorted((x for x in q if x["status"] in ("pending", "scheduled")), key=when):
        todo = [s for s in A["services"] if s in ch and s not in off and not x.get("buffer", {}).get(s, {}).get("id")]
        if not todo or when(x) > now + datetime.timedelta(days=AHEAD): continue
        due = when(x).astimezone(UTC)
        if due < now + datetime.timedelta(minutes=10):
            if late: continue            # 過期的一次只補一支，不要一口氣洗版
            late = 1; due = now + datetime.timedelta(minutes=10)
        assets = {}
        for s in todo:
            if waiting[s] >= MAX_WAITING: continue
            try:
                f, text, meta = payload(s, x)
                if f not in assets: assets[f] = upload(os.path.join(HERE, f), org)
                i = {"channelId": ch[s]["id"], "text": text, "schedulingType": "automatic", "mode": "customScheduled", "dueAt": due.strftime("%Y-%m-%dT%H:%M:%S.000Z"), "needsApproval": False, "assets": [{"video": {"id": assets[f]}}]}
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
