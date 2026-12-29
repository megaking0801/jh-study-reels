"""後台網站的伺服器。只聽本機，前面一定要有 oauth2-proxy（Google 登入）。
環境變數：
  GITHUB_TOKEN   只開這幾個 repo 的 fine-grained token（Contents 讀寫、Actions 讀）。只留在伺服器，不會送到網頁。
  ADMIN_REPOS    要管理的 repo，逗號分開
  ADMIN_EMAIL    唯一能進來的 Google 信箱
  PROXY_SECRET   和 oauth2-proxy 的 basic_auth_password 相同；沒有它就不收，避免同一台主機上的其他程式假冒登入
  ADMIN_ORIGIN   網站網址，例如 https://admin.example.com
讀寫的是各帳號 repo 裡同一份 queue.json、account.json，沒有另外的資料庫；每次修改都是一筆 git commit，改錯可以還原。"""
import base64, datetime, hmac, json, os, re, sys, threading, time, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from build_data import DIRECT_TIMES, TW, account_services, build, handed, key, run_info
HERE = os.path.dirname(os.path.abspath(__file__))
API = os.environ.get("GITHUB_API", "https://api.github.com"); TOKEN = os.environ.get("GITHUB_TOKEN", "")
REPOS = [r.strip() for r in os.environ.get("ADMIN_REPOS", "").split(",") if r.strip()]
EMAIL = os.environ.get("ADMIN_EMAIL", "").strip().lower(); SECRET = os.environ.get("PROXY_SECRET", ""); ORIGIN = os.environ.get("ADMIN_ORIGIN", "").rstrip("/")
STATE = os.environ.get("STATE_DIR", "/var/lib/admin-site"); LOCK = threading.Lock(); CACHE = {}

class Refuse(Exception): pass     # 訊息會直接顯示給使用者
def gh(path, method="GET", body=None, raw=False):
    r = urllib.request.Request(f"{API}/{path}", method=method, data=json.dumps(body).encode() if body else None,
        headers={"Authorization": "Bearer " + TOKEN, "Accept": "application/vnd.github.raw+json" if raw else "application/vnd.github+json", "User-Agent": "admin-site"})
    with urllib.request.urlopen(r, timeout=30) as f: t = f.read().decode()
    return t if raw else json.loads(t)
def read(repo, name):
    try: return gh(f"repos/{repo}/contents/{name}?ref=main", raw=True)
    except urllib.error.HTTPError as e:
        if e.code == 404: return None
        raise
def runs(repo, f):
    try: return run_info(gh(f"repos/{repo}/actions/workflows/{f}/runs?per_page=1&status=completed")["workflow_runs"][0])
    except (urllib.error.URLError, LookupError): return None
def account(repo):
    t, a = CACHE.get(repo, (0, None))
    if time.time() - t > 60:
        a = {"repo": repo, **build(lambda n: read(repo, n), lambda f: runs(repo, f), os.path.join(STATE, repo.replace("/", "_") + "_tiktok.json"))}
        CACHE[repo] = (time.time(), a)
    return a
def everything(): return {"generated_at": datetime.datetime.now(TW).isoformat(timespec="seconds"), "can_edit": True, "accounts": [account(r) for r in REPOS]}

def busy(repo):
    """發片程式正在跑的時候不能改佇列：它跑完會寫回 queue.json，兩邊撞在一起可能讓同一支發兩次"""
    for s in ("in_progress", "queued"):
        if gh(f"repos/{repo}/actions/workflows/publish.yml/runs?per_page=1&status={s}")["workflow_runs"]: raise Refuse("發片程式正在跑，等 2、3 分鐘再改。")
def commit(repo, name, change, msg):
    """讀最新的檔案 → 改 → 寫回；期間有人先寫就重讀重改，不會蓋掉別人的"""
    for _ in range(4):
        busy(repo)
        f = gh(f"repos/{repo}/contents/{name}?ref=main"); src = base64.b64decode(f["content"]).decode()
        d = json.loads(src); note = change(d); ind = 1
        new = json.dumps(d, ensure_ascii=False, indent=ind) + ("\n" if src.endswith("\n") else "")
        if new == src: return note
        try: gh(f"repos/{repo}/contents/{name}", "PUT", {"message": msg, "content": base64.b64encode(new.encode()).decode(), "sha": f["sha"], "branch": "main"}); return note
        except urllib.error.HTTPError as e:
            if e.code not in (409, 422): raise
    raise Refuse("同時有別的程式在寫，沒有存進去，再按一次。")

