"""上傳長片到 YouTube（一次性）。素材放在 longform/：meta.json、縮圖、影片（超過 100MB 就切成 影片.part00、part01…，這裡會自動接回來）。
meta.json 可以寫 publish_at（例如 2027-01-06T20:00:00+08:00）：先存成私人，時間到 YouTube 自動公開；寫 "privacy" 會蓋過 LONG_PRIVACY。
環境變數：YT_CLIENT_ID、YT_CLIENT_SECRET、YT_REFRESH_TOKEN、LONG_PRIVACY（預設 unlisted）。加 --dry 只檢查素材，不上傳。"""
import glob, hashlib, json, os, sys
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
H = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(H, "longform")
m = json.load(open(os.path.join(D, "meta.json"), encoding="utf-8"))
def yt():
    creds = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"], token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.readonly"])
    return build("youtube", "v3", credentials=creds, cache_discovery=False)
if m.get("thumb_only"):  # 只換已上片影片的縮圖：{"thumb_only": "影片 ID", "thumb": "檔名"}，不會上傳影片
    r = yt().thumbnails().set(videoId=m["thumb_only"], media_body=MediaFileUpload(os.path.join(D, m["thumb"]), mimetype="image/png")).execute()
    print("縮圖已換：https://youtu.be/" + m["thumb_only"], [i.get("maxres", i.get("default")) for i in r["items"]]); raise SystemExit(0)
if m.get("check_only"):  # 只讀不改：{"check_only": "影片 ID"}，看處理好沒、預約時間、縮圖、片長
    v = yt().videos().list(part="snippet,status,contentDetails,statistics", id=m["check_only"]).execute()["items"][0]
    print("讀回：", v["snippet"]["title"], "｜", v["status"]["privacyStatus"], "｜預約", v["status"].get("publishAt"), "｜長度", v["contentDetails"].get("duration"), v["contentDetails"].get("definition"), "｜上傳狀態", v["status"].get("uploadStatus"), v["status"].get("rejectionReason"), "｜縮圖", list(v["snippet"]["thumbnails"]), "｜", v.get("statistics")); raise SystemExit(0)
video, parts = os.path.join(D, m["video"]), sorted(glob.glob(os.path.join(D, m["video"] + ".part*")))
if parts:
    with open(video, "wb") as f:
        for p in parts: f.write(open(p, "rb").read())
sha = hashlib.sha256(open(video, "rb").read()).hexdigest()
if m.get("sha256") and m["sha256"] != sha: raise SystemExit(f"影片檔接起來跟原檔不一樣，不上傳：{sha}")
priv, when = m.get("privacy") or os.environ.get("LONG_PRIVACY", "unlisted"), m.get("publish_at")
print("標題：", m["title"], "｜檔案", round(os.path.getsize(video) / 1e6), "MB｜縮圖", round(os.path.getsize(os.path.join(D, m["thumb"])) / 1e6, 2), "MB｜", f"預約 {when} 公開" if when else priv)
if "--dry" in sys.argv: raise SystemExit(0)
api = yt()
body = {"snippet": {"title": m["title"][:100], "description": m["description"], "tags": m["tags"], "categoryId": "27",
                    "defaultLanguage": "zh-Hant", "defaultAudioLanguage": "zh-Hant"},
        "status": {"privacyStatus": "private" if when else priv, **({"publishAt": when} if when else {}), "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False, "embeddable": True},
        "paidProductPlacementDetails": {"hasPaidProductPlacement": False}}
req = api.videos().insert(part="snippet,status,paidProductPlacementDetails", body=body,
        media_body=MediaFileUpload(video, mimetype="video/mp4", resumable=True))
resp = None
while resp is None: _, resp = req.next_chunk()
vid = resp["id"]; print("影片上傳完成：https://youtu.be/" + vid, "隱私：", resp["status"]["privacyStatus"], "預約：", resp["status"].get("publishAt"))
try:
    api.thumbnails().set(videoId=vid, media_body=MediaFileUpload(os.path.join(D, m["thumb"]), mimetype="image/png")).execute(); print("封面已設定")
except Exception as e: print("封面設定失敗（頻道可能未驗證）：", e)
r = api.videos().list(part="snippet,status,contentDetails", id=vid).execute()["items"][0]  # 讀回來確認
print("讀回：", r["snippet"]["title"], "｜", r["status"]["privacyStatus"], "｜預約", r["status"].get("publishAt"), "｜長度", r["contentDetails"].get("duration"), "｜上傳狀態", r["status"].get("uploadStatus"))
