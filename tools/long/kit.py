"""長片合成工具：底圖運鏡、照片／鑰匙／紙條等小物件、字幕。全部用本地圖片，不連網。"""
import os, re, functools
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1920, 1080
FONTS = os.environ.get('LONG_FONTS', '/home/user/work/p1/v')
IMGS = os.environ.get('LONG_IMGS', '/mnt/project-files')
CACHE = {}

def cached(fn):
    @functools.wraps(fn)
    def g(*a, **k):
        key = (fn.__name__, repr(a), repr(sorted(k.items())))
        if key not in CACHE: CACHE[key] = fn(*a, **k)
        return CACHE[key]
    return g

@cached
def font(size, wght=700, serif=False):
    f = ImageFont.truetype(f"{FONTS}/{'NotoSerifTC' if serif else 'NotoSansTC'}.ttf", size)
    f.set_variation_by_axes([wght]); return f

def ease(x):
    x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def ramp(t, a, b): return ease((t - a) / max(1e-6, b - a))
def lerp(a, b, k): return a + (b - a) * k

# ---------- 底圖 ----------
def load(path):
    return np.array(Image.open(path).convert('RGB'))

def camera(src, cam):
    """cam=(cx,cy,zoom)，座標是原圖像素；自動不超出邊界。"""
    h, w = src.shape[:2]; cx, cy, z = cam
    base = min(w / W, h / H); vw, vh = W * base / z, H * base / z
    cx = min(max(cx, vw / 2), w - vw / 2); cy = min(max(cy, vh / 2), h - vh / 2)
    s = W / vw
    M = np.float32([[s, 0, W / 2 - cx * s], [0, s, H / 2 - cy * s]])
    return cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_CUBIC if s > 1.02 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)

def lut(img, kind):
    if not kind: return img
    x = np.arange(256) / 255.0
    if kind == 'bw':
        g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
        return np.dstack([cv2.LUT(g, np.clip((x * k) * 255, 0, 255).astype(np.uint8)) for k in (1.0, .96, .88)])
    k = {'night': (.42, .48, .66), 'cold': (.74, .88, 1.02), 'dim': (.5, .5, .52), 'dark': (.28, .28, .3)}[kind]
    return np.dstack([cv2.LUT(img[..., i], np.clip(x * k[i] * 255, 0, 255).astype(np.uint8)) for i in range(3)])

def mix(a, b, k):
    if k <= 0: return a
    if k >= 1: return b
    return cv2.addWeighted(a, 1 - k, b, k, 0)

# ---------- 小物件（RGBA）----------
def paste(cv, spr, x, y, s=1.0, rot=0.0, a=1.0):
    """把 RGBA 小物件以中心點貼上去。"""
    if a <= 0.003 or s <= 0: return cv
    h, w = spr.shape[:2]; r = np.deg2rad(rot); c, n = np.cos(r) * s, np.sin(r) * s
    bw, bh = abs(w * c) + abs(h * n), abs(w * n) + abs(h * c)
    x0, y0 = int(max(0, np.floor(x - bw / 2 - 1))), int(max(0, np.floor(y - bh / 2 - 1)))
    x1, y1 = int(min(W, np.ceil(x + bw / 2 + 1))), int(min(H, np.ceil(y + bh / 2 + 1)))
    if x1 <= x0 or y1 <= y0: return cv
    M = np.float32([[c, -n, x - x0 - c * w / 2 + n * h / 2], [n, c, y - y0 - n * w / 2 - c * h / 2]])
    p = cv2.warpAffine(spr, M, (x1 - x0, y1 - y0), flags=cv2.INTER_AREA if s < .6 else cv2.INTER_LINEAR)
    al = p[..., 3:4].astype(np.float32) * (a / 255.0)
    roi = cv[y0:y1, x0:x1].astype(np.float32)
    # 小物件存的是「已乘透明度」的顏色
    cv[y0:y1, x0:x1] = np.clip(p[..., :3].astype(np.float32) * a + roi * (1 - al), 0, 255).astype(np.uint8)
    return cv

def premul(im):
    arr = np.array(im.convert('RGBA')).astype(np.float32)
    arr[..., :3] *= arr[..., 3:4] / 255; return arr.astype(np.uint8)

