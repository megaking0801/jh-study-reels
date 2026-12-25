#!/usr/bin/env python3
"""配音：讀 spec 的 narration，每句產生一個 wav，量長度、用 ASR 回聽核對數字，寫出 narration.json 和 voice.wav。
用法：python3 tts.py specs/sq16.json            （離線 kokoro 暫代配音）
      python3 tts.py specs/sq16.json --reuse    （不重新合成，直接用 out/<id>/audio/ 裡現有的 L*.wav，例如 ElevenLabs 產生的）"""
import sys, os, json, re, subprocess
import numpy as np, soundfile as sf
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.dirname(os.path.abspath(__file__))
spec = json.load(open(sys.argv[1])); reuse = '--reuse' in sys.argv
out = os.path.join(HERE, 'out', spec['id']); ad = os.path.join(out, 'audio'); os.makedirs(ad, exist_ok=True)
SR = 44100
def trim(a, sr, thr=0.012, pad=0.03):
    idx = np.where(np.abs(a) > thr)[0]
    if len(idx) == 0: return a
    i0 = max(0, idx[0] - int(pad*sr)); i1 = min(len(a), idx[-1] + int(pad*sr)); return a[i0:i1]
def resample(a, sr):
    if sr == SR: return a
    tmp_in, tmp_out = os.path.join(ad, '_in.wav'), os.path.join(ad, '_out.wav')
    sf.write(tmp_in, a, sr)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp_in, '-ar', str(SR), '-ac', '1', tmp_out], check=True)
    b, _ = sf.read(tmp_out, dtype='float32'); os.remove(tmp_in); os.remove(tmp_out); return b
from tts_lib import asr, recog
v = spec.get('voice', {})
if not reuse:
    from tts_lib import kokoro
    tts = kokoro()
    for n in spec['narration']:
        if n.get('silent'): continue
        g = tts.generate(n['tts'], sid=v.get('sid', 21), speed=n.get('speed', v.get('speed', 1.2)))
        a = trim(np.array(g.samples, dtype='float32'), g.sample_rate)
        sf.write(os.path.join(ad, n['id'] + '.wav'), resample(a, g.sample_rate), SR)
CN = {'零':0,'一':1,'二':2,'兩':2,'两':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9,'十':10}
def big(m):   # 一百七十五 → 175、兩千零四十八 → 2048
    t = m.group(0); v = 0; cur = 0
    for ch in t:
        if ch in CN and ch != '十': cur = CN[ch]
        elif ch == '十': v += (cur or 1) * 10; cur = 0
        elif ch == '百': v += cur * 100; cur = 0
        elif ch == '千': v += cur * 1000; cur = 0
    return str(v + cur)
def nums(s):
    s = s.replace('負', '-').replace('负', '-').replace('−', '-')
    s = re.sub(r'[零一二兩两三四五六七八九十百千]*[百千][零一二兩两三四五六七八九十百千]*', big, s)
    s = re.sub(r'十([一二三四五六七八九])', lambda m: str(10 + CN[m.group(1)]), s)
    s = re.sub(r'十(\d)', r'1\1', s)
    s = re.sub(r'[零一二兩两三四五六七八九十]', lambda m: str(CN[m.group(0)]), s)
    return re.findall(r'-?\d+', s)
rec = asr(); t = v.get('lead', 0.12); lines = []; chunks = [np.zeros(int(t*SR), dtype='float32')]; bad = 0
for n in spec['narration']:
    if n.get('silent'):   # 沒有旁白的畫面（例如片尾網站卡）：只佔時間
        d = float(n['silent']); lines.append({'id': n['id'], 'tts': '', 'sub': n['sub'], 'file': None, 'start': round(t, 3), 'end': round(t + d, 3), 'asr': '', 'expect': [], 'asr_ok': True})
        chunks.append(np.zeros(int(d*SR), dtype='float32')); t += d; continue
    f = os.path.join(ad, n['id'] + '.wav'); a, sr = sf.read(f, dtype='float32')
    if a.ndim > 1: a = a[:, 0]
    a = trim(resample(a, sr), SR); d = len(a) / SR
    heard = recog(rec, f); got = nums(heard); exp = n.get('expect', [])
    ok = all(e in got for e in exp); bad += (not ok)
    gap = n.get('gap', v.get('gap', 0.22))
    lines.append({'id': n['id'], 'tts': n['tts'], 'sub': n['sub'], 'file': 'audio/' + n['id'] + '.wav', 'start': round(t, 3), 'end': round(t + d, 3), 'asr': heard, 'expect': exp, 'asr_ok': ok})
    print(('OK ' if ok else 'XX '), n['id'], f'{t:6.2f}-{t+d:6.2f}', heard, '| expect', exp)
    chunks += [a, np.zeros(int(gap*SR), dtype='float32')]; t += d + gap
total = round(t, 3)
raw = os.path.join(out, 'voice_raw.wav'); sf.write(raw, np.concatenate(chunks), SR)
# 響度：目標 -14 LUFS、真峰值 <= -1.5 dBTP。先量，再加增益＋限幅器，量不到就再調一次。
def measure(f):
    m = subprocess.run(['ffmpeg', '-hide_banner', '-i', f, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr
    tail = m[m.rindex('Summary:'):]
    return float(re.search(r'I:\s*(-?[\d.]+) LUFS', tail).group(1)), float(re.search(r'Peak:\s*(-?[\d.]+) dBFS', tail).group(1))
voice = os.path.join(out, 'voice.wav'); I0, _ = measure(raw); gain = -14 - I0
for k in range(4):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', raw, '-af', f'volume={gain:.2f}dB,alimiter=limit=0.75:attack=3:release=60:level=disabled', '-ar', '48000', voice], check=True)
    I, TP = measure(voice)
    if abs(I + 14) <= 0.3: break
    gain += (-14 - I)
print(f'loudness {I:.1f} LUFS, true peak {TP:.1f} dBTP')
json.dump({'id': spec['id'], 'total': total, 'engine': 'reuse' if reuse else v.get('engine', 'kokoro'), 'lines': lines}, open(os.path.join(out, 'narration.json'), 'w'), ensure_ascii=False, indent=1)
print('total', total, 's; ASR 不符句數:', bad)
