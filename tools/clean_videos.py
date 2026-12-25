#!/usr/bin/env python3
"""清掉 videos/ 裡已經發完的影片檔，騰出 GitHub Pages 空間（網站上限約 1 GB）。
只刪：queue.json 裡 IG 和 YouTube 都是 posted、有 media_id 和 yt_id、發片日在 --before 之前，而且沒有其他未發完項目共用的檔。
不碰：還沒發的、撤下的、佇列裡找不到的檔。刪掉的檔仍在 git 歷史裡，可用
  git log --diff-filter=D --format=%h -1 -- videos/<檔名>   再   git checkout <該版本>^ -- videos/<檔名>
用法：python3 tools/clean_videos.py --before 2026-12-25           （只列出）
      python3 tools/clean_videos.py --before 2026-12-25 --delete  （真的刪）"""
import json, os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
before = sys.argv[sys.argv.index('--before') + 1]
q = json.load(open(os.path.join(ROOT, 'queue.json'), encoding='utf8'))
files = lambda x: {x['video_file'], 'videos/' + x['video_url'].split('/')[-1]}
done = lambda x: x['status'] == 'posted' and x.get('yt_status') == 'posted' and x.get('media_id') and x.get('yt_id') and x['date'] < before
keep = set().union(*[files(x) for x in q if not done(x)])
gone = sorted(f for f in set().union(*[files(x) for x in q if done(x)]) - keep if os.path.exists(os.path.join(ROOT, f)))
size = lambda fs: sum(os.path.getsize(os.path.join(ROOT, f)) for f in fs) / 1e6
print(f'可刪 {len(gone)} 個檔，{size(gone):.0f} MB')
if '--delete' in sys.argv:
    for f in gone: os.remove(os.path.join(ROOT, f))
left = ['videos/' + f for f in os.listdir(os.path.join(ROOT, 'videos'))]
miss = [f for f in keep if not os.path.exists(os.path.join(ROOT, f))]
print(f'videos/ 目前 {len(left)} 個檔，{size(left):.0f} MB；還要用的檔缺 {len(miss)} 個 {miss}')
sys.exit(1 if miss else 0)
