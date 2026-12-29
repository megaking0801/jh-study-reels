#!/usr/bin/env python3
"""X 貼文的爆款循環：找爆款 → 拆解 → 仿做 → 看數據 → 再做。只讀檔案、只給建議：不連 X、不發文、不改佇列。
  python x_loop.py scout <表.csv> [--dry]   表是人工從 X 抄的，欄位見下；算出超過該帳號中位數 3 倍的貼文，寫 loop/x/scout.json
  python x_loop.py teardown <貼文編號>       開拆解表 loop/x/teardowns/<編號>.json，讀完原文再填
  python x_loop.py check <稿.json>           發之前檢查：字數、連結、照抄原文、照用原文數字
  python x_loop.py plan [--n 14]            排下一批：自己跑贏的先做變化版，留三成仿新的爆款
表的欄位：url,views,text（必填）、kind（text／image／video／link／thread）、likes,replies,reposts。
X 的個人頁只看得到讚數，觀看數要點進單則：先用 --by likes 比讚數，views 可以空著；url 也可以先不填，改填 account,date（2026-12-24），爆款再補 url。
每個帳號照順序抄最近 10～15 則，普通的也要抄；只抄爆的，中位數會變高，真正的爆款反而找不到。X 禁止爬蟲，所以這裡沒有抓取功能。
稿：{"imitates": "編號", "pattern": {"topic": …, "format": …}, "posts": ["第一則", "串文第二則…"], "reply": "出處"}
做法參考（都是 MIT，沒有複製程式碼）：Jakeschincariol/x-agent-skill 的 x-viral、coreyhaines31/marketingskills 的 x-algorithm.md。"""
import argparse, csv, datetime, json, os, re, statistics
import loop as L
from publish_buffer import length
KINDS = ("text", "image", "video", "link", "thread")
FIELDS = {"hook": "第一行用什麼招：反常識／數字／代價／前後對比／清單／沒人告訴你／重新定義／對話／比較／提問／一句話／其他（寫出來）", "structure": "怎麼排：幾行、每行做什麼、轉折和笑點在哪一行",
          "why": "為什麼會停下來讀、會回覆或私訊給朋友", "shape": "可以重用的句型，用 {} 代替內容，不要留原句", "source_numbers": "原文用到的數字，仿做不能照用；沒有就寫 []",
          "source_text": "原文（只拿來比對有沒有照抄）", "seen_by": "怎麼看的、哪些是推測"}

def pid(url):
    m = re.search(r"(?:x|twitter)\.com/(\w+)/status/(\d+)", url or "")
    if not m: raise SystemExit(f"不是 X 貼文連結：{url!r}")
    return m[1].lower(), m[2]
def posted(i): return datetime.datetime.fromtimestamp(((int(i) >> 22) + 1288834974657) / 1000, L.UTC)     # 發文時間就藏在貼文編號裡，不用另外抄
def count(s):
    m = re.fullmatch(r"([\d.]+)([KMB萬]?)", (s or "").replace(",", "").strip().upper())
    if not m: raise ValueError(s)
    return round(float(m[1]) * {"": 1, "K": 1e3, "M": 1e6, "B": 1e9, "萬": 1e4}[m[2]])
def read(p, by="views"):
    rows, bad = {}, []
    with open(p, encoding="utf-8-sig", newline="") as f:
        for k, r in enumerate(csv.DictReader(f), 1):
            if (r.get("url") or "").strip(): acc, i = pid(r["url"]); at = posted(i); url = f"https://x.com/{acc}/status/{i}"
            else:
                try: at = datetime.datetime.fromisoformat(r["date"].strip()).replace(hour=12, tzinfo=L.UTC); acc = r["account"].strip().lower().lstrip("@"); i, url = None, None
                except (KeyError, ValueError, AttributeError): bad.append(f"第 {k} 筆沒有 url，也沒有 account 和 date"); continue
            try: v = count(r.get(by))
            except ValueError: bad.append(f"第 {k} 筆的 {by} 看不懂：{r.get(by)!r}"); continue
            kind = (r.get("kind") or "text").strip()
            if kind not in KINDS: bad.append(f"第 {k} 筆 kind 要是 {'／'.join(KINDS)}：{kind!r}"); continue
            if not (r.get("text") or "").strip(): bad.append(f"第 {k} 筆沒有原文"); continue
            rows[i or (acc, r["date"], r["text"][:60])] = {"account": acc, "code": i, "url": url, "posted": at.isoformat(), "by": by, "score": v, "views": r.get("views") or None, "kind": kind, "text": r["text"].strip(), **{c: r.get(c) or None for c in ("likes", "replies", "reposts")}}
    if bad: raise SystemExit("表要先修好：\n  " + "\n  ".join(bad))
    return list(rows.values())
