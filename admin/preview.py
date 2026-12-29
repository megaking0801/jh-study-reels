"""把 data.json 塞進 index.html，變成一個可以單獨打開的預覽檔。
用法：python3 admin/preview.py data.json 輸出.html [--sample]（--sample 會多放一個標明「範例」的假帳號，看多帳號時的樣子）"""
import datetime, json, os, sys
h = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html"), encoding="utf-8").read()
D = json.load(open(sys.argv[1], encoding="utf-8")); now = datetime.datetime.fromisoformat(D["generated_at"])
def at(n, t): return f"{(now + datetime.timedelta(days=n)).date()}T{t}:00+08:00"
def post(n, t, title, states, reach=None): return {"key": title, "at": at(n, t), "title": title, "states": states, "links": {}, "handed": "scheduled" in states.values(), "ig": reach and {"reach": reach, "views": reach, "saved": 3, "shares": 2}, "yt": None}
if "--sample" in sys.argv:
    D["accounts"].append({"sample": True, "handle": "sample.account", "name": "第二個帳號", "slots": ["12:30", "20:00"], "services": ["instagram", "twitter", "tiktok"], "via": "buffer", "can_slots": True, "times": None, "paused": False,
        "goal_reach": 3000, "stats_at": D["generated_at"], "yt_stats_at": None, "runs": {k: {"ok": True, "at": D["generated_at"], "url": ""} for k in ("publish.yml", "insights-daily.yml")},
        "followers": {"instagram": [[str((now - datetime.timedelta(days=d)).date()), 128 - 6 * d] for d in range(10, -1, -1)], "youtube": []}, "manual": {},
        "posts": [post(-2, "20:00", "範例短片 A", {"instagram": "posted", "twitter": "posted", "tiktok": "posted"}, 860), post(-1, "20:00", "範例短片 B", {"instagram": "posted", "twitter": "posted", "tiktok": "failed"}, 1240),
                  post(1, "12:30", "範例純文字貼文", {"twitter": "scheduled"}), post(1, "20:00", "範例短片 C", {"instagram": "scheduled", "twitter": "scheduled", "tiktok": "scheduled"}), post(2, "20:00", "範例短片 D", {"instagram": "pending", "twitter": "pending", "tiktok": "pending"})]})
d = json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
open(sys.argv[2], "w", encoding="utf-8").write(h.replace("<script>{", f'<script type="application/json" id="data">{d}</script>\n<script>{{', 1))
