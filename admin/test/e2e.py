"""整套試跑：假 GitHub、假 Google 登入、真的 oauth2-proxy、真的 server.py。不碰真的 repo。
用法：OAUTH2_PROXY=/路徑/oauth2-proxy python3 admin/test/e2e.py"""
import base64, datetime, hashlib, http.cookiejar, json, os, re, subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import jwt; from cryptography.hazmat.primitives.asymmetric import rsa; from jwt.algorithms import RSAAlgorithm
HERE = os.path.dirname(os.path.abspath(__file__)); TW = datetime.timezone(datetime.timedelta(hours=8)); T0 = datetime.datetime.now(TW)
day = lambda n: (T0 + datetime.timedelta(days=n)).date().isoformat()
def direct(i, n, t, **k): return {"date": day(n), "time": t, "title": f"片{i}", "video_url": f"https://e/{i}.mp4", "caption": "c", "status": "pending", "video_file": f"v/{i}", "yt_status": "pending", **k}
J = lambda o: json.dumps(o, ensure_ascii=False, indent=1)
FILES = {"me/a": {"queue.json": J([direct(0, -1, "18:00", status="posted", yt_status="posted", fb_id="1"), direct(1, 1, "18:00"), direct(2, 1, "21:00"), direct(3, 2, "18:00")])},
         "me/b": {"account.json": J({"handle": "bbb", "name": "新帳號", "repo": "me/b", "via": "buffer", "services": ["instagram", "twitter"], "slots": ["18:00"]}),
                  "queue.json": J([{"id": "p1", "date": day(4), "time": "18:00", "title": "純文字", "status": "pending", "text": {"default": "x"}, "media": []},
                                   {"id": "p2", "date": day(1), "time": "18:00", "title": "已交出", "status": "scheduled", "text": {"default": "x"}, "media": [], "buffer": {"twitter": {"id": "9", "due": "x"}, "instagram": {"id": "8", "due": "x"}}}])}}
S = {"busy": False, "race": 0, "puts": 0, "email": "king@example.com"}; KEY = rsa.generate_private_key(65537, 2048); NONCE = {}
sha = lambda t: hashlib.sha1(t.encode()).hexdigest()
class Fake(BaseHTTPRequestHandler):
    def out(self, c, b, h={}):
        b = b if isinstance(b, bytes) else json.dumps(b).encode(); self.send_response(c); [self.send_header(*x) for x in {"Content-Type": "application/json", "Content-Length": str(len(b)), **h}.items()]; self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query)); I = "http://127.0.0.1:9001"
        if u.path == "/.well-known/openid-configuration": return self.out(200, {"issuer": I, "authorization_endpoint": I + "/auth", "token_endpoint": I + "/token", "jwks_uri": I + "/jwks", "id_token_signing_alg_values_supported": ["RS256"], "response_types_supported": ["code"], "subject_types_supported": ["public"]})
        if u.path == "/jwks": return self.out(200, {"keys": [{**json.loads(RSAAlgorithm.to_jwk(KEY.public_key())), "kid": "k", "alg": "RS256", "use": "sig"}]})
        if u.path == "/auth": NONCE["n"] = q.get("nonce"); return self.out(302, b"", {"Location": q["redirect_uri"] + "?" + urllib.parse.urlencode({"code": "c", "state": q["state"]})})
        m = re.match(r"/repos/(me/\w)/(contents|actions/workflows)/(.+)", u.path)
        if not m: return self.out(404, {})
        repo, kind, name = m.groups()
        if kind != "contents": return self.out(200, {"workflow_runs": [{}] if S["busy"] and q.get("status") == "in_progress" else [] if q.get("status") != "completed" else [{"conclusion": "success", "created_at": "2026-01-01T00:00:00Z", "html_url": "https://e"}]})
        t = FILES[repo].get(name)
        if t is None: return self.out(404, {})
        self.out(200, t.encode() if "raw" in self.headers["Accept"] else {"sha": sha(t), "content": base64.encodebytes(t.encode()).decode()})
        if S["race"] and name == "queue.json" and "raw" not in self.headers["Accept"]:   # 讀完之後別的程式搶先寫入
            S["race"] -= 1; q = json.loads(t); q[0]["bot"] = 1; FILES[repo][name] = J(q)
    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"])); n = int(time.time())
        self.out(200, {"access_token": "a", "token_type": "Bearer", "expires_in": 3600, "id_token": jwt.encode({"iss": "http://127.0.0.1:9001", "aud": "cid", "sub": "1", "email": S["email"], "email_verified": True, "iat": n, "exp": n + 3600, "nonce": NONCE["n"]}, KEY, "RS256", {"kid": "k"})})
    def do_PUT(self):
        b = json.loads(self.rfile.read(int(self.headers["Content-Length"]))); m = re.match(r"/repos/(me/\w)/contents/(.+)", self.path); repo, name = m.groups()
        if b["sha"] != sha(FILES[repo][name]): return self.out(409, {})
        FILES[repo][name] = base64.b64decode(b["content"]).decode(); S["puts"] += 1; self.out(200, {})
    def log_message(self, *a): pass
