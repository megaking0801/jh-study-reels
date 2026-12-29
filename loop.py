#!/usr/bin/env python3
"""爆款循環：找爆款 → 拆解 → 仿做 → 發 → 看數據 → 有效的再做。只讀數據、只給建議，不會發片，也不會改佇列。
  python loop.py scout [--dry]        讀同類帳號的公開 Reels（IG 官方 API，免費），挑出遠高於該帳號平常的片，寫 loop/scout.json
                                    account.json 的 rivals＝我們做得出來的同類；rivals_watch＝真人出鏡等，只看題材，不排進仿做
  python loop.py teardown <短代碼>     開一張拆解表 loop/teardowns/<短代碼>.json，由 Claude 看片後填
  python loop.py check <spec.json>    仿做檢查：拆解表填完了沒、題目數字和文字有沒有照抄原片
  python loop.py learn                用自己的數據算每種做法的勝率（標準寫死在 RULES），寫 loop/learn.json
  python loop.py plan [--n 10]        排下一批：有效的多做，留三成試新的
新帳號沒有自己的 IG 權杖也能用：scout 改讀舊帳號代查的結果（account.json 的 scout_from、scout_key）；成效讀 Buffer 的數字。"""
import argparse, csv, datetime, difflib, json, os, re, statistics, sys, urllib.error, urllib.parse, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, "loop"); UTC = datetime.timezone.utc
for s in (sys.stdout, sys.stderr):
    if hasattr(s, "reconfigure"): s.reconfigure(encoding="utf-8")
# 事先寫死的標準。要改就在看數據之前改，不要看完結果才改。
RULES = {"win_reach": 3000, "at_hours": 48, "min_posts": 4, "scale_rate": 0.4, "days": 45, "variants": 2, "explore": 0.3,
         "rival_days": 90, "rival_min": 8, "rival_age_h": 72, "outlier": 3.0,
         "auto_times": 2, "auto_min": 8}     # win_reach 寫 "auto"（新帳號預設）：不套別的帳號的門檻，贏＝達到自己 48 小時中位數的 2 倍，至少有 8 則才算

def load(p, d=None):
    p = os.path.join(HERE, p); return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else d
def save(p, o):
    p = os.path.join(HERE, p); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f: json.dump(o, f, ensure_ascii=False, indent=1); f.write("\n")
def ts(s): 
    d = datetime.datetime.fromisoformat(re.sub(r"\+0000$", "+00:00", s.replace("Z", "+00:00"))); return d if d.tzinfo else d.replace(tzinfo=UTC)
def now(): return datetime.datetime.now(UTC)
RULES.update(load("account.json", {}).get("rules", {}))     # 各帳號自己的標準寫在 account.json 的 rules

# ---------- 找爆款 ----------
def outliers(name, media, t):
    """倍數＝觀看 ÷ 這個帳號其他片的中位數。只算 90 天內；發不到 3 天的不進中位數，但已經爆的照樣列。"""
    r = [m for m in media if m.get("view_count") is not None and m.get("media_product_type", "REELS") == "REELS" and (t - ts(m["timestamp"])).days <= RULES["rival_days"]]
    old = [m for m in r if (t - ts(m["timestamp"])).total_seconds() / 3600 >= RULES["rival_age_h"]]
    if len(old) < RULES["rival_min"]: return None, len(old), []
    out = []
    for m in r:
        med = statistics.median(x["view_count"] for x in old if x is not m)
        if med and m["view_count"] / med >= RULES["outlier"]:
            out.append({"account": name, "code": m["permalink"].rstrip("/").split("/")[-1], "url": m["permalink"], "posted": m["timestamp"][:10], "views": m["view_count"], "times": round(m["view_count"] / med, 1),
                        "likes": m.get("like_count"), "comments": m.get("comments_count"), "title": next((x.strip() for x in (m.get("caption") or "").split("\n") if x.strip()), "")[:40]})
    return statistics.median(m["view_count"] for m in old), len(old), out
def fetch_rival(get, uid, name, want=100):
    out, after = [], ""
    while len(out) < want:
        f = "media.limit(50)" + (f".after({after})" if after else "") + "{caption,timestamp,media_product_type,permalink,like_count,comments_count,view_count}"
        r = get(uid, fields=f"business_discovery.username({name}){{followers_count,{f}}}")
        if "error" in r: raise RuntimeError(json.dumps(r["error"], ensure_ascii=False)[:300])
        m = r["business_discovery"].get("media", {}); out += m.get("data", []); after = m.get("paging", {}).get("cursors", {}).get("after")
        if not after or not m.get("data"): break
    return out
