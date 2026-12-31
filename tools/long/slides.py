"""投影片式出片：一句話一張圖，慢慢放大、淡入淡出，下面放字幕，數字疊在圖上。
用法：python3 slides.py 設定.py 輸出.mp4 [--still 秒,秒 輸出前綴]
設定檔要有 SLIDES = [dict(img=路徑, lines=[句子], view=((cx,cy,放大),(cx,cy,放大)), marks=[(第幾句, 圖層函式[, 這張圖出來後第幾秒])], hold=秒, pre=先修圖的函式)]，NOTE = 角落小字。"""
import functools, multiprocessing, os, re, runpy, subprocess, sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFilter
from kit import font

cv2.setNumThreads(1)  # 之後要 fork，OpenCV 自己不能先開執行緒
W, H, FPS, FADE, CPS = 1920, 1080, 30, .5, 4.0


def dur(s): return max(1.3, len(re.findall(r'[\u4e00-\u9fffA-Za-z0-9]', s)) / CPS + .12)


def number(im, xy, big, small='', col=(255, 226, 140), size=150, anchor='mm'):
    """直接寫在畫面裡的數字：大字加柔邊陰影，小字在上面。"""
    lay = Image.new('L', im.size, 0); d = ImageDraw.Draw(lay)
    f, g = font(size, 900, True), font(int(size * .36), 700)
    d.text(xy, big, font=f, fill=255, anchor=anchor)
    if small: d.text((xy[0], xy[1] - size * .85), small, font=g, fill=255, anchor=anchor)
    sh = lay.filter(ImageFilter.GaussianBlur(14)).point(lambda v: min(255, v * 2))
    im.paste((12, 10, 8), (0, 4), sh); im.paste(col, (0, 0), lay)
    return im


def caption(t):
    f = font(50, 700); w = int(f.getlength(t)) + 70
    im = Image.new('RGBA', (w, 86), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, 85), 10, fill=(0, 0, 0, 165))
    d.text((w / 2, 43), t, font=f, fill=(255, 255, 255, 255), anchor='mm')
    return np.array(im)