threading.Thread(target=ThreadingHTTPServer(("127.0.0.1", 9001), Fake).serve_forever, daemon=True).start()
W = "http://127.0.0.1:8790"; SEC = "s" * 32; tmp = tempfile.mkdtemp(); open(tmp + "/emails", "w").write("king@example.com\n"); log = open(tmp + "/log", "w")
cfg = re.sub(r'^(provider|redirect_url|authenticated_emails_file|cookie_secure) = .*$', "", open(os.path.join(HERE, "../deploy/oauth2-proxy.cfg"), encoding="utf-8").read(), flags=re.M)
open(tmp + "/cfg", "w").write(cfg + f'\nprovider = "oidc"\noidc_issuer_url = "http://127.0.0.1:9001"\nredirect_url = "{W}/oauth2/callback"\nauthenticated_emails_file = "{tmp}/emails"\ncookie_secure = false\n')
env = {**os.environ, "no_proxy": "127.0.0.1", "NO_PROXY": "127.0.0.1"}
P = [subprocess.Popen([sys.executable, os.path.join(HERE, "../server.py")], env={**env, "PYTHONDONTWRITEBYTECODE": "1", "GITHUB_API": "http://127.0.0.1:9001", "GITHUB_TOKEN": "SECRET-TOKEN", "ADMIN_REPOS": "me/a,me/b", "ADMIN_EMAIL": "king@example.com", "PROXY_SECRET": SEC, "ADMIN_ORIGIN": W, "STATE_DIR": tmp}, stderr=log),
     subprocess.Popen([os.environ["OAUTH2_PROXY"], "--config", tmp + "/cfg"], env={**env, "OAUTH2_PROXY_CLIENT_ID": "cid", "OAUTH2_PROXY_CLIENT_SECRET": "x", "OAUTH2_PROXY_COOKIE_SECRET": "0" * 32, "OAUTH2_PROXY_BASIC_AUTH_PASSWORD": SEC}, stdout=log, stderr=log)]
def browser(): return urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def go(o, path, body=None, base=W, **h):
    r = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None, headers={"Content-Type": "application/json", "Origin": W, **h} if body is not None else h)
    try:
        with o.open(r, timeout=20) as f: return f.status, f.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
bad = 0
def ok(name, cond, info=""):
    global bad; bad += not cond; print("✓" if cond else "✗", name, "" if cond else info)