def shared_scout(A, dry):
    """沒有自己的權杖：讀舊帳號 repo 代查好的結果。那個 repo 是公開的，不用金鑰。"""
    raw = os.environ.get("RAW_BASE", "https://raw.githubusercontent.com"); u = f"{raw}/{A['scout_from']}/main/loop/shared/out/{A['scout_key']}.json"
    try:
        with urllib.request.urlopen(u, timeout=60) as r: o = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code != 404: raise SystemExit(f"讀不到代查結果：{e}")
        print("舊帳號那邊還沒有查好的結果，下次再讀。"); return
    age = (now() - ts(o["fetched_at"])).days; print(f"讀到代查結果：{len(o['accounts'])} 個帳號，爆款 {len(o['hits'])} 支，{age} 天前查的" + ("（太舊，舊帳號的 scout 可能停了）" if age > 8 else ""))
    if not dry: save("loop/scout.json", o)
def scout(a):
    A = load("account.json")
    tok = os.environ.get("IG_TOKEN", "").strip()
    if not tok and A.get("scout_from"): return shared_scout(A, a.dry)
    if not tok: print("沒有 IG_TOKEN，跳過找爆款（權杖在 GitHub Secrets，這一步由 GitHub 的 scout 跑）。"); return
    def get(path, **p):
        try:
            with urllib.request.urlopen(f"https://graph.facebook.com/v25.0/{path}?" + urllib.parse.urlencode({**p, "access_token": tok}), timeout=60) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            b = e.read().decode(errors="replace")
            try: return {"error": json.loads(b).get("error", b)}
            except ValueError: return {"error": b[:300]}
    sd = os.path.join(D, "shared"); jobs = [("", A)] + [(f[:-5], load("loop/shared/" + f)) for f in sorted(os.listdir(sd) if os.path.isdir(sd) else []) if f.endswith(".json")]
    if not any(j.get("rivals") for _, j in jobs): print("account.json 的 rivals 是空的，先填 3 個以上同類帳號。"); return
    uid = A.get("ig_user_id")
    if not uid:     # 只是查別人的公開數字，用權杖看得到的任何一個自己的 IG 去查都可以，新帳號不用另外申請
        ids = [x["instagram_business_account"]["id"] for x in get("me/accounts", fields="instagram_business_account{id}", limit=100).get("data", []) if x.get("instagram_business_account")]
        if not ids: raise SystemExit("這把權杖看不到任何 IG 專業帳號。")
        uid = ids[0]
    ok = 0
    for key, j in jobs:     # 自己的先查，再替別的帳號代查；代查的只有同類帳號名單，不含是誰要的
        if j.get("rivals"): print(f"— {key or '自己'}"); ok += scan(get, uid, j, f"loop/shared/out/{key}.json" if key else "loop/scout.json", a.dry)
    if not ok: raise SystemExit("一個帳號都讀不到。")
def scan(get, uid, A, dst, dry):
    acc, hits, t = {}, [], now()
    for n in A["rivals"] + A.get("rivals_watch", []):
        try: med, cnt, out = outliers(n, fetch_rival(get, uid, n), t)
        except RuntimeError as e: acc[n] = {"error": str(e)}; print("✗", n, e); continue
        acc[n] = {"median_views": med, "reels": cnt}; hits += out; print("✓", n, f"{cnt} 支，中位數 {med}，爆款 {len(out)} 支")
    hits.sort(key=lambda x: -x["times"])
    for h in hits[:25]: print(f"{h['times']:>6}倍 {h['views']:>8} {h['account']} {h['posted']} {h['title']} {h['url']}")
    if not any("error" not in v for v in acc.values()): print("✗ 這一組一個帳號都讀不到，保留上次的結果"); return False
    if not dry: save(dst, {"fetched_at": t.isoformat(), "rules": {k: RULES[k] for k in ("rival_days", "rival_min", "rival_age_h", "outlier")}, "accounts": acc, "hits": hits[:60]})
    return True