def outliers(rows, t):
    """和 loop.py 同一套標準：倍數＝觀看 ÷ 該帳號其他貼文的中位數；太新的不進中位數，但已經爆的照樣列"""
    R = L.RULES; acc, out, by = {}, [], {}
    for r in rows:
        if (t - L.ts(r["posted"])).days <= R["rival_days"]: by.setdefault(r["account"], []).append(r)
    for n, v in by.items():
        old = [r for r in v if (t - L.ts(r["posted"])).total_seconds() / 3600 >= R["rival_age_h"]]
        if len(old) < R["rival_min"]: acc[n] = {"posts": len(old), "skipped": f"滿 3 天的不到 {R['rival_min']} 則，不算"}; continue
        acc[n] = {"posts": len(old), "median": statistics.median(r["score"] for r in old)}
        for r in v:
            med = statistics.median(x["score"] for x in old if x is not r)
            r["times"] = round(r["score"] / med, 1) if med else 0
            if med and r["score"] / med >= R["outlier"]: out.append(r)
    ranked = [r for v in by.values() for r in v if "times" in r]
    return acc, sorted(out, key=lambda r: -r["times"]), ranked
def lines(r): n = len([x for x in r["text"].split("\n") if x.strip()]); return "一行" if n == 1 else "2～4 行" if n <= 4 else "5 行以上"
def contrast(ranked):
    """倍數最高的三分之一和最低的三分之一差在哪。不到 24 則不比，免得把巧合當規律"""
    if len(ranked) < 24: return None
    s = sorted(ranked, key=lambda r: -r["times"]); k = len(s) // 3
    def share(g, f): return {x: round(sum(f(r) == x for r in g) / k, 2) for x in sorted({f(r) for r in s})}
    first = lambda g: statistics.median(len(r["text"].split("\n")[0]) for r in g)
    return {"each": k, **{n: {"行數": share(g, lines), "形式": share(g, lambda r: r["kind"]), "第一行字元數中位數": first(g)} for n, g in (("前段", s[:k]), ("後段", s[-k:]))}}
def scout(a):
    rows = read(a.sheet, a.by); t = L.now(); acc, hits, ranked = outliers(rows, t); c = contrast(ranked)
    for n, v in acc.items(): print(n, v.get("skipped") or f"{v['posts']} 則，中位數 {v['median']:g}")
    for h in hits: print(f"{h['times']:>6}倍 {h['score']:>9} @{h['account']} {h['text'].splitlines()[0][:60]} {h['url'] or '（要補 url 才能拆解）'}")
    print(f"比的是 {a.by}。可以比的共 {len(ranked)} 則，爆款 {len(hits)} 則。"); print(json.dumps(c, ensure_ascii=False, indent=1) if c else "不到 24 則，先不比前後段的差別。")
    if not ranked: raise SystemExit("沒有一個帳號夠算，保留上次的結果。")
    if not a.dry: L.save("loop/x/scout.json", {"fetched_at": t.isoformat(), "accounts": acc, "contrast": c, "hits": hits[:60]})

def teardown(a):
    p = f"loop/x/teardowns/{a.code}.json"
    if L.load(p): raise SystemExit("這則已經有拆解表：" + p)
    hit = next((h for h in L.load("loop/x/scout.json", {}).get("hits", []) if h["code"] == a.code), None)
    if not hit: raise SystemExit("loop/x/scout.json 裡沒有這則，先跑 scout。")
    L.save(p, {"source": {k: v for k, v in hit.items() if k != "text"}, **{k: None for k in FIELDS}, "source_text": hit["text"], "source_numbers": sorted(nums(hit["text"]))}); print(p); print(*(f"  {k}：{v}" for k, v in FIELDS.items()), sep="\n")
def nums(s): return {x.rstrip(".").replace(",", "") for x in re.findall(r"\d[\d,.]*", s) if len(re.sub(r"\D", "", x)) > 1}
def toks(s): return re.findall(r"[a-z0-9$%']+|[\u3400-\u9fff]", s.lower().replace("’", "'"))
def copied(t, src, n=6):
    """連續 6 個英文字（或中文字）和原文一樣就算照抄"""
    a, b = toks(t), toks(src); g = {tuple(b[i:i + n]) for i in range(len(b) - n + 1)}
    return next((" ".join(a[i:i + n]) for i in range(len(a) - n + 1) if tuple(a[i:i + n]) in g), None)
