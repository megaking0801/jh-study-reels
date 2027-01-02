#!/usr/bin/env python3
"""把第 2 輪 8 支（119～126）排進 queue.json：1/4～1/7 每天 18:00、21:00。原長版和短版交錯，兩個時段各半。
不加參數只檢查，--write 才寫入。檔案、驗算、時段有沒有撞到，任何一項不對就停。"""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); sys.path.insert(0, ROOT)
import factory
PLAN = [('119_pow100', '2027-01-04', '18:00'), ('120_noroot', '2027-01-04', '21:00'), ('121_sqdiag', '2027-01-05', '18:00'), ('122_surdcmp', '2027-01-05', '21:00'),
        ('123_arcang', '2027-01-06', '18:00'), ('124_powbase', '2027-01-06', '21:00'), ('125_sqrtneg', '2027-01-07', '18:00'), ('126_iso37', '2027-01-07', '21:00')]
q = json.load(open(os.path.join(ROOT, 'queue.json'), encoding='utf-8')); used = {(x['date'], x.get('time', '18:00')) for x in q}; new = []
for sid, d, t in PLAN:
    s = json.load(open(os.path.join(ROOT, 'tools', 'gen', 'specs', sid + '.json'), encoding='utf-8')); n = factory.verify(s)
    assert (d, t) not in used, f'{d} {t} 已經有片'
    assert not any(x['title'] == s['post']['title'] or x['video_url'].endswith(f'/{sid}.mp4') for x in q), f'{sid} 已經在佇列裡'
    for f in (sid + '.mp4', sid + '_yt.mp4'): assert os.path.getsize(os.path.join(ROOT, 'videos', f)) > 1e6, f
    it = factory.build_item(factory.acc(), sid, s['post'], d, t); it.update({k: s[k] for k in ('pattern', 'variant_of') if s.get(k)}); new.append(it)
    print(d, t, sid, s['pattern']['format'], f'驗算 {n} 條', s['post']['title'])
if '--write' in sys.argv:
    for it in new: factory.queue(it)
