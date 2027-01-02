"""這個帳號的所有設定都在 account.json；程式一律從這裡讀，換帳號不用改程式。
同名的環境變數（IG_USER_ID、FB_PAGE_NAME）優先。金鑰不放這裡，放 GitHub Secrets。"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
A = json.load(open(os.environ.get("ACCOUNT_FILE", os.path.join(HERE, "account.json")), encoding="utf-8"))
FB_PAGE_NAME = os.environ.get("FB_PAGE_NAME") or A.get("fb_page_name") or A["name"]

def ig_user_id(get):
    """account.json 沒填 ig_user_id 時，用權杖找出 @handle 的編號，省得人去後台查。
    get(path, **params) 要回傳 Graph API 的 JSON。"""
    uid = os.environ.get("IG_USER_ID") or A.get("ig_user_id")
    if uid: return uid
    r = get("me/accounts", fields="name,instagram_business_account{id,username}", limit=100)
    found = [p["instagram_business_account"] for p in r.get("data", []) if p.get("instagram_business_account")]
    for x in found:
        if x.get("username") == A["handle"]: return x["id"]
    raise SystemExit(f"權杖看不到 @{A['handle']}（看得到：{[x.get('username') for x in found]}）。"
                     "確認這個 IG 是專業帳號、已連到粉專，而且粉專有指派給產生權杖的系統用戶。" + str(r.get("error", ""))[:300])