# ---------- 拆解 ----------
FIELDS = {"first_frame": "第 0 格畫面有什麼", "hook": "第一句話用什麼招（不要抄原句）", "beats": "[[秒數, 做什麼], …] 至少 4 段", "length_s": "片長（秒）", "topic": "題材分類，用 loop/patterns.json 的 topics",
          "why": "為什麼會停下來、會傳給別人", "moves": "2～3 個可以重用的做法", "source_numbers": "原片用到的數字，仿做時不能照用；沒有就寫 []", "source_text": "原片第一句或標題（只拿來比對有沒有照抄）", "seen_by": "怎麼看的、哪些是推測"}
def teardown(a):
    p = f"loop/teardowns/{a.code}.json"
    if load(p): raise SystemExit("這支已經有拆解表：" + p)
    hit = next((h for h in (load("loop/scout.json", {}).get("hits") or []) if h["code"] == a.code), {"code": a.code, "url": f"https://www.instagram.com/reel/{a.code}/"})
    save(p, {"source": hit, **{k: None for k in FIELDS}}); print(p); print(*(f"  {k}：{v}" for k, v in FIELDS.items()), sep="\n")
def nums(s): return {x for x in re.findall(r"\d+(?:\.\d+)?", s) if len(x) > 1}
def words(x):
    """一個場景裡所有給觀眾看的字（headline、lines、text…），不含時間和尺寸"""
    if isinstance(x, str): return [x]
    if isinstance(x, list): return [t for y in x for t in words(y)]
    return [t for k, y in x.items() if k in ("headline", "text", "lines", "label", "foot", "ig", "yt", "items") for t in words(y)] if isinstance(x, dict) else []
def check(a):
    s = json.load(open(a.spec, encoding="utf-8")); code = s.get("imitates"); err = []
    if not code: raise SystemExit("spec 沒有 imitates（仿哪一支的短代碼）。")
    if str(code).isdigit() and len(str(code)) > 14:      # X 貼文編號是一長串數字，用 X 的拆解表比
        import x_loop
        if err := x_loop.against_source(code, s.get("texts") or s.get("posts") or []): raise SystemExit("仿做檢查沒過：\n  " + "\n  ".join(err))
        print("仿做檢查通過：沒有照抄 X 原文"); return
    t = load(f"loop/teardowns/{code}.json") or {}
    if miss := [k for k in FIELDS if not t.get(k) and not (k == "source_numbers" and t.get(k) == [])]: raise SystemExit(f"{code} 的拆解表還沒填完：{miss}")
    pat = load("loop/patterns.json"); g = s.get("pattern") or {}
    if g.get("format") not in pat["formats"] or g.get("topic") not in pat["topics"]: err.append("spec 的 pattern 要寫 format 和 topic，用 loop/patterns.json 裡有的")
    v = next((x for x in s.get("scenes", []) if x["type"] == "verdict"), None)      # 判決開場（出題）比題目；其他版型比全部文字
    texts = [v["headline"]] if v else [t for x in s.get("scenes", []) for t in words(x)]
    texts += [n.get("sub", "") for n in s.get("narration", [])] + s.get("texts", []); q = v["question"] + " " + v["answer"] if v else " ".join(texts)
    same = nums(q) & {str(x) for x in t["source_numbers"]}
    if len(same) * 2 > len(nums(q)): err.append(f"用了原片的數字：{sorted(same)}")
    for x in texts:
        x = re.sub(r"\[\[|\]\]|<[^>]+>", "", x); m = difflib.SequenceMatcher(None, x, t["source_text"]).find_longest_match()
        if m.size >= 8: err.append(f"和原片連續 {m.size} 個字一樣：{x[m.a:m.a + m.size]}")
    if err: raise SystemExit("仿做檢查沒過：\n  " + "\n  ".join(err))
    print("仿做檢查通過：結構照", code, "，文字是自己的" + ("" if s.get("scenes") else "（只比了文案，附的影片或圖片沒有比，要自己看過）"))

# ---------- 看數據 ----------
def reach_at(snaps, h):
    """每天只有一次快照，用前後兩次內插出第 h 小時的觸及。還沒到 h 小時一律回 None：提早把贏的算進去、輸的不算，勝率會灌水。"""
    t0 = ts(snaps[0]["posted_at"]); pts = [(0.0, 0)]
    for r in snaps:
        x = (ts(r["fetched_at"]) - t0).total_seconds() / 3600; pts.append((x, max(int(float(r["reach"] or 0)), pts[-1][1])))     # IG 偶爾回 0，觸及只會增加
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x1 >= h: return round(y0 + (y1 - y0) * (h - x0) / (x1 - x0))
    return None
