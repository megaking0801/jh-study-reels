import json, csv
from datetime import datetime, timedelta, timezone
q=json.load(open('queue.json'))
rows=list(csv.DictReader(open('insights_history.csv')))
by={}
for r in rows: by.setdefault(r['media_id'],[]).append(r)
def p(s):
    s=s.replace('Z','+00:00').replace('+0000','+00:00')
    d=datetime.fromisoformat(s)
    if d.tzinfo is None: d=d.replace(tzinfo=timezone.utc)
    return d
import os
print("vid, posted(TW), reach@~24h(h), reach@~48h(h), reach@~72h(h), latest(h) | followers@post")
res=[]
for it in q:
    mid=it.get('media_id')
    if not mid or mid not in by: continue
    vid=os.path.basename(it['video_url'])[:-4]
    sn=by[mid]; pt=p(sn[0]['posted_at'])
    def first(h):
        for s in sn:
            age=(p(s['fetched_at'])-pt).total_seconds()/3600
            if age>=h: return int(s['reach'] or 0),round(age)
        return None
    last=sn[-1]; la=(p(last['fetched_at'])-pt).total_seconds()/3600
    r24,r48,r72=first(20),first(44),first(68)
    res.append((vid,pt,r24,r48,r72,int(last['reach'] or 0),round(la),sn[0]['followers']))
    print(f"{vid:18s} {(pt+timedelta(hours=8)).strftime('%m/%d %H:%M')} 24:{r24} 48:{r48} 72:{r72} last:{int(last['reach'] or 0)}@{round(la)}h f{sn[0]['followers']}")
# follower series
seen={}
for r in rows:
    seen[r['fetched_at'][:16]]=r['followers']
print("FOLLOWERS")
for k,v in seen.items(): print(k,v)