def when(x): return datetime.datetime.fromisoformat(f"{x['date']}T{x.get('time', '18:00')}").replace(tzinfo=TW)
def soon(x): return when(x) < datetime.datetime.now(TW) + datetime.timedelta(minutes=15)
def good_time(t): return isinstance(t, str) and re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", t)
def conf(repo): return json.loads(read(repo, "account.json") or "{}")

def edit_post(repo, b):
    """改一則還沒發的：日期、時間、發哪些平台"""
    A = conf(repo); buf = A.get("via") == "buffer"
    date, t, sv = b.get("date"), b.get("time"), b.get("services")
    try: datetime.date.fromisoformat(date)
    except (TypeError, ValueError): raise Refuse("日期不對。")
    if not good_time(t): raise Refuse("時間不對。")
    if not buf and t not in DIRECT_TIMES: raise Refuse("這個帳號只能排 " + "、".join(DIRECT_TIMES) + "。")
    allowed = account_services(A) if buf else ["instagram", "youtube"]
    if not isinstance(sv, list) or not sv or not set(sv) <= set(allowed): raise Refuse("至少選一個平台。")
    if soon({"date": date, "time": t}): raise Refuse("新的時間要在 15 分鐘以後。")
    def change(q):
        x = next((x for x in q if key(x) == b.get("key")), None)
        if not x: raise Refuse("找不到這一則，重新整理再試。")
        if handed(x): raise Refuse("這一則已經交給 Buffer，要到 Buffer 網站改。")
        yt = x.get("yt_status")
        if x["status"] not in ("pending", "paused", "off") or yt == "posted": raise Refuse("這一則已經發了，不能改。")
        if f"{x['date']} {x.get('time', '18:00')}" != b.get("was"): raise Refuse("這一則剛被改過，重新整理再試。")
        paused = "paused" in (x["status"], yt)
        if not paused and soon(x): raise Refuse("快到發片時間了，來不及改。")
        if any(y is not x and y["status"] in ("pending", "paused") and (y["date"], y.get("time", "18:00")) == (date, t) and not buf for y in q): raise Refuse("那個時段已經有別支了。")
        go = "paused" if paused else "pending"
        x["date"], x["time"] = date, t
        if buf: x["services"] = sorted(sv, key=allowed.index)
        else:
            x["status"] = go if "instagram" in sv else "off"
            if yt: x["yt_status"] = go if "youtube" in sv else "off"
        return "已改好。"
    return commit(repo, "queue.json", change, "admin: edit post")

def pause(repo, b):
    """暫停／恢復。暫停＝把待發的改成 paused，發片程式只發 pending，所以馬上有效"""
    on = b.get("on")
    if not isinstance(on, bool): raise Refuse("少了要暫停還是恢復。")
    def flag(a): a["paused"] = on
    has = read(repo, "account.json") is not None
    if has and on: commit(repo, "account.json", flag, "admin: pause")
    a, z = ("pending", "paused") if on else ("paused", "pending"); n = {}
    def change(q):
        n.update(moved=0, late=0, buffer=0)
        for x in q:
            if handed(x): n["buffer"] += x["status"] == "scheduled"; continue
            if a not in (x["status"], x.get("yt_status")): continue
            if not on and soon(x): n["late"] += 1; continue     # 過了時間的不自動放行，免得一恢復就連發
            for k in ("status", "yt_status"):
                if x.get(k) == a: x[k] = z
            n["moved"] += 1
    commit(repo, "queue.json", change, "admin: pause" if on else "admin: resume")
    if has and not on: commit(repo, "account.json", flag, "admin: resume")
    m = f"已{'暫停' if on else '恢復'} {n['moved']} 則。"
    if on and n["buffer"]: m += f"有 {n['buffer']} 則已經交給 Buffer，這裡停不了，要到 Buffer 網站取消。"
    if n["late"]: m += f"有 {n['late']} 則時間已過，還停著，請改時間後再按一次恢復。"
    return m

