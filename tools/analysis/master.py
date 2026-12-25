import json, csv, subprocess, sys, os
from datetime import datetime, timedelta, timezone
TW=timezone(timedelta(hours=8))
q=json.load(open('queue.json'))
rows=list(csv.DictReader(open('insights_history.csv')))
by={}
for r in rows:
    by.setdefault(r['media_id'],[]).append(r)
def dur(f):
    try:
        return float(subprocess.check_output(['ffprobe','-v','0','-show_entries','format=duration','-of','csv=p=0',f]).decode().strip())
    except Exception as e: return None
out=[]
for i,it in enumerate(q):
    vid=os.path.basename(it['video_url']).replace('.mp4','')
    mid=it.get('media_id')
    snaps=by.get(mid,[]) if mid else []
    last=snaps[-1] if snaps else {}
    pa=it.get('posted_at')
    pt=None
    if pa:
        pt=datetime.fromisoformat(pa).replace(tzinfo=timezone.utc).astimezone(TW)
    d=dur(it['video_file'].replace('_yt','')) if os.path.exists(it['video_file'].replace('_yt','')) else None
    out.append(dict(n=i+1,vid=vid,date=it['date'],time=it['time'],status=it['status'],trial=it.get('trial'),posted_tw=pt.strftime('%m/%d %H:%M') if pt else '',title=it['title'],dur=round(d,1) if d else None,
        views=int(last.get('views') or 0),reach=int(last.get('reach') or 0),likes=int(last.get('likes') or 0),comments=int(last.get('comments') or 0),shares=int(last.get('shares') or 0),saved=int(last.get('saved') or 0),avg=round(int(last.get('avg_watch_ms') or 0)/1000,1),nsnap=len(snaps),last_fetch=last.get('fetched_at','')[:16],yt_id=it.get('yt_id'),fb=bool(it.get('fb_id')),note=it.get('note')))
json.dump(out,open('master.json','w'),ensure_ascii=False,indent=0)
for o in out:
    print(f"{o['n']:3d} {o['vid']:18s} {o['posted_tw'] or o['date']+' '+o['time']:12s} {o['status'][:4]} {'T' if o['trial'] else ' '} d{o['dur']} R{o['reach']:6d} V{o['views']:6d} L{o['likes']:4d} C{o['comments']:3d} S{o['shares']:4d} sv{o['saved']:3d} aw{o['avg']:5.1f} | {o['title'][:40]}")