def videos(service="instagram"):
    tags = load("loop/patterns.json", {}).get("videos", {}); by = {}
    rd = lambda f: csv.DictReader(open(p, encoding="utf-8")) if os.path.exists(p := os.path.join(HERE, f)) else []
    for r in rd("insights_history.csv") if service == "instagram" else []: by.setdefault(r["media_id"], []).append(r)
    buf = {}    # 用 Buffer 發的帳號：同一支同一次抓到的各項數字分開寫成好幾列，合成一列
    for r in rd("buffer_history.csv"):
        if r["service"] == service: buf.setdefault((r["post_id"], r["fetched_at"]), {"posted_at": r["due"], "fetched_at": r["fetched_at"], "reach": 0, "shares": 0})[r["metric"].lower()] = r["value"]
    for (i, _), r in sorted(buf.items(), key=lambda t: t[0][1]): by.setdefault(i, []).append({**r, "reach": next((r[k] for k in ("reach", "impressions", "views") if float(r.get(k) or 0)), 0)})     # X 沒有觸及，用曝光
    for x in load("queue.json", []):
        s = by.get((x.get("media_id") if service == "instagram" else None) or x.get("buffer", {}).get(service, {}).get("id"))
        if not s: continue
        vid = x.get("id") or os.path.basename(x["video_url"])[:-4]; g = x.get("pattern") or tags.get(vid)
        yield {"id": vid, "title": x["title"], "posted": s[0]["posted_at"][:10], "pattern": g, "reach48": reach_at(s, RULES["at_hours"]), "age_d": (now() - ts(s[0]["posted_at"])).days, "shares": int(float(s[-1]["shares"] or 0)), "variant_of": x.get("variant_of")}
def verdict(n, w):
    if n < RULES["min_posts"]: return "樣本不夠，先不下結論"
    return "有效，多做" if w / n >= RULES["scale_rate"] else "停" if w == 0 else "普通，少量"
def bar(rows):
    """這個帳號算贏的門檻"""
    return auto(rows) if RULES["win_reach"] == "auto" else RULES["win_reach"]
def auto(rows):
    """自己中位數的 2 倍。樣本不夠、或還沒有任何一則明顯跑贏時回 None：大家都差不多，不能叫人停掉某一類"""
    v = [x["reach48"] for x in rows]
    if len(v) < RULES["auto_min"]: return None
    w = max(1, round(statistics.median(v) * RULES["auto_times"])); return w if max(v) >= w else None
def table(rows, key, win):
    g = {}
    for r in rows: g.setdefault(r["pattern"][key], []).append(r)
    return sorted(({key: k, "posts": len(v), "wins": (w := sum(win is not None and x["reach48"] >= win for x in v)), "verdict": verdict(len(v), w) if win is not None else "樣本不夠，先不下結論"} for k, v in g.items()), key=lambda x: (-x["wins"] / x["posts"], -x["posts"]))
def learn(a, quiet=False):
    pat = load("loop/patterns.json"); sv = load("account.json").get("services", ["instagram"]); main_s = "instagram" if "instagram" in sv else sv[0]; v = list(videos(main_s)); untagged = [x["id"] for x in v if not x["pattern"]]
    rows = [x for x in v if x["pattern"] and x["reach48"] is not None and x["age_d"] <= RULES["days"] and x["pattern"]["topic"] != "宣傳"]
    win = bar(rows)
    r = {"fetched_at": now().isoformat(), "rules": RULES, "win_reach": win, "videos": len(rows), "waiting": [x["id"] for x in v if x["reach48"] is None], "untagged": untagged, "topics": table(rows, "topic", win), "formats": table(rows, "format", win)}
    for x in r["formats"]:
        if h := pat["formats"].get(x["format"], {}).get("hold_until"):
            if now() < ts(h): x["verdict"] = f"測試中，{h[:16].replace('T', ' ')} 才判定"
    done = {}
    for x in list(load("queue.json", [])): done[x.get("variant_of")] = done.get(x.get("variant_of"), 0) + 1
    r["remake"] = [{k: x[k] for k in ("id", "title", "reach48", "shares", "pattern")} | {"variants_left": RULES["variants"] - done.get(x["id"], 0)} for x in sorted(rows, key=lambda x: -x["reach48"]) if win is not None and x["reach48"] >= win and done.get(x["id"], 0) < RULES["variants"]]
    for s in load("account.json").get("services", []):      # 其他平台各算各的，不和 IG 混在一起
        if s == main_s or not (o := [x for x in videos(s) if x["pattern"] and x["reach48"] is not None and x["age_d"] <= RULES["days"]]): continue
        w = auto(o)
        r.setdefault("others", {})[s] = {"posts": len(o), "win": w, "topics": table(o, "topic", w), "formats": table(o, "format", w)}
    save("loop/learn.json", r)
    if not quiet:
        print(f"算了 {len(rows)} 支（{RULES['days']} 天內，發片 48 小時觸及 ≥ {win if win is not None else '（還沒滿 %d 則，或還沒有明顯跑贏的，先不定門檻）' % RULES['auto_min']} 算贏）；等數據 {len(r['waiting'])} 支" + (f"；沒標做法 {untagged}" if untagged else ""))
        for k in ("topics", "formats"):
            for x in r[k]: print(f"  {x[k[:-1]]}：{x['posts']} 支贏 {x['wins']} 支 → {x['verdict']}")
        for s, o in r.get("others", {}).items():
            print(f"{s}：{o['posts']} 則，門檻 {o['win'] or '樣本不夠'}")
            for k in ("topics", "formats"):
                for x in o[k]: print(f"  {x[k[:-1]]}：{x['posts']} 則贏 {x['wins']} 則 → {x['verdict']}")
        print("題材和版型是分開算的，樣本小，只能決定下一批先做什麼，不能證明原因。")
    return r