def against_source(code, texts):
    t = L.load(f"loop/x/teardowns/{code}.json") or {}
    if miss := [k for k in FIELDS if not t.get(k) and not (k == "source_numbers" and t.get(k) == [])]: raise SystemExit(f"{code} 的拆解表還沒填完：{miss}")
    err = [f"連續 6 個字和原文一樣：{c}" for x in texts if (c := copied(x, t["source_text"]))]; q = nums(" ".join(texts)); same = q & {str(x).replace(",", "") for x in t["source_numbers"]}
    if q and len(same) * 2 > len(q): err.append(f"用了原文的數字：{sorted(same)}")
    return err
def check(a):
    s = json.load(open(a.draft, encoding="utf-8")); posts = s.get("posts") or []; err, warn = [], []
    if not posts or not all(isinstance(p, str) and p.strip() for p in posts): raise SystemExit("稿要有 posts，每則都要有字。")
    top = int(L.load("account.json", {}).get("x_limit", 280))
    for k, p in enumerate(posts + ([s["reply"]] if s.get("reply") else []), 1):
        if (n := length("twitter", p)) > top: err.append(f"第 {k} 則 {n} 字元，上限 {top}")
    if not all((s.get("pattern") or {}).get(k) for k in ("topic", "format")): err.append("要寫 pattern 的 topic 和 format，之後才算得出哪種有效")
    if any(re.search(r"https?://", p) for p in posts): warn.append("本文有連結：連結放 reply 比較保險，用 API 發也比較貴")
    first = posts[0].strip().split("\n")[0]
    if re.search(r"[#@]\w", first): warn.append("第一行有 # 或 @，會把人帶離貼文")
    if re.match(r"(?i)(a thread|thread|hot take|unpopular opinion)\b", first): warn.append("第一行是標籤，直接從內容開始")
    if re.search(r"(?i)\b(like and (?:rt|repost)|follow for more|(?:rt|repost) if|comment ['\"“]?\w+['\"”]? (?:and|to))", " ".join(posts)): warn.append("有討讚、討追蹤的句子：很多人把這類字設成靜音，被按不感興趣會扣分")
    if s.get("imitates"): err += against_source(s["imitates"], posts)
    for w in warn: print("△", w)
    if err: raise SystemExit("沒過：\n  " + "\n  ".join(err))
    print("檢查通過。事實和出處這支程式查不出來，要另外查。")

def plan(a):
    q = L.load("queue.json", []); rows = [x for x in L.videos("twitter") if x["pattern"] and x["reach48"] is not None and x["age_d"] <= L.RULES["days"]]; win = L.auto(rows)
    stop = {x["topic"] for x in L.table(rows, "topic", win) if x["verdict"] == "停"}; done = {}
    for x in q: done[x.get("variant_of")] = done.get(x.get("variant_of"), 0) + 1
    good = sorted((x for x in rows if win is not None and x["reach48"] >= win and done.get(x["id"], 0) < L.RULES["variants"]), key=lambda x: -x["reach48"])
    new = max(1, round(a.n * L.RULES["explore"])); out = [("再做", f"{x['id']}「{x['title']}」48 小時 {x['reach48']}，換一個切法，標 variant_of") for x in good[:a.n - new]]
    used = {x.get("imitates") for x in q}; fresh = [h for h in L.load("loop/x/scout.json", {}).get("hits", []) if h["code"] and h["code"] not in used]; seen = {}
    for h in fresh: h["turn"] = seen[h["account"]] = seen.get(h["account"], 0) + 1
    for h in sorted(fresh, key=lambda h: (h["turn"], -h["times"]))[:a.n - len(out)]:      # 每個帳號輪流挑
        out.append(("試新的", f"仿 @{h['account']} {h['times']} 倍 {h['url']}" + ("（已拆）" if L.load(f"loop/x/teardowns/{h['code']}.json") else "")))
    for k, x in enumerate(out, 1): print(k, *x, sep="｜")
    print(f"X 有數據的 {len(rows)} 則，算贏的門檻：{win if win is not None else '樣本不夠，先不定'}")
    if stop: print("先不做的題材：", "、".join(sorted(stop)))
    if len(out) < a.n: print(f"只排得出 {len(out)} 則，其餘用原創題材補。")

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest="c")
    x = s.add_parser("scout"); x.add_argument("sheet"); x.add_argument("--by", choices=("views", "likes"), default="views"); x.add_argument("--dry", action="store_true"); x.set_defaults(f=scout)
    x = s.add_parser("teardown"); x.add_argument("code"); x.set_defaults(f=teardown)
    x = s.add_parser("check"); x.add_argument("draft"); x.set_defaults(f=check)
    x = s.add_parser("plan"); x.add_argument("--n", type=int, default=14); x.set_defaults(f=plan)
    a = p.parse_args(); a.f(a) if a.c else p.print_help()
if __name__ == "__main__": main()
