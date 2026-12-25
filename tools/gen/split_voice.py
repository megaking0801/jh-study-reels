#!/usr/bin/env python3
"""把「一整支一口氣唸完」的配音切成一句一個檔（out/<id>/audio/L*.wav），並加速 1.2 倍（不改音高）。
作法：找出所有停頓，用動態規劃挑出句子之間的切點，讓每段長度和該句字數成比例、而且偏好較長的停頓。
切完一定要跑 tts.py --reuse：它會用語音辨識逐句回聽，切錯或唸錯會標 XX。
用法：python3 split_voice.py specs/107_sq16.json 整支配音.mp3"""
import sys, os, json, re, subprocess
import numpy as np, soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__)); SR = 44100; TEMPO = 1.2
spec = json.load(open(sys.argv[1])); src = sys.argv[2]
ad = os.path.join(HERE, 'out', spec['id'], 'audio'); os.makedirs(ad, exist_ok=True)
tmp = os.path.join(ad, '_all.wav'); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-ar', str(SR), '-ac', '1', tmp], check=True)
a, _ = sf.read(tmp, dtype='float32'); os.remove(tmp)
lines = [n for n in spec['narration'] if not n.get('silent')]
h = int(0.01 * SR); rms = np.array([np.sqrt(np.mean(a[i:i + h] ** 2)) for i in range(0, len(a) - h, h)])
quiet = rms < max(0.004, np.percentile(rms, 90) * 0.12)
gaps = []; i = 0
while i < len(quiet):
    if quiet[i]:
        j = i
        while j < len(quiet) and quiet[j]: j += 1
        if j - i >= 6: gaps.append((i * .01, j * .01))
        i = j
    else: i += 1
head = gaps[0][1] if gaps and gaps[0][0] < 0.05 else 0.0
tail = gaps[-1][0] if gaps and gaps[-1][1] > len(a) / SR - 0.05 else len(a) / SR
mid = [g for g in gaps if g[0] > head and g[1] < tail]
w = [len(re.sub(r'[，。！？：、；]', '', n['tts'])) + 1.2 * len(re.findall(r'[，。！？：、；](?!$)', n['tts'])) for n in lines]
rate = (tail - head - 0.45 * (len(lines) - 1)) / sum(w)
# best[k][g]：第 k 句結束在第 g 個停頓的最低代價
INF = 1e9; K = len(lines); G = len(mid); best = [[INF] * G for _ in range(K)]; frm = [[-1] * G for _ in range(K)]
def cost(k, s, e): return ((e - s) / (w[k] * rate) - 1) ** 2 * min(w[k], 8)
def pen(g): return max(0.0, 0.6 - (g[1] - g[0])) * 4      # 停頓越短，越不像句子之間
for g in range(G): best[0][g] = cost(0, head, mid[g][0]) + pen(mid[g])
for k in range(1, K - 1):
    for g in range(k, G):
        for p in range(k - 1, g):
            c = best[k - 1][p] + cost(k, mid[p][1], mid[g][0]) + pen(mid[g])
            if c < best[k][g]: best[k][g] = c; frm[k][g] = p
end = min(range(G), key=lambda p: best[K - 2][p] + cost(K - 1, mid[p][1], tail)); cut = [end]
for k in range(K - 2, 0, -1): cut.append(frm[k][cut[-1]])
cut = [mid[c] for c in reversed(cut)]
# 用語音辨識微調：相鄰兩句之間試每一個停頓，挑「前後兩段聽起來最像腳本」的那個
import difflib, sherpa_onnx
from opencc import OpenCC
from tts_lib import B as MODELS
k_ = MODELS + '/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17'
rec = sherpa_onnx.OfflineRecognizer.from_sense_voice(model=k_ + '/model.int8.onnx', tokens=k_ + '/tokens.txt', num_threads=4, use_itn=False, language='zh')
t2s = OpenCC('t2s'); norm = lambda t: re.sub(r'[^0-9a-z\u4e00-\u9fff]', '', t2s.convert(t).lower()); exp = [norm(n['tts']) for n in lines]; memo = {}
def sim(k, s, e):
    if (k, s, e) not in memo:
        st_ = rec.create_stream(); st_.accept_waveform(SR, a[int(s * SR):int(e * SR)]); rec.decode_stream(st_)
        memo[(k, s, e)] = difflib.SequenceMatcher(None, norm(st_.result.text), exp[k]).ratio()
    return memo[(k, s, e)]
for _ in range(4):
    moved = 0
    for k in range(K - 1):
        s0 = cut[k - 1][1] if k else head; e1 = cut[k + 1][0] if k + 1 < K - 1 else tail
        cand = [g for g in mid if g[0] > s0 + .2 and g[1] < e1 - .2]
        val = lambda g: sim(k, s0, g[0]) + sim(k + 1, g[1], e1) + min(g[1] - g[0], .6) * 0.05
        best_g = max(cand, key=val)
        if best_g != cut[k] and val(best_g) > val(cut[k]) + .01: cut[k] = best_g; moved += 1
    if not moved: break
st = [head] + [c[1] for c in cut]; en = [c[0] for c in cut] + [tail]
low = [(n['id'], round(sim(k, st[k], en[k]), 2)) for k, n in enumerate(lines) if sim(k, st[k], en[k]) < .7]
if low: print('  聽起來和腳本差比較多，請人工看：', low)
for n, s, e in zip(lines, st, en):
    p = os.path.join(ad, '_s.wav'); sf.write(p, a[max(0, int((s - .04) * SR)):int((e + .06) * SR)], SR)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', p, '-af', f'atempo={TEMPO}', '-ar', str(SR), '-ac', '1', os.path.join(ad, n['id'] + '.wav')], check=True); os.remove(p)
print(spec['id'], K, '句', '切點停頓最短', round(min(c[1] - c[0] for c in cut), 2), '秒')