# ---------- 排下一批 ----------
def plan(a):
    r = learn(a, quiet=True); n = a.n; new = max(1, round(n * RULES["explore"])); rows = []
    ok = {x["topic"] for x in r["topics"] if x["verdict"] in ("有效，多做", "普通，少量")}; stop = [x["topic"] for x in r["topics"] if x["verdict"] == "停"]; best = [x["topic"] for x in r["topics"] if x["verdict"] == "有效，多做"]
    pool = sorted((x for x in r["remake"] if x["pattern"]["topic"] in ok), key=lambda x: (x["pattern"]["topic"] not in best, -x["reach48"]))
    for x in pool[:n - new]: rows.append(("再做", x["pattern"]["topic"], f"{x['id']} 的變化版（48 小時 {x['reach48']}），換一個切法，標 variant_of＝{x['id']}"))
    sc = load("loop/scout.json", {}); seen = {f[:-5] for f in os.listdir(os.path.join(D, "teardowns"))} if os.path.isdir(os.path.join(D, "teardowns")) else set()
    used = {load("tools/gen/specs/" + f).get("imitates") for f in os.listdir(os.path.join(HERE, "tools/gen/specs")) if f.endswith(".json")} | {x.get("imitates") for x in load("queue.json", [])}
    can = load("account.json").get("rivals", []); fresh = [h for h in sc.get("hits", []) if h["code"] not in used and h["account"] in can]
    rank = {}
    for h in fresh: rank.setdefault(h["account"], []).append(h["code"])
    fresh = sorted(fresh, key=lambda h: (rank[h["account"]].index(h["code"]), -h["times"]))[:n - len(rows)]     # 每個帳號輪流挑，不要整批都仿同一家
    for h in fresh: rows.append(("試新的", "看原片決定", f"仿 {h['account']}「{h['title']}」{h['times']} 倍 {h['url']}" + ("（已拆）" if h["code"] in seen else "")))
    for k, x in enumerate(rows, 1): print(k, *x, sep="｜")
    if len(rows) < n: print(f"只排得出 {len(rows)} 支" + ("" if sc else "；還沒有 loop/scout.json，先跑 scout"))
    if stop: print("先不做的題材：", "、".join(stop))
    save("loop/plan.json", {"made_at": now().isoformat(), "items": [dict(zip(("kind", "topic", "what"), x)) for x in rows], "stop": stop})

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="c")
    x = s.add_parser("scout"); x.add_argument("--dry", action="store_true"); x.set_defaults(f=scout)
    x = s.add_parser("teardown"); x.add_argument("code"); x.set_defaults(f=teardown)
    x = s.add_parser("check"); x.add_argument("spec"); x.set_defaults(f=check)
    s.add_parser("learn").set_defaults(f=learn)
    x = s.add_parser("plan"); x.add_argument("--n", type=int, default=10); x.set_defaults(f=plan)
    a = p.parse_args(); a.f(a) if a.c else p.print_help()
if __name__ == "__main__": main()
