"""每天自動發 Reels（Instagram API with Instagram Login）。
用法：python3 publish_reel.py [--dry]
讀 queue.json（依 date 排程，status=pending），今天或之前到期的第一支就發；發完把 status 改成 posted。
帳號設定在 account.json（IG 編號沒填會用權杖自動找）。需要：token 檔（預設 ./ig_token.txt，內容是系統用戶永久權杖，不需續期）。
影片必須是公開網址（video_url），Meta 會自己去抓。"""
import json, os, sys, time, datetime, urllib.request, urllib.parse
from account import A, FB_PAGE_NAME, ig_user_id
HOST = "https://graph.facebook.com"
API = "v25.0"
HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN_FILE = os.environ.get("IG_TOKEN_FILE", os.path.join(HERE, "ig_token.txt"))
QUEUE = os.environ.get("IG_QUEUE", os.path.join(HERE, "queue.json"))
IG_USER_ID = None   # main() 一開始填
DRY = "--dry" in sys.argv
CHECK = "--check" in sys.argv
TZ = datetime.timezone(datetime.timedelta(hours=8))  # 台灣時間

def call(method, path, token, **params):
    params["access_token"] = token
    url = f"{HOST}/{API}/{path}" if not path.startswith("http") else path
    data = urllib.parse.urlencode(params).encode() if method == "POST" else None
    if method == "GET": url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, data=data, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit(f"API error {e.code}: {e.read().decode()[:500]}")

def fb_page(fb_token):
    """用 FB_TOKEN（要有 pages_show_list、pages_manage_posts）找到粉專與粉專權杖"""
    r = call("GET", "me/accounts", fb_token, fields="id,name,access_token")
    pid = os.environ.get("FB_PAGE_ID")
    for p in r.get("data", []):
        if p["id"] == pid or p["name"] == FB_PAGE_NAME: return p
    raise SystemExit(f"找不到粉專 {FB_PAGE_NAME}：{[p.get('name') for p in r.get('data', [])]}")

def fb_post(item):
    """IG 發完後同一支片也發到 FB 粉專；失敗只記錄，不影響 IG/YT"""
    tok = os.environ.get("FB_TOKEN", "").strip()
    if not tok: print("FB：沒有 FB_TOKEN，略過"); return
    if item.get("fb_id"): return
    try:
        p = fb_page(tok)
        tag = os.path.splitext(os.path.basename(item["video_url"]))[0]
        desc = item["caption"]
        if A.get("fb_link") and A.get("bio_phrase"): desc = desc.replace(A["bio_phrase"], A["fb_link"].format(tag=tag))
        r = call("POST", f"{p['id']}/videos", p["access_token"], file_url=item["video_url"], description=desc, published="true")
        item["fb_id"] = r.get("id"); print("FB 已發：", r)
    except SystemExit as e:
        print("FB 發文失敗（不影響 IG）：", e)

def create_container(token, item):
    """item["trial"] 有值（SS_PERFORMANCE 或 MANUAL）時發成試用 Reels：只給非追蹤者、不上格子。
    2026-12-20 使用者決定宣傳片改試用 Reels。API 拒絕試用（帳號不符資格、超過試用上限等）就改發一般 Reels，記在 trial_fallback。"""
    base = dict(media_type="REELS", video_url=item["video_url"], caption=item["caption"])
    if item.get("trial"):
        try:
            c = call("POST", f"{IG_USER_ID}/media", token,
                     trial_params=json.dumps({"graduation_strategy": item["trial"]}), **base)
            print("試用 Reels container:", c); return c["id"]
        except SystemExit as e:
            print("試用 Reels 被拒，改發一般 Reels：", e); item["trial_fallback"] = str(e)[:300]
    return call("POST", f"{IG_USER_ID}/media", token, share_to_feed="true", **base)["id"]

def refresh_token(token):
    # 系統用戶權杖永不過期，不需續期
    return token

def main():
    global IG_USER_ID
    token = open(TOKEN_FILE).read().strip()
    IG_USER_ID = ig_user_id(lambda path, **p: call("GET", path, token, **p))
    if CHECK:
        r = call("GET", IG_USER_ID, token, fields="username,media_count")
        print("token OK:", r)
        try:
            p = call("GET", "me/permissions", token)
            print("permissions:", [x.get("permission") for x in p.get("data", []) if x.get("status") == "granted"])
        except SystemExit as e: print("permissions lookup failed:", e)
        if os.environ.get("FB_TOKEN"):
            try: print("FB page OK:", fb_page(os.environ["FB_TOKEN"].strip())["name"])
            except SystemExit as e: print("FB check failed:", e)
        else: print("FB：沒有 FB_TOKEN")
        if os.environ.get("TRIAL_CHECK"):  # 只建試用 Reels container 看會不會被接受，不發布
            q = json.load(open(QUEUE))
            it = next((x for x in q if x["status"] == "pending" and x.get("trial")), None)
            if not it: print("沒有待發的試用 Reels"); return
            try:
                c = call("POST", f"{IG_USER_ID}/media", token, media_type="REELS", video_url=it["video_url"],
                         caption=it["caption"], trial_params=json.dumps({"graduation_strategy": it["trial"]}))
                print("trial container OK（不發布）:", c)
                for _ in range(4):
                    time.sleep(30); st = call("GET", c["id"], token, fields="status_code"); print("status:", st.get("status_code"))
                    if st.get("status_code") in ("FINISHED", "ERROR", "EXPIRED"): break
            except SystemExit as e: print("trial container 被拒:", e)
        return
    q = json.load(open(QUEUE))
    now = datetime.datetime.now(TZ).replace(tzinfo=None)
    def due(x):  # date + time(台灣時間，預設 18:00) 已到
        return now >= datetime.datetime.fromisoformat(x["date"] + "T" + x.get("time", "18:00"))
    item = next((x for x in q if x["status"] == "pending" and due(x)), None)
    if not item: print("今天沒有到期的影片"); return
    print("準備發：", item["title"], item["video_url"])
    if DRY: return
    lim = call("GET", f"{IG_USER_ID}/content_publishing_limit", token, fields="quota_usage")
    print("quota:", lim)
    cid = create_container(token, item)
    for _ in range(10):  # 每分鐘查一次，最多 10 分鐘
        st = call("GET", cid, token, fields="status_code")
        print("status:", st.get("status_code"))
        if st.get("status_code") == "FINISHED": break
        if st.get("status_code") in ("ERROR", "EXPIRED"): raise SystemExit(f"container failed: {st}")
        time.sleep(60)
    else: raise SystemExit("處理逾時，沒有發出")
    pub = call("POST", f"{IG_USER_ID}/media_publish", token, creation_id=cid)
    item["status"] = "posted"; item["media_id"] = pub.get("id"); item["posted_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    fb_post(item)
    json.dump(q, open(QUEUE, "w"), ensure_ascii=False, indent=1)
    open(TOKEN_FILE, "w").write(refresh_token(token))
    print("已發布：", pub)

if __name__ == "__main__": main()