def shadow(im, blur=14, dx=8, dy=12, op=.55, pad=40):
    w, h = im.size; o = Image.new('RGBA', (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    a = Image.new('L', o.size, 0); a.paste(im.getchannel('A').point(lambda v: int(v * op)), (pad + dx, pad + dy))
    o.putalpha(a.filter(ImageFilter.GaussianBlur(blur))); o.alpha_composite(im, (pad, pad)); return o

def paper(w, h, col=(243, 235, 216), seed=1):
    r = np.random.default_rng(seed); n = cv2.GaussianBlur(r.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 2) * 9
    n += cv2.resize(r.normal(0, 1, (max(2, h // 60), max(2, w // 60))).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC) * 3
    return Image.fromarray(np.clip(np.array(col, np.float32) + n[..., None], 0, 255).astype(np.uint8)).convert('RGBA')

@cached
def tag(text, size=64, col=(38, 28, 22), bg=(243, 235, 216), wght=800, pad=(34, 18), serif=False, seed=3):
    """紙條：可多行。"""
    f = font(size, wght, serif); L = text.split('\n'); sp = int(size * 1.28)
    w = int(max(f.getlength(l) for l in L)) + pad[0] * 2; h = sp * len(L) + pad[1] * 2
    im = paper(w, h, bg, seed + len(text)); d = ImageDraw.Draw(im)
    for i, l in enumerate(L):
        d.text((w / 2, pad[1] + sp * (i + .5)), l, font=f, fill=col, anchor='mm')
    return premul(shadow(im, 10, 5, 8, .5))

@cached
def text(t, size=110, col=(255, 255, 255), wght=900, stroke=10, scol=(15, 12, 10)):
    f = font(size, wght); L = t.split('\n'); sp = int(size * 1.25)
    w = int(max(f.getlength(l) for l in L)) + stroke * 2 + 60; h = sp * len(L) + stroke * 2 + 40
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i, l in enumerate(L):
        d.text((w / 2, 20 + stroke + sp * (i + .5)), l, font=f, fill=col, anchor='mm', stroke_width=stroke, stroke_fill=scol)
    return premul(im)

@cached
def small(t, size=30):
    return text(t, size, (235, 235, 235), 600, 4)

@cached
def stamp(t, size=96, col=(186, 32, 30)):
    f = font(size, 900, True); w = int(f.getlength(t)) + 80; h = int(size * 1.55)
    im = Image.new('L', (w, h), 0); d = ImageDraw.Draw(im)
    d.rounded_rectangle((6, 6, w - 7, h - 7), 14, outline=255, width=9); d.text((w / 2, h / 2), t, font=f, fill=255, anchor='mm')
    r = np.random.default_rng(5); n = cv2.GaussianBlur(r.random((h, w)).astype(np.float32), (0, 0), 2.2)
    a = np.array(im).astype(np.float32) * np.clip((n - .40) * 14, .25, 1) * .95
    o = Image.new('RGBA', (w, h), col + (0,)); o.putalpha(Image.fromarray(a.astype(np.uint8))); return premul(o)

def framed(im, border=16, seed=2, aged=True):
    """照片加白邊和陰影。"""
    w, h = im.size; p = paper(w + border * 2, h + border * 2, (238, 232, 218), seed)
    p.paste(im, (border, border)); return premul(shadow(p, 16, 8, 13, .6))

@cached
def cross(w, h, col=(196, 28, 26), th=16):
    im = Image.new('RGBA', (w * 2, h * 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im); m = th * 2
    d.line((m, m, w * 2 - m, h * 2 - m), fill=col + (235,), width=th * 2); d.line((w * 2 - m, m, m, h * 2 - m), fill=col + (235,), width=th * 2)
    return premul(im.resize((w, h), Image.LANCZOS))

# ---------- 字幕 ----------
def split_caption(s, lim=17):
    parts = re.findall(r'[^，。？！；]+[，。？！；]*[」]?', s); out = []; cur = ''
    n = lambda x: len(re.sub(r'[，。？！；「」、：]', '', x))
    for p in parts:
        if cur and (n(cur) + n(p) > lim or re.search(r'[。？！；]」?$', cur)): out.append(cur); cur = p
        else: cur += p
    if cur: out.append(cur)
    return out

@cached
def caption(s):
    s = re.sub(r'[，。；：]+(」?)$', r'\1', s)
    return text(s, 56, (255, 255, 255), 700, 7)
