"""第 1 支「富不過三代是真的嗎？」的素材：挑好的圖、五層樓的燈、照片剪貼。"""
from kit import *
PICK = dict(P01='P01a', P02='P02e', P03='P03b', P04='P04c', P06='P06c', P12='P12c', P13='P13b', P14='P14a', P15='P15c',
            P16='P16b', P17='P17a', P18='P18a', P19='P19b', P20='P20b', P21='P21a', P22='P22a', P32='P32a')
PICK.update(P05='P05a', P07='P07b', P08='P08a', P09='P09a', P10='P10a', P25='P25a', P33='P33a')
J3X = f'{IMGS}/YT長片試播_1228/縮圖_第1支_富不過三代/甲_計程車司機版/製作檔/J3x.png'

def blur_box(a, box, k=15):
    x0, y0, x1, y1 = box; r = a[y0:y1, x0:x1].copy(); b = cv2.GaussianBlur(r, (0, 0), k)
    m = np.zeros(r.shape[:2], np.float32); cv2.rectangle(m, (10, 10), (r.shape[1] - 10, r.shape[0] - 10), 1, -1); m = cv2.GaussianBlur(m, (0, 0), 6)[..., None]
    a[y0:y1, x0:x1] = (b * m + r * (1 - m)).astype(np.uint8)