def paste(fr, im, x, y, k=1.0):
    h, w = im.shape[:2]; a = (im[..., 3:].astype(np.uint16) * int(k * 255) // 255); r = fr[y:y + h, x:x + w]
    r[:] = ((r * (255 - a) + im[..., :3] * a) // 255).astype(np.uint8)


def build(slides):
    out, t = [], 0.0
    for s in slides:
        L = list(zip(s['lines'], s.get('durs') or map(dur, s['lines']))); n = sum(d for _, d in L) + s.get('hold', .3)
        src = s['img'] if isinstance(s['img'], Image.Image) else Image.open(s['img']); base = src.convert('RGB').resize((W, H), Image.LANCZOS); base = s.get('pre', lambda m: m)(base); states = [(0.0, np.array(base))]
        starts = [sum(d for _, d in L[:i]) for i in range(len(L))]
        for i, fn, *at in s.get('marks', []):
            base = fn(base.copy()); states.append((at[0] if at else starts[i] + .3 if i else .8, np.array(base)))
        caps = [(a, a + d, caption(x)) for (x, d), a in zip(L, starts) if x]
        out.append(dict(t0=t, n=n, states=states, caps=caps, view=s.get('view', ((960, 540, 1.0), (960, 540, 1.06))), tag=s.get('tag')))
        t += n
    return out, t


def pic(s, u):
    src = s['states'][0][1]
    for a, im in s['states'][1:]:
        if u >= a + .5: src = im
        elif u > a: src = cv2.addWeighted(im, (u - a) / .5, src, 1 - (u - a) / .5, 0)
    p = min(1, max(0, u / (s['n'] + FADE))); (x0, y0, z0), (x1, y1, z1) = s['view']
    z = z0 + (z1 - z0) * p; cx, cy = x0 + (x1 - x0) * p, y0 + (y1 - y0) * p
    cx, cy = min(max(cx, W / 2 / z), W - W / 2 / z), min(max(cy, H / 2 / z), H - H / 2 / z)
    M = np.float32([[z, 0, W / 2 - cx * z], [0, z, H / 2 - cy * z]])
    return cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def frame(S, t, note, intro=None):
    i = max(k for k, s in enumerate(S) if s['t0'] <= t + 1e-6); s = S[i]; u = t - s['t0']; fr = pic(s, u)
    if i and u < FADE: q = S[i - 1]; fr = cv2.addWeighted(fr, u / FADE, pic(q, q['n'] + u), 1 - u / FADE, 0)
    fr = fr.copy()
    for a, b, c in s['caps']:
        if a <= u < b: paste(fr, c, (W - c.shape[1]) // 2, 950)
    if note is not None: paste(fr, note, 30, 24)
    if s['tag'] and u < 2.6:  # 段落標題：每段第一張的左上角，約 2 秒
        paste(fr, chapter(s['tag']), 48, 44, min(1, u / .3, (2.6 - u) / .4))
    if intro is not None and .4 < t < 6.4:  # 片頭免責聲明：淡入、慢慢往左飄、淡出
        paste(fr, intro, int((W - intro.shape[1]) / 2 + 60 - 20 * (t - .4)), 36, min(1, (t - .4) / .6, (6.4 - t) / .6))
    return fr


def split(t, n=21):
    """一句太長就照標點切成幾段字幕，每段最多 n 個字左右。"""
    out = []
    for q in re.findall(r'.+?(?:[。？！][」]?|$)', t):
        if not q: continue
        if len(q) <= n: out.append(q); continue
        cur = ''
        for w in re.findall(r'[^，：；]+(?:[，：；]|$)', q):
            if cur and len(cur) + len(w) > n: out.append(cur); cur = ''
            cur += w
        if cur: out.append(cur)
    r = []
    for q in out:
        if r and len(r[-1]) + len(q) <= 13: r[-1] += q
        else: r.append(q)
    return r


def blank(name, what):
    """圖還沒到的佔位畫面。"""
    im = Image.new('RGB', (W, H), (58, 60, 66)); d = ImageDraw.Draw(im)
    d.text((W / 2, 400), f'圖還沒好：{name}', font=font(64, 800), fill=(200, 205, 215), anchor='mm')
    for i, k in enumerate(range(0, len(what), 30)): d.text((W / 2, 520 + i * 60), what[k:k + 30], font=font(42, 500), fill=(170, 176, 188), anchor='mm')
    return im


def small(t, size=26):
    f = font(size, 600); w = int(f.getlength(t)) + 28; h = int(size * 1.7); im = Image.new('RGBA', (w, h), (0, 0, 0, 120))
    ImageDraw.Draw(im).text((w / 2, h / 2), t, font=f, fill=(235, 235, 235, 255), anchor='mm'); return np.array(im)


@functools.lru_cache(None)
def chapter(t):
    f = font(58, 900); w = int(f.getlength(t)) + 76; im = Image.new('RGBA', (w, 104), (20, 22, 30, 232)); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 13, 104), fill=(255, 205, 40, 255)); d.text((w / 2 + 6, 52), t, font=f, fill=(255, 255, 255, 255), anchor='mm'); return np.array(im)


if __name__ == '__main__':
    cfg = runpy.run_path(sys.argv[1]); S, T = build(cfg['SLIDES']); note = small(cfg['NOTE']) if cfg.get('NOTE') else None; intro = small(cfg['INTRO'], 36) if cfg.get('INTRO') else None
    if '--still' in sys.argv:
        k = sys.argv.index('--still')
        for x in sys.argv[k + 1].split(','): Image.fromarray(frame(S, float(x), note, intro)).save(f'{sys.argv[k + 2]}_{x}.jpg', quality=88)
        print([round(s['t0'], 1) for s in S], round(T, 1)); sys.exit()
    # 分段同時出，再無縫接起來（畫面只跟時間有關，切在哪都一樣）
    N, J, out = int(T * FPS), min(os.cpu_count() or 1, 8), sys.argv[2]; cut = [N * k // J for k in range(J + 1)]

    def part(k):
        cv2.setNumThreads(1)
        ff = subprocess.Popen(f'ffmpeg -y -loglevel error -f rawvideo -pix_fmt rgb24 -s {W}x{H} -r {FPS} -i - -c:v libx264 -preset veryfast -crf 19 -pix_fmt yuv420p -threads 1'.split() + [f'{out}.{k}.mp4'], stdin=subprocess.PIPE)
        for i in range(cut[k], cut[k + 1]): ff.stdin.write(frame(S, i / FPS, note, intro).tobytes())
        ff.stdin.close(); sys.exit(ff.wait())
    ps = [multiprocessing.get_context('fork').Process(target=part, args=(k,)) for k in range(J)]
    for x in ps: x.start()
    for x in ps: x.join()
    if any(x.exitcode for x in ps): sys.exit('有一段沒出好')
    with open(out + '.txt', 'w') as f: f.writelines(f"file '{os.path.abspath(out)}.{k}.mp4'\n" for k in range(J))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', out + '.txt', '-c', 'copy', '-movflags', '+faststart', out], check=True)
    for k in range(J): os.remove(f'{out}.{k}.mp4')
    os.remove(out + '.txt'); print('done', round(T, 1))
