"""長片出片。python3 render.py 稿.md 出檔.mp4 [--from 秒 --to 秒] [--still 秒,秒,...] [--times 每句時間.json]
沒有配音時間檔就用每分鐘 240 字估。"""
import sys, re, json, argparse, subprocess, importlib, os
from multiprocessing import Process
from kit import *
FPS = 30
ap = argparse.ArgumentParser(); ap.add_argument('script'); ap.add_argument('out'); ap.add_argument('--shots', default='v1_shots'); ap.add_argument('--from', dest='a', type=float, default=0)
ap.add_argument('--to', dest='b', type=float); ap.add_argument('--still'); ap.add_argument('--times'); ap.add_argument('--audio'); ap.add_argument('-j', type=int, default=4); ap.add_argument('--part', type=int); A = ap.parse_args()

def narration(path):
    """回傳 [(段落, 這句前面停幾秒)]"""
    out = []; gap = 0
    for l in open(path, encoding='utf8'):
        l = l.strip()
        if not l: continue
        if l.startswith('#'): gap = max(gap, .7 if out else 0)
        elif l.startswith('【'): gap = max(gap, 1.0) if re.fullmatch(r'【停.*】', l) else gap
        else: out.append((l, gap)); gap = 0
    return out
CJK = r'[\u4e00-\u9fff0-9]'
class TL:
    def __init__(s):
        s.par = narration(A.script); s.text = ''; s.ct = []; t = 0; T = json.load(open(A.times)) if A.times else None; s.caps = []
        for i, (p, g) in enumerate(s.par):
            n = len(re.findall(CJK, p)); t0, t1 = (T[i] if T else (t + g, t + g + n / 4)); k = 0
            for ch in p:
                s.ct.append(t0 + (t1 - t0) * k / n); s.text += ch; k += bool(re.match(CJK, ch))
            k = 0; cs = split_caption(p)
            for q in cs:
                m = len(re.findall(CJK, q)); s.caps.append((t0 + (t1 - t0) * k / n, t0 + (t1 - t0) * (k + m) / n, q)); k += m
            t = t1
        s.end = t; sh = importlib.import_module(A.shots).SHOTS; s.shots = []; pos = 0
        for a, f in sh:
            if a == '@leave': st = t + .4; p = len(s.text)
            elif a == '@end': st = t + 6.4; p = len(s.text)
            else:
                p = s.text.find(a, pos); assert p >= 0, f'找不到旁白：{a}'; st = s.ct[p]; pos = p + 1
            s.shots.append([st, p, a, f])
        s.shots[0][0] = 0; s.total = t + 14
        for i, x in enumerate(s.shots): x.append(s.shots[i + 1][0] if i + 1 < len(s.shots) else s.total)
class Ctx: pass
def frame(tl, t):
    i = max(j for j, x in enumerate(tl.shots) if x[0] <= t + 1e-6); st, p, a, f, en = tl.shots[i]; c = Ctx(); c.t = t - st; c.d = en - st
    def at(s):
        q = tl.text.find(s, p); assert q >= 0, f'{a} 裡找不到 {s}'; r = tl.ct[q] - st; assert -.01 <= r <= c.d + .01, f'{a}：{s} 不在這一格'; return r
    c.at = at; cv = f(c)
    if t < tl.end + 6: paste(cv, small('阿凱是虛構人物', 28), W - 150, 46, 1, 0, .85)
    for x, y, s in tl.caps:
        if x <= t < y: paste(cv, caption(s), W / 2, 985); break
    return cv
if __name__ == '__main__':
    tl = TL(); b = min(A.b or tl.total, tl.total)
    if A.still:
        for v in A.still.split(','): Image.fromarray(frame(tl, float(v))).save(f'{A.out}_{float(v):07.2f}.jpg', quality=88)
        sys.exit()
    n0, n1 = round(A.a * FPS), round(b * FPS); k = A.j; cut = [n0 + (n1 - n0) * i // k for i in range(k + 1)]
    def work(i):
        cv2.setNumThreads(1)
        pr = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', '-threads', '1', f'{A.out}.{i}.mp4'], stdin=subprocess.PIPE)
        for j in range(cut[i], cut[i + 1]): pr.stdin.write(frame(tl, j / FPS).tobytes())
        pr.stdin.close(); sys.exit(pr.wait())
    P = [Process(target=work, args=(i,)) for i in range(k)]; [p.start() for p in P]; [p.join() for p in P]; assert all(p.exitcode == 0 for p in P)
    open(A.out + '.txt', 'w').write(''.join(f"file '{os.path.abspath(A.out)}.{i}.mp4'\n" for i in range(k)))
    subprocess.check_call(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', A.out + '.txt'] + (['-i', A.audio, '-c:a', 'aac', '-b:a', '192k'] if A.audio else []) + ['-c:v', 'copy', '-movflags', '+faststart', A.out])
    [os.remove(f'{A.out}.{i}.mp4') for i in range(k)]; os.remove(A.out + '.txt'); print(A.out, round(b - A.a, 1), '秒')