@cached
def img(n):
    if n == 'J3x':
        a = load(J3X); return cv2.resize(a, (1920, 1080), interpolation=cv2.INTER_AREA) if a.shape[1] != 1920 else a
    a = load(f'{IMGS}/片1_{PICK[n]}.png').copy()
    if n == 'P14': blur_box(a, (165, 105, 275, 225), 9)
    if n == 'P12': blur_box(a, (1360, 545, 1430, 650), 6)
    if n == 'P09':  # 手機白畫面補上房價
        u = Image.new('RGB', (360, 800), (250, 250, 250)); d = ImageDraw.Draw(u); d.rectangle((0, 90, 360, 330), fill=(196, 208, 218)); d.rectangle((120, 130, 240, 330), fill=(92, 116, 138))
        for y in range(145, 320, 22): d.line((130, y, 230, y), fill=(240, 214, 150), width=6)
        for t, y, z, c in (('這棟大樓', 395, 50, (60, 60, 60)), ('一戶', 480, 60, (60, 60, 60)), ('3,000 萬', 570, 82, (200, 30, 26)), ('假設價格', 660, 34, (130, 130, 130))): d.text((180, y), t, font=font(z, 800), fill=c, anchor='mm')
        q = np.float32([[1137, 580], [1280, 574], [1168, 940], [1028, 915]]); M = cv2.getPerspectiveTransform(np.float32([[0, 0], [360, 0], [360, 800], [0, 800]]), q)
        p = cv2.warpPerspective(np.array(u), M, (1920, 1080), borderValue=(255, 255, 255)); m = cv2.fillConvexPoly(np.zeros((1080, 1920), np.uint8), q.astype(np.int32), 1).astype(bool)
        a[m] = (a[m].astype(np.uint16) * p[m] // 255).astype(np.uint8)
    if n == 'P03':  # 空白招牌補「五金行」
        im = Image.fromarray(a); d = ImageDraw.Draw(im); f = font(30, 900)
        for i, ch in enumerate('五金行'): d.text((845 + i * 58, 791), ch, font=f, fill=(240, 228, 205), anchor='mm')
        a = np.array(im)
    return a
_V = {}
def clip(n, t, rate=1.0):
    """會動的畫面（已補幀的 片1_*_動_順.mp4）第 t 秒的那一格，超過就停在最後一格。"""
    if n not in _V:
        v = cv2.VideoCapture(f'{IMGS}/片1_{n}_動_順.mp4'); _V[n] = [v, -1, None, v.get(cv2.CAP_PROP_FPS), int(v.get(cv2.CAP_PROP_FRAME_COUNT))]
    c = _V[n]; i = min(c[4] - 3, max(0, round(t * rate * c[3])))
    if i < c[1] or i > c[1] + 12: c[0].set(cv2.CAP_PROP_POS_FRAMES, i); c[1] = i - 1
    while c[1] < i:
        ok, f = c[0].read(); c[1] += 1
        if ok: c[2] = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
    return c[2]
def has(n): return n == 'J3x' or n in PICK

# ---- 五層樓的燈 ----
FY = {5: (40, 222), 4: (222, 374), 3: (374, 545), 2: (545, 745), 1: (745, 1052)}
WIN = {5: [(829, 124, 881, 193), (923, 124, 976, 193), (1020, 124, 1073, 193)], 4: [(824, 262, 878, 344), (923, 262, 979, 344), (1025, 262, 1079, 344)],
       3: [(817, 411, 877, 506), (924, 411, 986, 506), (1032, 411, 1093, 506)], 2: [(811, 587, 877, 696), (924, 587, 991, 696), (1036, 587, 1100, 696)]}
SIL = np.array([(747, 46), (1158, 40), (1132, 190), (1132, 380), (1150, 560), (1165, 745), (1196, 760), (1190, 1052), (745, 1052), (735, 755), (760, 745), (766, 560), (772, 390), (775, 190)], np.int32)
@cached
def fmask(f):
    m = np.zeros((1080, 1920), np.uint8); cv2.fillPoly(m, [SIL], 255); m = cv2.erode(m, np.ones((7, 7), np.uint8)); y0, y1 = FY[f]; k = np.zeros_like(m); k[y0:y1] = 255
    return cv2.GaussianBlur(cv2.bitwise_and(m, k), (0, 0), 3).astype(np.float32)[..., None] / 255
@cached
def house_on():
    a = img('P03').astype(np.float32)
    for f, bs in WIN.items():
        for x0, y0, x1, y1 in bs:
            r = a[y0:y1, x0:x1]; g = r.mean(2, keepdims=True) / 255
            warm = np.concatenate([np.clip(g * 1.9, .12, 1) * 255, np.clip(g * 1.45, .06, .80) * 255, np.clip(g * .55, .02, .30) * 255], 2)
            k = .75 if f == 2 or (f == 3 and x0 == 924) else .25
            a[y0:y1, x0:x1] = r * (1 - k) + warm * k
    return np.clip(a, 0, 255).astype(np.uint8)
def house(st, env=1.0):
    """st: {樓層: 0~1 亮度}，沒寫的當 1。env 是周圍亮度。"""
    key = tuple(round(st.get(f, 1) * 20) / 20 for f in (1, 2, 3, 4, 5)) + (round(env * 20) / 20,)
    return _house(key)
_H = {}
def _house(key):
    if key in _H: return _H[key]
    a = house_on().astype(np.float32); g = np.ones((1080, 1920, 1), np.float32) * key[5]
    for f, s in zip((1, 2, 3, 4, 5), key[:5]):
        m = fmask(f); g = g + m * (.13 + .87 * s - key[5])
    r = np.clip(a * g, 0, 255).astype(np.uint8)
    if len(_H) > 60: _H.clear()
    _H[key] = r; return r
FC = {1: 900, 2: 645, 3: 460, 4: 300, 5: 135}

# ---- 桌面 ----
@cached
def table():
    if has('P33'):
        a = cv2.resize(img('P33')[165:930, 280:1640], (W, H), interpolation=cv2.INTER_LANCZOS4).astype(np.float32)
        lum = cv2.resize(cv2.GaussianBlur(cv2.resize(a.mean(2), (480, 270)), (0, 0), 22), (W, H)); a = np.clip(a / lum[..., None] * np.float32([66, 41, 29]) / np.float32([1.12, 1, .88]), 0, 255).astype(np.uint8)  # 把中間的反光拉平
    else:
        r = np.random.default_rng(7); n = cv2.resize(r.normal(0, 1, (270, 24)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
        n2 = cv2.resize(r.normal(0, 1, (H, 60)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
        v = .23 + n * .02 + n2 * .018; a = np.clip(np.dstack([v * 1.0, v * .62, v * .42]) * 255, 0, 255).astype(np.uint8)
    y, x = np.mgrid[0:H, 0:W]; d = np.sqrt(((x - W / 2) / W) ** 2 + ((y - H * .44) / H) ** 2)
    return np.clip(a * np.clip(1.12 - d * 1.35, .25, 1.1)[..., None], 0, 255).astype(np.uint8)

@cached
def key():
    a = img('P22')[432:642, 915:1022]; h, w = a.shape[:2]
    m = np.full((h, w), cv2.GC_PR_BGD, np.uint8); hsv = cv2.cvtColor(a, cv2.COLOR_RGB2HSV)
    m[hsv[..., 1] > 70] = cv2.GC_PR_FGD; m[hsv[..., 1] < 28] = cv2.GC_BGD
    cv2.grabCut(a[..., ::-1].copy(), m, None, np.zeros((1, 65)), np.zeros((1, 65)), 4, cv2.GC_INIT_WITH_MASK)
    al = ((m == 1) | (m == 3)).astype(np.uint8) * 255
    al = cv2.resize(cv2.GaussianBlur(al, (0, 0), .8), None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC); a = cv2.resize(a, None, fx=2, fy=2, interpolation=cv2.INTER_LANCZOS4)
    im = Image.fromarray(np.dstack([a, al])); return premul(shadow(im, 9, 6, 9, .6, 30))

def crop(n, box, w):
    a = house_on() if n == 'P03' else img(n); x0, y0, x1, y1 = box; c = a[y0:y1, x0:x1]; h = round(w * (y1 - y0) / (x1 - x0))
    return Image.fromarray(cv2.resize(c, (w, h), interpolation=cv2.INTER_AREA if w < x1 - x0 else cv2.INTER_LANCZOS4))
@cached
def photo(n, box, w, border=16, bw=False, seed=2):
    im = crop(n, box, w)
    if bw: im = Image.fromarray(lut(np.array(im), 'bw'))
    return framed(im, border, seed)

BOX = dict(gong=('P14', (770, 0, 1190, 420)), ba=('P04', (1330, 180, 1700, 550)), kai=('P02', (1100, 190, 1480, 570)), girl=('P02', (640, 380, 900, 640)),
           wife=('P02', (880, 270, 1110, 500)), kai35=('P04', (340, 180, 660, 500)), bo=('P15', (820, 160, 1090, 430)), gu=('P16', (750, 110, 1000, 360)),
           er=('P17c', (1190, 70, 1350, 230)), shu=('P17b', (1150, 40, 1310, 200)))
KIDS = [('P17a', 768, 140), ('P17a', 970, 140), ('P17a', 1150, 135), ('P17a', 1290, 165), ('P17a', 1372, 205), ('P17a', 1475, 205), ('P17a', 455, 220), ('P17a', 590, 225),
        ('P17a', 1580, 235), ('P17b', 960, 115), ('P17b', 1475, 160), ('P17b', 655, 215), ('P17b', 757, 170), ('P17c', 570, 205), ('P17c', 700, 180)]
for k in 'abc': PICK['P17' + k] = 'P17' + k
def face(who, w=300, border=16, bw=False):
    n, b = BOX[who]; return photo(n, b, w, border, bw)
def kid(i, w=120):
    n, x, y = KIDS[i]; r = 72; y = max(r, y); return photo(n, (x - r, y - r, x + r, y + r), w, 8)
def house_photo(h=760, bw=False):
    return photo('P03', (640, 0, 1290, 1080), round(h * 650 / 1080), 18, bw)
@cached
def floor_strip(f, w=760, border=0):
    y0, y1 = FY[f]; y0 = max(y0, 48); im = crop('P03', (772, y0, 1132, y1), w)
    if border: return framed(im, border)
    return premul(shadow(im.convert('RGBA'), 10, 6, 9, .55))
@cached
def strip3(px, h=150, part=(0., 1.)):
    """三樓那一層，拉成長條；px 是總寬，part 取其中一段（算錢用，寬度照比例）。"""
    a = house_on()[395:525, 800:1115]; n = max(1, round(px / (h * 315 / 130)));
    t = np.concatenate([a if i % 2 == 0 else a[:, ::-1] for i in range(n)], 1); t = cv2.resize(t, (px, h), interpolation=cv2.INTER_AREA if t.shape[1] > px else cv2.INTER_LANCZOS4)
    x0, x1 = round(part[0] * px), round(part[1] * px); im = Image.fromarray(t[:, x0:x1]).convert('RGBA'); d = ImageDraw.Draw(im)
    d.rectangle((0, 0, im.width - 1, h - 1), outline=(238, 232, 218), width=4); return premul(shadow(im, 9, 5, 8, .5, 30))
@cached
def note(w, h, seed=9, col=(243, 235, 216)): return premul(shadow(paper(w, h, col, seed), 12, 6, 10, .5))
@cached
def solid(w, h, col, a=255): return premul(Image.new('RGBA', (w, h), col + (a,)))