def slots(repo, b):
    s = b.get("slots"); A = conf(repo)
    if not A: raise Refuse("這個帳號還沒有 account.json，時段要等新架構合併後才能改。")
    if not isinstance(s, list) or not 1 <= len(s) <= 6 or not all(map(good_time, s)): raise Refuse("時段要像 18:00，一到六個。")
    if A.get("via") != "buffer" and not set(s) <= set(DIRECT_TIMES): raise Refuse("這個帳號只能選 " + "、".join(DIRECT_TIMES) + "。")
    commit(repo, "account.json", lambda a: a.update(slots=sorted(set(s))), "admin: slots")
    return "已改好。之後新排的片會用新時段，已經排好的不變。"
ACTIONS = {"/api/post": edit_post, "/api/pause": pause, "/api/slots": slots}

class H(BaseHTTPRequestHandler):
    server_version = "admin"; sys_version = ""
    def send(self, code, body, ctype="application/json"):
        body = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        for k, v in {"Content-Type": ctype + "; charset=utf-8", "Content-Length": str(len(body)), "Cache-Control": "no-store", "X-Frame-Options": "DENY", "X-Content-Type-Options": "nosniff",
                     "X-Robots-Tag": "noindex, nofollow", "Referrer-Policy": "same-origin",
                     "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}.items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)
    def who(self):
        """登入者一定要是 ADMIN_EMAIL，而且是從 oauth2-proxy 進來的"""
        try: _, pw = base64.b64decode(self.headers.get("Authorization", "").removeprefix("Basic ")).decode().split(":", 1)
        except ValueError: return False
        return hmac.compare_digest(pw.encode(), SECRET.encode()) and self.headers.get("X-Forwarded-Email", "").lower() == EMAIL
    def do_GET(self):
        if not self.who(): return self.send(403, {"error": "沒有權限"})
        if self.path == "/": return self.send(200, open(os.path.join(HERE, "index.html"), "rb").read(), "text/html")
        if self.path == "/data.json":
            try:
                with LOCK: return self.send(200, everything())
            except Exception as e: print("讀取失敗：", repr(e), file=sys.stderr); return self.send(502, {"error": "GitHub 讀不到"})
        self.send(404, {"error": "沒有這一頁"})
    def do_POST(self):
        if not self.who() or self.headers.get("Origin") != ORIGIN or self.headers.get("Content-Type") != "application/json": return self.send(403, {"error": "沒有權限"})
        f = ACTIONS.get(self.path); n = int(self.headers.get("Content-Length") or 0)
        if not f or n > 10000: return self.send(404, {"error": "沒有這個功能"})
        try:
            b = json.loads(self.rfile.read(n))
            if not isinstance(b, dict) or b.get("repo") not in REPOS: raise Refuse("沒有這個帳號。")
            with LOCK:
                try: m = f(b["repo"], b)
                finally: CACHE.pop(b["repo"], None)
            self.send(200, {"ok": m})
        except Refuse as e: self.send(409, {"error": str(e)})
        except ValueError: self.send(400, {"error": "資料格式不對。"})
        except Exception as e: print("寫入失敗：", repr(e), file=sys.stderr); self.send(502, {"error": "GitHub 沒有回應，不確定有沒有存進去，重新整理看看。"})
    def log_message(self, f, *a): print(self.address_string(), f % a, file=sys.stderr)

if __name__ == "__main__":
    miss = [k for k, v in {"GITHUB_TOKEN": TOKEN, "ADMIN_REPOS": REPOS, "ADMIN_EMAIL": EMAIL, "ADMIN_ORIGIN": ORIGIN}.items() if not v]
    if miss or len(SECRET) < 24: sys.exit(f"缺設定：{miss}；PROXY_SECRET 至少 24 個字")
    os.makedirs(STATE, exist_ok=True)
    ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("PORT", "8791"))), H).serve_forever()