Q = lambda r: {x["title"]: x for x in json.loads(FILES[r]["queue.json"])}
try:
    time.sleep(3); k = browser()
    c, t = go(k, "/data.json"); ok("沒登入看不到資料", c in (401, 403) and "accounts" not in t, (c, t[:200]))
    c, t = go(k, "/api/pause", {"repo": "me/a", "on": True}); ok("沒登入不能改", c in (401, 403) and S["puts"] == 0, c)
    S["email"] = "stranger@example.com"; x = browser(); c, t = go(x, "/oauth2/start?rd=/data.json"); ok("別的 Google 帳號登入被擋", c == 403 and "accounts" not in t, (c, t[:200]))
    direct_h = {"X-Forwarded-Email": "king@example.com"}
    c, _ = go(browser(), "/data.json", base="http://127.0.0.1:8791", **direct_h); ok("繞過登入直接連程式、假冒信箱被擋", c == 403, c)
    c, _ = go(browser(), "/data.json", **direct_h); ok("從外面帶假的登入標頭被擋", c in (401, 403), c)
    S["email"] = "king@example.com"; c, t = go(k, "/oauth2/start?rd=/data.json"); ok("King 登入看得到兩個帳號", c == 200 and [a["handle"] for a in json.loads(t)["accounts"]] == ["jh.study.tw", "bbb"], (c, t[:300]))
    page = go(k, "/")[1]; ok("網頁和資料裡沒有金鑰", "SECRET-TOKEN" not in page + t and SEC not in page + t and "<!DOCTYPE" in page)
    c, _ = go(k, "/api/pause", {"repo": "me/a", "on": True}, Origin="https://evil.example"); ok("別的網站偷送請求被擋", c == 403 and S["puts"] == 0, c)
    A = {"repo": "me/a"}; before = FILES["me/a"]["queue.json"]
    e = {**A, "key": "https://e/1.mp4", "was": f"{day(1)} 18:00", "date": day(3), "time": "21:00", "services": ["instagram"]}
    c, t = go(k, "/api/post", e); x1 = Q("me/a")["片1"]; ok("改一支的時間、關掉 YouTube", c == 200 and (x1["date"], x1["time"], x1["status"], x1["yt_status"]) == (day(3), "21:00", "pending", "off"), t)
    a, b = json.loads(before), json.loads(FILES["me/a"]["queue.json"]); ok("其他支完全沒動", [y for y in a if y["title"] != "片1"] == [y for y in b if y["title"] != "片1"])
    ok("畫面過期時不會蓋掉", go(k, "/api/post", e)[0] == 409); e["was"] = f"{day(3)} 21:00"
    ok("撞到別支的時段會擋", go(k, "/api/post", {**e, "date": day(1), "time": "21:00"})[0] == 409)
    ok("程式不會跑的時段會擋", go(k, "/api/post", {**e, "time": "19:30"})[0] == 409)
    ok("過去的時間會擋", go(k, "/api/post", {**e, "date": day(-1)})[0] == 409)
    ok("已發的不能改", go(k, "/api/post", {**e, "key": "https://e/0.mp4", "was": f"{day(-1)} 18:00"})[0] == 409)
    S["busy"] = True; n = S["puts"]; c, t = go(k, "/api/pause", {**A, "on": True}); ok("發片程式在跑時不能改", c == 409 and S["puts"] == n, t); S["busy"] = False
    S["race"] = 1; c, t = go(k, "/api/pause", {**A, "on": True}); q = Q("me/a"); ok("暫停；同時有別人寫入也不會蓋掉", c == 200 and q["片2"]["status"] == q["片2"]["yt_status"] == "paused" and q["片1"]["yt_status"] == "off" and q["片0"].get("bot") == 1 and q["片0"]["status"] == "posted", t)
    ok("畫面顯示暫停", json.loads(go(k, "/data.json")[1])["accounts"][0]["paused"])
    q = json.loads(FILES["me/a"]["queue.json"]); q[3]["date"] = day(-2); FILES["me/a"]["queue.json"] = J(q)
    c, t = go(k, "/api/pause", {**A, "on": False}); q = Q("me/a"); ok("恢復；過期的繼續停著", c == 200 and q["片2"]["status"] == "pending" and q["片3"]["status"] == "paused" and q["片1"]["yt_status"] == "off", t)
    c, t = go(k, "/api/slots", {**A, "slots": ["18:00"]}); ok("沒有 account.json 不能改時段", c == 409, t)
    B = {"repo": "me/b"}; c, t = go(k, "/api/slots", {**B, "slots": ["20:30", "12:15"]}); ok("Buffer 帳號改時段", json.loads(FILES["me/b"]["account.json"])["slots"] == ["12:15", "20:30"], t)
    c, t = go(k, "/api/post", {**B, "key": "p1", "was": f"{day(4)} 18:00", "date": day(5), "time": "09:20", "services": ["twitter"]}); ok("Buffer 帳號改成只發 X", c == 200 and Q("me/b")["純文字"]["services"] == ["twitter"], t)
    c, t = go(k, "/api/post", {**B, "key": "p2", "was": f"{day(1)} 18:00", "date": day(5), "time": "09:20", "services": ["twitter"]}); ok("已交給 Buffer 的不能改", c == 409, t)
    c, t = go(k, "/api/pause", {**B, "on": True}); ok("Buffer 暫停會說有幾則停不了", c == 200 and "1 則已經交給 Buffer" in t and json.loads(FILES["me/b"]["account.json"])["paused"] is True, t)
    ok("不在名單的 repo 不能碰", go(k, "/api/pause", {"repo": "me/c", "on": True})[0] == 409)
    if len(sys.argv) > 1: print("留著給瀏覽器看，按 Ctrl+C 結束"); time.sleep(int(sys.argv[1]))
finally:
    [p.terminate() for p in P]
print("全部通過" if not bad else f"{bad} 項沒過，記錄在 {tmp}/log"); sys.exit(bool(bad))
