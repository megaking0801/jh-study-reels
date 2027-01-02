#!/usr/bin/env python3
"""成片機器檢查（畫面檢查清單 v2 的 M1、M4、M5、M6）：規格、長度、靜止、無聲、響度。
用法：python3 check_video.py out/107_sq16/107_sq16.mp4 …"""
import os, sys, re, json, subprocess
LO, HI = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'account.json'), encoding='utf-8')).get('length', [34, 50])      # 片長範圍，各帳號自己定
def ff(f, *a): return subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', f, *a, '-f', 'null', '-'], capture_output=True, text=True).stderr
def limits(f):      # 某一支要做得比較短（例如片長測試），在它的 spec 寫 "length": [秒, 秒]
    sp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'specs', re.sub(r'(_yt)?\.mp4$', '', os.path.basename(f)) + '.json')
    return (json.load(open(sp, encoding='utf-8')).get('length') if os.path.exists(sp) else None) or (LO, HI)
bad = 0
for f in sys.argv[1:]:
    p = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', f], capture_output=True, text=True).stdout)
    v = [s for s in p['streams'] if s['codec_type'] == 'video'][0]; au = [s for s in p['streams'] if s['codec_type'] == 'audio'][0]; T = float(p['format']['duration'])
    fz = [(float(a), float(b)) for a, b in re.findall(r'freeze_start: ([\d.]+)[\s\S]*?freeze_duration: ([\d.]+)', ff(f, '-vf', 'freezedetect=n=0.0002:d=3', '-an'))]
    si = [(round(float(e) - float(d), 1), float(d)) for e, d in re.findall(r'silence_end: ([\d.]+) \| silence_duration: ([\d.]+)', ff(f, '-af', 'silencedetect=n=-45dB:d=1.2', '-vn'))]
    si = [x for x in si if x[0] + x[1] < T - 0.3]       # 片尾網站卡本來就沒聲音
    m = ff(f, '-af', 'ebur128=peak=true', '-vn'); m = m[m.rindex('Summary:'):]; I = float(re.search(r'I:\s*(-?[\d.]+)', m).group(1)); tp = float(re.search(r'Peak:\s*(-?[\d.]+)', m).group(1))
    e = []
    if (v['width'], v['height'], v['r_frame_rate'], v['pix_fmt'], v['codec_name'], au['codec_name']) != (1080, 1920, '30/1', 'yuv420p', 'h264', 'aac'): e.append('規格')
    lo, hi = limits(f)
    if not lo <= T <= hi: e.append(f'長度 {T:.1f}')
    if fz: e.append('靜止超過 3 秒：' + '、'.join(f'{a:.1f}s 起 {b:.1f}s' for a, b in fz))
    if si: e.append(f'無聲：{si}')
    if abs(I + 14) > 1 or tp > -1: e.append(f'響度 {I} / {tp}')
    bad += bool(e); print('NG' if e else 'ok', f.split('/')[-1], f'{T:.1f}s', f'{int(p["format"]["size"]) / 1e6:.1f}MB', f'{I} LUFS', f'{tp} dBTP', '；'.join(e))
sys.exit(1 if bad else 0)
