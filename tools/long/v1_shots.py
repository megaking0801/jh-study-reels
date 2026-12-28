"""第 1 支分鏡：每一格＝（旁白開頭的字, 畫面函式）。c.t＝這格過了幾秒，c.d＝這格多長，c.at('字')＝旁白唸到那幾個字是第幾秒。"""
from v1_assets import *

# ---- 共用 ----
def apply(ov, cv, c):
    r = ov(cv, c) if ov else None
    return cv if r is None else r
def I(n, a, b=None, grade=None, ov=None, alt=None, hold=0):
    """一張圖加運鏡。alt：圖還沒到時先用的替代。"""
    def f(c):
        nn, aa, bb = (n, a, b or a) if has(n) else alt
        k = ease(min(1, c.t / max(.1, c.d - hold))) * .5 + min(1, c.t / max(.1, c.d - hold)) * .5
        cv = lut(camera(img(nn), tuple(lerp(p, q, k) for p, q in zip(aa, bb))), grade)
        return apply(ov, cv, c)
    return f
def Hs(st, a, b=None, env=1.0, ov=None):
    """五層樓。st(c) 回傳每層亮度。"""
    def f(c):
        k = ease(c.t / c.d) * .5 + min(1, c.t / c.d) * .5; bb = b or a
        cv = camera(house(st(c) if callable(st) else st, env(c) if callable(env) else env), tuple(lerp(p, q, k) for p, q in zip(a, bb)))
        return apply(ov, cv, c)
    return f
def T(fn, push=.035):
    """桌面場景，整體慢慢推近一點。"""
    def f(c):
        cv = table().copy(); fn(cv, c); z = 1 + push * c.t / c.d + max(0, -push)
        return cv2.warpAffine(cv, np.float32([[z, 0, W / 2 * (1 - z)], [0, z, H * .45 * (1 - z)]]), (W, H), flags=cv2.INTER_LINEAR)
    return f
def X(f1, f2, frag, dur=1.0):
    """唸到 frag 時從 f1 溶到 f2。"""
    def f(c):
        k = ramp(c.t, c.at(frag), c.at(frag) + dur)
        return f1(c) if k <= 0 else f2(c) if k >= 1 else mix(f1(c), f2(c), k)
    return f
def pop(cv, c, s, x, y, t0=0, rot=0, sc=1, out=None, d=.28):
    """像放到桌上一樣出現。"""
    if c.t < t0: return
    k = ease((c.t - t0) / d); a = k * (1 - (ramp(c.t, out, out + .35) if out is not None else 0)); paste(cv, s, x, y, sc * (1 + .12 * (1 - k)), rot, a)
def slide(cv, c, s, p0, p1, t0, d=.6, r0=0, r1=0, sc=1, sc1=None, a0=1, a1=1):
    k = ramp(c.t, t0, t0 + d); paste(cv, s, lerp(p0[0], p1[0], k), lerp(p0[1], p1[1], k), lerp(sc, sc if sc1 is None else sc1, k), lerp(r0, r1, k), lerp(a0, a1, k))
def Tg(*a): return [a]
def tags(*L):
    """L: (字, x, y, 出現時機的字或秒, 選項)"""
    def ov(cv, c):
        for t, x, y, w, *o in L:
            o = o[0] if o else {}; kind = o.get('kind', 'tag'); s = tag(t, o.get('size', 64)) if kind == 'tag' else text(t, o.get('size', 110)) if kind == 'text' else small(t) if kind == 'small' else stamp(t, o.get('size', 96))
            pop(cv, c, s, x, y, c.at(w) if isinstance(w, str) else w, o.get('rot', 0))
    return ov
NOTE = dict(kind='small')
def foot(t, w=0): return (t, 960, 890, w, NOTE)

KAI = ('P02', (1290, 480, 1.9)); 
def eyes(a=1.0, b=1.12, grade=None):
    return I('P05', (960, 470, a), (960, 440, b), grade, alt=('P02', (1300, 400, 2.0 * a), (1300, 400, 2.0 * b)))
def husband(z0=1.0, z1=1.12, ov=None, alt=((540, 420, 1.9), (540, 420, 2.1))):
    return I('P07', (1060, 500, z0 + .05), (1130, 440, z1 + .1), None, ov, alt=('P02',) + alt)
def wife(z0=1.0, z1=1.1, grade=None, ov=None):
    return I('P08', (960, 540, z0), (1080, 480, z1), grade, ov, alt=('P02', (960, 440, 1.9 * z0), (980, 430, 1.9 * z1)))
def phone(a, b, ov=None): return I('P09', a, b, None, ov, alt=('P02', (540, 430, 1.8), (560, 430, 2.0)))
def girl(a, b, ov=None): return I('P10', a, b, None, ov, alt=('P02', (800, 520, 1.8), (780, 520, 2.0)))

# ---- 桌面場景 ----
def t_gen(cv, c):
    pop(cv, c, face('gong', 400), 560, 400, 0, -4); pop(cv, c, tag('阿公'), 560, 690, .3, -2)
    t = .25; pop(cv, c, face('kai', 400), 1360, 400, t, 3); pop(cv, c, tag('孫子'), 1360, 690, t + .3, 2)
    pop(cv, c, text('富不過三代，是真的嗎？', 130), 960, 820, .5)
def t_how(cv, c):
    pop(cv, c, key(), 960, 420, 0, -18, 1.35); t = c.at('幾個小孩')
    for i, x in enumerate((430, 960, 1490)):
        if i != 1: pop(cv, c, tag('？', 130), x, 420, t + i * .2, (-6, 0, 7)[i])
    pop(cv, c, tag('一間房子，怎麼分？', 84), 960, 780, t + .5)
def t_who(cv, c):
    pop(cv, c, note(420, 420), 960, 430, 0, -4); pop(cv, c, tag('？', 230, pad=(60, 0)), 960, 430, .3, 3)
    pop(cv, c, tag('有人敗家？', 90), 960, 790, c.at('都是有人'))
def t_which(cv, c):
    for i, w in enumerate(('bo', 'er', 'ba', 'shu', 'gu')): pop(cv, c, face(w, 270), 260 + i * 350, 400, i * .22, (-3, 2, -2, 3, -2)[i])
    pop(cv, c, tag('是誰？', 120), 960, 740, 1.1, -2)
def t_blame(cv, c):
    pop(cv, c, note(420, 420), 960, 430, 0, -4); pop(cv, c, tag('賭掉', 130), 960, 430, .2, 3); pop(cv, c, stamp('就怪他', 150), 1080, 600, c.at('怪他'), -9)
WHY = [('bo', '搬去跟兒子住'), ('gu', '爬不動五樓'), ('shu', '幫兒子付頭期款'), ('er', '五個人太擠')]
def why(cv, c, t0s):
    for i, (w, s) in enumerate(WHY):
        x = 300 + i * 440; pop(cv, c, face(w, 330), x, 390, t0s[i], (-3, 2, -2, 3)[i]); pop(cv, c, tag(s, 46), x, 640, t0s[i] + .15, (2, -1, 1, -2)[i])
def t_why(cv, c): why(cv, c, [i * .55 for i in range(4)]); pop(cv, c, tag('理由都很正常', 76), 960, 800, c.at('理由都'))
def t_not(cv, c): why(cv, c, [-1] * 4); pop(cv, c, stamp('不算敗家', 210), 960, 520, c.at('不算'), -7)
def t_book(cv, c):
    pop(cv, c, note(980, 560, 4), 960, 440, 0, -1.5); paste(cv, text('爸爸的存款', 70, (60, 44, 34), 800, 0), 960, 260, 1, -1.5, ramp(c.t, .1, .4))
    k = 1 - ramp(c.t, .6, max(1.2, c.at('存款用完') + .6)); w = int(780 * k)
    paste(cv, solid(780, 90, (214, 203, 180)), 960, 440, 1, -1.5, ramp(c.t, .1, .4))
    if w > 6: paste(cv, cv2.resize(solid(100, 90, (178, 126, 52)), (w, 90)), 570 + w / 2, 440 + (780 - w) / 2 * .026, 1, -1.5, ramp(c.t, .1, .4))
    pop(cv, c, stamp('用完了', 120), 1180, 600, c.at('用完了'), -8)
def t_home(cv, c):
    pop(cv, c, face('ba', 430), 480, 420, 0, -4); pop(cv, c, tag('護理之家', 70), 1230, 270, .3, 1); pop(cv, c, tag('一個月約 5 萬', 124), 1230, 460, c.at('大概五萬'), -1)
    pop(cv, c, tag('錢都用現在的價錢算', 50), 1230, 660, c.at('為了好算')); pop(cv, c, small('護理之家費用為 2025 年媒體試算，各家差很多'), 960, 890, c.at('大概五萬'))
def t_loan(cv, c):
    pop(cv, c, strip3(620, 250), 430, 400, 0, -2); pop(cv, c, tag('三樓', 60), 430, 600, .2, 1); pop(cv, c, tag('銀行', 90), 1480, 400, c.at('銀行'), 2)
    t = c.at('每個月')
    for i in range(6): 
        if c.t > t + i * .3: slide(cv, c, tag('5 萬', 56), (1400, 420), (760 + i * 26, 690 - i * 9), t + i * .3, .5, 4, -3 + i)
    pop(cv, c, tag('每個月領 5 萬', 70), 1240, 760, t + .2)
def t_debt(cv, c):
    t1 = max(1.4, c.at('連利息')); k = min(1, max(0, c.t / t1)); y = min(8, 1 + int(k * 8)); w = max(8, int(1056 * k))
    paste(cv, note(1200, 210, 5), 960, 470); paste(cv, cv2.resize(solid(100, 130, (176, 38, 32)), (w, 130)), 432 + w / 2, 470)
    paste(cv, tag(f'第 {y} 年', 90), 960, 230); pop(cv, c, tag('欠銀行 500 多萬', 110), 960, 720, c.at('欠了'))
    pop(cv, c, small('480 萬本金＋利息＝約 528 萬（年利率 2.357% 試算）'), 960, 890, c.at('欠了'))
def t_1500(cv, c):
    w = 1500; k = ramp(c.t, 0, .9); s = strip3(w, 190); vis = int(s.shape[1] * k)
    if vis > 4: paste(cv, s[:, :vis].copy(), 960 - s.shape[1] / 2 + vis / 2, 430)
    pop(cv, c, tag('三樓賣 1,500 萬', 100), 960, 690, c.at('賣一千五')); pop(cv, c, small('台北房價，假設'), 960, 890, c.at('賣一千五'))
def cut(cv, c, total, bank, each, lab_b, lab_e, tb, te, foot_t):
    """長條照比例切：先切銀行，再分三段。"""
    px = 1500; b = px * bank / total; e = (px - b) / 3; x0 = 960 - px / 2; g = ramp(c.t, tb, tb + .7); h = ramp(c.t, te, te + .7)
    paste(cv, strip3(px, 190, (0, bank / total)), x0 + b / 2 - 40 * g, 400 - 60 * g, 1, -2 * g, 1 - .45 * g)
    for i in range(3):
        a = (b + e * i) / px; paste(cv, strip3(px, 190, (a, a + e / px)), x0 + b + e * (i + .5) + (i - 1) * 26 * h + 26 * h, 400 + 60 * h, 1, (i - 1) * 1.5 * h)
    pop(cv, c, tag(lab_b, 52), x0 + b / 2 - 40, 210, tb + .3, -2)
    for i in range(3): pop(cv, c, tag(lab_e, 58), x0 + b + e * (i + .5) + (i - 1) * 26 + 26, 640, te + .3 + i * .15, (i - 1) * 2)
    pop(cv, c, small(foot_t), 960, 890, te + .3)
def t_split(cv, c): cut(cv, c, 1500, 528, 324, '還銀行 528 萬', '324 萬', 0, c.at('三個人分'), '(1500−528)÷3＝324 萬。房價是假設，未計稅費')
def t_new(cv, c): 
    pop(cv, c, tag('三樓', 60), 520, 250, 0, -2); pop(cv, c, strip3(560, 230), 520, 440, 0, -2); pop(cv, c, tag('換', 110), 960, 440, c.at('可以換'))
    pop(cv, c, key(), 1390, 420, c.at('一戶新的'), -14, 1.2); pop(cv, c, tag('一戶新的 3,000 萬', 70), 1390, 740, c.at('一戶新的'), 1); pop(cv, c, small('一層換一戶是假設'), 960, 890, c.at('可以換'))
def t_split2(cv, c): cut(cv, c, 3000, 528, 824, '還銀行 528 萬', '800 多萬', 0, c.at('三個人分'), '(3000−528)÷3＝824 萬，假設數字，未計稅費和後來的利息')
def t_cmp(cv, c):
    a, b = 324, 824; s = 1.45; x = 300
    pop(cv, c, strip3(int(a * s), 150), x + a * s / 2, 280, 0); pop(cv, c, tag('原來 300 多萬', 60), x + a * s + 260, 280, .1)
    pop(cv, c, strip3(int(b * s), 150), x + b * s / 2, 520, .4); pop(cv, c, tag('沒賣 800 多萬', 60), x + 210, 670, .5)
    pop(cv, c, tag('差不多多了 500 萬', 84), 1240, 760, c.at('差不多五百'), -2); pop(cv, c, small('假設數字'), 960, 890, 0)
def t_third(cv, c):
    x0 = 210; full = 1500
    paste(cv, note(full + 40, 230, 6, (120, 96, 74)), 960, 380, 1, 0, ramp(c.t, 0, .3)); pop(cv, c, tag('新的一戶 3,000 萬', 62), 1330, 200, .1)
    w = full * 824 / 3000; pop(cv, c, strip3(int(w), 190), x0 + w / 2, 380, .4); pop(cv, c, tag('800 多萬', 60), x0 + w / 2, 590, .5)
    xm = x0 + full / 3; pop(cv, c, solid(8, 270, (200, 30, 26)), xm, 380, c.at('三分之一')); pop(cv, c, tag('三分之一戶 1,000 萬', 60), xm + 330, 700, c.at('三分之一'))
    pop(cv, c, small('(3000−528)÷3＝824 萬，假設數字，未計稅費和後來的利息'), 960, 890, .5)
def t_leave(cv, c):
    pop(cv, c, note(1060, 720, 8), 960, 460, 0); f = [('一', 0), ('三', 2), ('五', 4)]
    for j, d in enumerate('一二三四五六日'): paste(cv, text(d, 46, (70, 52, 40), 800, 0), 530 + j * 143, 180, 1, 0, ramp(c.t, .1, .3))
    for r in range(4):
        for q in range(7): paste(cv, solid(128, 118, (224, 213, 190)), 530 + q * 143, 290 + r * 138, 1, 0, ramp(c.t, .1, .3))
        for j, (_, q) in enumerate(f): pop(cv, c, text('請假', 50, (186, 30, 26), 900, 0), 530 + q * 143, 290 + r * 138, .3 + (r * 3 + j) * .16, -8 + j * 5)
def t_none(cv, c):
    L = [('賭掉', '沒有人賭'), ('被騙', '沒有人被騙'), ('買跑車', '也沒有人買')]
    for i, (s, w) in enumerate(L):
        x = 380 + i * 580; pop(cv, c, tag(s, 130), x, 460, .2 + i * .25, (-4, 2, -2)[i]); pop(cv, c, cross(420, 280), x, 460, c.at(w) + .35)
def t_again(cv, c):
    for i, (w, n) in enumerate((('gong', '阿公'), ('ba', '爸爸'), ('kai', '阿凱'))):
        x = 420 + i * 540; pop(cv, c, face(w, 230), x, 730, i * .25, (-3, 2, -2)[i]); 
        if i == 0:
            for f in range(5): pop(cv, c, floor_strip(5 - f if f else 5, 300), x, 0, 99)
    pop(cv, c, house_photo(470), 420, 310, .2, -1)
    for i in (1, 2): pop(cv, c, note(283, 470, 11 + i, (120, 96, 74)), 420 + i * 540, 310, .5 + i * .2, i); pop(cv, c, tag('再存一棟？', 48), 420 + i * 540, 310, .7 + i * .2, -i)
    pop(cv, c, text('誰有把握？', 130), 960, 520, c.at('誰有把握'))
def spread(cv, c, g, a=1):
    for f in (5, 4, 3, 2, 1):
        i = 5 - f; w = 520; hh = {5: 252, 4: 220, 3: 220, 2: 220, 1: 220}[f]
        paste(cv, sf(f), lerp(960, 330 + (i % 3) * 630 if i < 3 else 645 + (i - 3) * 630, g), lerp(210 + i * 128, 260 if i < 3 else 610, g), lerp(.62, .92, g), lerp(0, (-3, 2, -2, 2, -3)[i], g), a)
@cached
def sf(f):
    y0, y1 = FY[f]; y0 = max(y0, 48); return framed(crop('P03', (772, y0, 1132, min(y1, y0 + 215)), 560), 10, 20 + f)
def t_where(cv, c): spread(cv, c, ramp(c.t, c.at('大部分'), c.at('大部分') + 1.0)); pop(cv, c, stamp('分掉的', 200), 960, 440, c.at('分掉的'), -6)
def t_most(cv, c): spread(cv, c, 1)
def t_five(cv, c):
    for i in range(5):
        x = 260 + i * 350; pop(cv, c, sf(5 - i), x, 330, i * .18, (-2, 2, -1, 2, -2)[i], .58); t = c.at('就是五戶'); slide(cv, c, key(), (x, 330), (x, 600), t + i * .1, .5, 0, -8 + i * 4, .2, .72, 0 if c.t < t + i * .1 else 1, 1)
    pop(cv, c, tag('五戶', 100), 960, 830, c.at('五戶') + .5); 
def t_15(cv, c):
    P = ['bo', 'er', 'ba', 'shu', 'gu']; t = c.at('每個小孩又生')
    for i, p in enumerate(P):
        x = 260 + i * 350; pop(cv, c, face(p, 190, 10), x, 230, .1 + i * .15, (-2, 2, -1, 2, -2)[i])
        for j in range(3): pop(cv, c, kid(i * 3 + j, 118), x + (j - 1) * 112, 500 + (j % 2) * 26, t + i * .22 + j * .07, (j - 1) * 5)
    pop(cv, c, tag('孫子 15 個', 100), 960, 760, c.at('十五個'))
def keys2(cv, c, x1, x2, y, s=1.0, a=1): paste(cv, key(), x1, y, s, -12, a); paste(cv, key(), x2, y, s, 12, a)
def t_two(cv, c):
    pop(cv, c, tag('先生家', 60), 330, 220, .2, -2); pop(cv, c, tag('太太家', 60), 1590, 220, .2, 2); t = c.at('兩邊各'); k = ramp(c.t, t, t + 1.2)
    keys2(cv, c, lerp(330, 820, k), lerp(1590, 1100, k), 470, 1.15); pop(cv, c, tag('兩把鑰匙', 90), 960, 770, c.at('兩把鑰匙'))
    pop(cv, c, small('假設兩邊各分到一間'), 960, 890, 0)
def t_3to2(cv, c):
    t = c.at('生兩個'); k = ramp(c.t, t, t + .6); xs = [lerp(480, 640, k), lerp(960, 1280, k), 1440]
    for i in range(3): paste(cv, note(230, 230, 30 + i), xs[i], 640, 1, (-3, 2, 4)[i], ramp(c.t, i * .15, i * .15 + .25) * (1 - k if i == 2 else 1)); paste(cv, text(f'小孩', 60, (60, 44, 34), 800, 0), xs[i], 640, 1, 0, ramp(c.t, i * .15, i * .15 + .25) * (1 - k if i == 2 else 1))
    keys2(cv, c, xs[0], xs[1], 330, .95); 
    if k < .5: pop(cv, c, tag('？', 120), 1440, 330, .5, 6)
    pop(cv, c, tag('三個：不夠分', 76), 960, 850, .5, out=t); pop(cv, c, tag('兩個：一人一把', 76), 960, 850, t + .4)
def t_girl(cv, c):
    pop(cv, c, face('girl', 330), 960, 590, 0, -2); k = ramp(c.t, .3, 1.3); keys2(cv, c, lerp(420, 850, k), lerp(1500, 1070, k), lerp(280, 270, k), .85)
def t_rule(cv, c):
    pop(cv, c, tag('都沒多賺，也沒花掉', 100), 960, 400, .2, -1, out=c.at('關鍵就是') - .35); pop(cv, c, tag('那要看幾個小孩', 80), 960, 600, 1.4, 1, out=c.at('關鍵就是') - .35)
    for y, s, n, w in ((210, '三個以上', '越分越薄', '超過兩個'), (460, '剛好兩個', '一人一把', '關鍵就是'), (710, '不到兩個', '越疊越厚', '不到兩個')):
        t = c.at(w); pop(cv, c, tag(s, 66), 420, y, t); pop(cv, c, tag(n, 66), 1500, y, t + .7)
        if s == '三個以上':
            for i in range(3): pop(cv, c, strip3(400, 34, (0, 1)), 960, y - 60 + i * 60, t + .3 + i * .12)
        elif s == '剛好兩個': pop(cv, c, key(), 880, y, t + .2, 80, .5); pop(cv, c, key(), 1060, y, t + .3, 80, .5)
        else: pop(cv, c, strip3(400, 110), 960, y - 50, t + .3); pop(cv, c, strip3(400, 110), 960, y + 50, t + .55)
    pop(cv, c, small('前提：大家都沒多賺，也沒花掉'), 960, 890, 0)
def t_sixth(cv, c):
    full = 1200; paste(cv, note(full + 30, 270, 6, (120, 96, 74)), 960, 470, 1, 0, ramp(c.t, 0, .3)); pop(cv, c, tag('一間', 60), 960, 260, .1)
    k = ramp(c.t, .2, 1.3); w = full / 3; x0 = 960 - full / 2
    paste(cv, strip3(int(w), 230), lerp(-200, x0 + w / 2, k), 470); paste(cv, strip3(int(w), 230), lerp(2120, x0 + w * 1.5, k), 470)
    pop(cv, c, tag('阿凱家 1/3', 52), x0 + w / 2, 680, 1.2, -2); pop(cv, c, tag('太太家 1/3', 52), x0 + w * 1.5, 680, 1.3, 2); pop(cv, c, tag('還差 1/3', 60), x0 + w * 2.5, 470, c.at('還是不到'), 3)
def t_tfr7(cv, c):
    pop(cv, c, photo('P02', (420, 230, 1100, 640), 960, 18), 960, 390, 0, -1); r = max(.12, (c.d - 1.4) / 8)
    for i in range(7): pop(cv, c, tag('小孩', 62), (250, 1670, 330, 1590, 240, 1680, 340)[i], (180, 210, 330, 360, 480, 510, 630)[i], .3 + i * r, (-8, 5, -3, 7, -5, 4, 9)[i])
    pop(cv, c, tag('民國 40 年，平均 7.04 個', 76), 960, 800, c.at('生七個')); pop(cv, c, small('內政部，總生育率'), 960, 890, c.at('生七個'))
def t_tfr(cv, c):
    D = [('民國 40 年', 7.04), ('65 年', 3.09), ('73 年', 2.06), ('113 年', .89)]
    for i, (y, v) in enumerate(D):
        x = 380 + i * 390; h = int(v * 70); k = ramp(c.t, i * .3, i * .3 + .5); hh = max(4, int(h * k)); s = strip_col(h); 
        if k > 0: paste(cv, s[-hh:].copy(), x, 720 - hh / 2); pop(cv, c, tag(f'{v}', 62), x, 720 - h - 55, i * .3 + .4); pop(cv, c, tag(y, 48), x, 780, i * .3)
    pop(cv, c, tag('你們家幾個？', 70), 1100, 250, c.at('你們家'), -3); pop(cv, c, small('內政部，總生育率（平均一個媽媽生幾個）'), 960, 890, 0)
@cached
def strip_col(h):
    a = house_on()[395:745, 805:900]; a = cv2.resize(np.concatenate([a, a], 0), (190, max(h, int(190 * 700 / 95))), interpolation=cv2.INTER_LANCZOS4)[:h]; return premul(Image.fromarray(a).convert('RGBA'))
def t_flip(cv, c):
    t = c.at('方向'); k = ramp(c.t, t, t + 1.0); 
    for i in range(3): paste(cv, note(190, 190, 40 + i), 500 + i * 460, 650, 1, 0, ramp(c.t, .1, .4) * (1 - k)); paste(cv, strip3(300, 60), 500 + i * 460, 480, 1, 0, ramp(c.t, .1, .4) * (1 - k)); paste(cv, text('小孩', 54, (60, 44, 34), 800, 0), 500 + i * 460, 650, 1, 0, ramp(c.t, .1, .4) * (1 - k))
    if k > 0: paste(cv, face('girl', 330), 960, 590, 1, -2, k); keys2(cv, c, lerp(420, 850, k), lerp(1500, 1070, k), 270, .85, k)
    pop(cv, c, tag('以前：越分越薄', 64), 960, 260, .1, out=t); pop(cv, c, tag('現在：全部給一個人', 76), 960, 850, t + .5)
def t_alone(cv, c):
    pop(cv, c, face('girl', 330), 960, 560, 0, -2); t = c.at('照顧爸媽'); a = 1 - ramp(c.t, t, t + .8); keys2(cv, c, 850, 1070, 250, .85, a * ramp(c.t, .1, .4))
    pop(cv, c, tag('照顧爸媽：只有一個人', 72), 960, 830, t + .5)
GEN = (('gong', '阿公'), ('ba', '爸爸'), ('kai', '阿凱'))
def gens(cv, c, t0=0, y=370):
    for i, (w, n) in enumerate(GEN): x = 400 + i * 560; pop(cv, c, face(w, 360), x, y, t0 + i * .4, (-3, 2, -2)[i]); pop(cv, c, tag(n, 60), x, y + 250, t0 + i * .4 + .15)
def t_3gen(cv, c): gens(cv, c); pop(cv, c, tag('剛好三代', 84), 960, 810, c.at('剛好三代'))
def t_thin(cv, c):
    for i, (w, n) in enumerate(GEN): paste(cv, face(w, 230), 400 + i * 560, 710, 1, (-3, 2, -2)[i])
    pop(cv, c, house_photo(440), 400, 320, .2, -1); pop(cv, c, strip3(330, 130), 960, 480, c.at('不用等')); pop(cv, c, strip3(330, 130, (0, 1 / 3)), 1520, 480, c.at('分著'))
    pop(cv, c, tag('一棟', 52), 620, 200, .4); pop(cv, c, tag('一層', 52), 960, 350, c.at('不用等') + .2); pop(cv, c, tag('三分之一層', 52), 1520, 350, c.at('分著') + .2)

# ---- 特別的影像 ----
def f_photo(c):
    """遮陽板 → 推進照片 → 變彩色"""
    return camera(visor(), (1060, 690, lerp(1.25, 2.6, ease(c.t / c.d))))
@cached
def visor(sharp=True):
    a = img('P06').copy(); ph = lut(np.array(crop('P03', (640, 0, 1290, 1080), 650)), 'bw')
    q = np.float32([[857, 305], [1159, 332], [1145, 708], [833, 690]]); s = np.float32([[0, 0], [650, 0], [650, 1080], [0, 1080]])
    s = np.float32([[0, 180], [650, 180], [650, 900], [0, 900]]); M = cv2.getPerspectiveTransform(s, q)
    p = cv2.warpPerspective(ph, M, (1920, 1080)); m = cv2.GaussianBlur(cv2.fillConvexPoly(np.zeros((1080, 1920), np.float32), q.astype(np.int32), 1), (0, 0), 1.2)[..., None]
    base = a.astype(np.float32); g = base.mean(2, keepdims=True); tex = g / cv2.GaussianBlur(g, (0, 0), 25)[..., None]  # 保留相紙的刮痕
    return np.clip(base * (1 - m) + p * m * tex * .82, 0, 255).astype(np.uint8)
def f_color(c):
    k = ramp(c.t, .5, 2.4); y = lerp(860, 430, ease(c.t / c.d)); h = house({}); src = mix(lut(h, 'bw'), h, k); return camera(src, (970, y, 1.7))
def f_demolish(c):
    a = Hs({}, (970, 540, 1.0), (970, 540, 1.06))(c); a = mix(a, lut(a, 'bw'), ramp(c.t, .2, 1.4)); k = ramp(c.t, c.at('拆掉'), c.at('拆掉') + 1.2)
    return mix(a, camera(img('P01'), (960, 600, 1.0)), k)
def f_door(cv, c):
    k = ramp(c.t, .2, .8); m = np.full((H, W), 1 - .62 * k, np.float32); cam = lerp(1.2, 1.9, ease(c.t / c.d)); 
    q = [(965 + (x - 965) * cam, 540 + (y - 800) * cam) for x, y in ((765, 695), (1175, 920))]; cv2.rectangle(m, tuple(int(v) for v in q[0]), tuple(int(v) for v in q[1]), 1.0, -1)
    out = np.clip(cv * cv2.GaussianBlur(m, (0, 0), 8)[..., None], 0, 255).astype(np.uint8); cv2.rectangle(out, tuple(int(v) for v in q[0]), tuple(int(v) for v in q[1]), (255, 205, 60), max(1, int(7 * k))); return out
def table_dim(st):
    """三張圓桌一張一張暗。st: (遠, 中, 近) 亮度"""
    B = [(1000, 300, 620, 250), (980, 500, 620, 190), (1000, 860, 1100, 260)]
    m = np.full((1080, 1920), .22, np.float32)
    for (x, y, w, h), s in zip(B, st):
        e = np.zeros((1080, 1920), np.float32); cv2.ellipse(e, (x, y), (w, h), 0, 0, 360, 1, -1); m = np.maximum(m, cv2.GaussianBlur(e, (0, 0), 60) * s)
    return np.clip(img('P17').astype(np.float32) * m[..., None], 0, 255).astype(np.uint8)
def f_tables(sts, a, b):
    def f(c):
        s = sts(c); k = c.t / c.d; q = tuple(round(v * 12) / 12 for v in s); key = ('td', q)
        if key not in CACHE: CACHE[key] = table_dim(q)
        return camera(CACHE[key], tuple(lerp(p, r, k) for p, r in zip(a, b)))
    return f
def f_ending(c):
    """跟縮圖同一個畫面 → 舊樓淡掉"""
    k = ramp(c.t, c.at('差不多就是'), c.at('差不多就是') + 1.6); cam = (720, 560, lerp(1.32, 1.36, c.t / c.d)); a = camera(clip('J3x', c.t, min(1, 5.0 / (c.at('差不多就是') + 1.6))), cam)
    return a if k <= 0 else mix(a, camera(img('P32'), cam), k)
MIR = np.array([(155, 470), (165, 380), (200, 310), (270, 250), (400, 215), (600, 190), (800, 178), (1000, 175), (1200, 180), (1400, 190), (1550, 202), (1650, 230), (1720, 290), (1760, 370),
                (1775, 450), (1760, 540), (1720, 590), (1600, 605), (1400, 625), (1100, 645), (850, 648), (600, 638), (400, 628), (250, 610), (190, 570), (160, 520)], np.int32)
@cached
def mirror():
    m = cv2.GaussianBlur(cv2.fillPoly(np.zeros((H, W), np.float32), [MIR], 1), (0, 0), 2)[..., None]; a = lut(lut(img('P05'), 'night'), 'dim').astype(np.float32); return a * (1 - m), m
def f_leave(c):
    """開走了：後照鏡裡的大門慢慢變小，前面「空車」燈亮"""
    k = lerp(1000, 1880, ease(c.t / c.d)) / 1640; a, m = mirror()  # 只取大門上半部，避開停在門口的那台車
    s = cv2.warpAffine(img('P25')[:655, ::-1].copy(), np.float32([[1 / k, 0, 965 - 980 / k], [0, 1 / k, 650 - 655 / k]]), (W, H)); cv = np.clip(a + s * m * .9, 0, 255).astype(np.uint8)
    k = ramp(c.t, .8, 1.0) * (1 if c.t > 1.2 or int(c.t * 20) % 2 else .4); paste(cv, vacant(), 960, 850, 1, 0, k)
    return cv if c.t < c.d - .8 else np.clip(cv * (1 - ramp(c.t, c.d - .8, c.d)), 0, 255).astype(np.uint8)
@cached
def vacant():
    im = Image.new('RGBA', (460, 220), (0, 0, 0, 0)); g = Image.new('RGBA', im.size, (0, 0, 0, 0)); d = ImageDraw.Draw(g); d.text((230, 110), '空車', font=font(120, 900), fill=(255, 40, 30, 255), anchor='mm')
    im.alpha_composite(g.filter(ImageFilter.GaussianBlur(16))); im.alpha_composite(g); return premul(im)
def f_end(c):
    cv = np.zeros((H, W, 3), np.uint8); cv[:] = (14, 13, 15); pop(cv, c, text('下一支', 60, (225, 215, 195), 700, 0), 960, 170, .2); pop(cv, c, text('有錢靠努力，還是靠運氣？', 100, (255, 214, 30), 900, 0), 960, 270, .4); return cv

L3 = lambda c: {1: 0, 2: 0, 4: 0, 5: 0}
def off(*done, now=None, frag=None):
    def f(c):
        s = {k: 0 for k in done}
        if now: s[now] = 1 - ramp(c.t, c.at(frag), c.at(frag) + .35)
        return s
    return f
def rise(frag=None, step=.32, start=None):
    def f(c):
        t0 = c.at(frag) if frag else (start or .2); return {k: ramp(c.t, t0 + (k - 1) * step, t0 + (k - 1) * step + .3) for k in range(1, 6)}
    return f
def persons(cv, c):
    t = c.at('一個人一層')
    for i in range(5): pop(cv, c, tag('一人', 50), 1500, 800 - i * 150, t + i * .16, (-3, 2, -2, 3, -1)[i])
    pop(cv, c, tag('五個小孩，一人一層', 66), 430, 480, c.at('五個小孩'))
def third_cut(cv, c, frag):
    t = c.at(frag); 
    for i in range(3): pop(cv, c, tag('1/3', 64) if i else tag('阿凱 1/3', 64), 640 + i * 320, 760, t + i * .12, (i - 1) * 3)

SHOTS = [
('傍晚塞車', I('P01', (930, 960, 2.4), (980, 940, 2.2))),
('一棟三十層', I('P01', (960, 640, 1.25), (960, 400, 1.12))),
('司機阿凱指著', I('P02', (1560, 420, 2.1), (1610, 400, 2.25))),
('這裡以前，全都', lambda c: camera(clip('P02', 1.0 + c.t, min(1, 4.0 / (c.d + 1))), (lerp(985, 1010, c.t / c.d), 530, lerp(1.03, 1.08, c.t / c.d)))),
('後座是一對', I('P02', (780, 420, 1.85), (800, 420, 1.9))),
('帶著女兒', I('P02', (760, 560, 2.8), (760, 550, 2.95))),
('先生愣了', husband()),
('阿凱說：「你猜', I('P02', (1290, 420, 2.3), (1290, 415, 2.45))),
('阿公蓋房子', I('P14', (980, 260, 1.7), (980, 280, 1.85))),
('孫子開計程車', I('P02', (1420, 640, 1.9), (1440, 660, 2.0))),
('富不過三代，是真的嗎？先講', T(t_gen)),
('先講清楚', I('P02', (1300, 440, 1.75), (1300, 420, 1.9), ov=tags(('阿凱是虛構人物', 500, 820, '是我編的', dict(size=64))))),
('可是一間房子', T(t_how)),
('這種事，你們家', I('P22', (960, 540, 1.35), (960, 540, 1.15))),
('講到這種事', I('P17', (960, 330, 1.75), (1060, 330, 1.85))),
('都是有人敗家', T(t_who)),
('那到底是誰', T(t_which)),
('阿凱車上的遮陽板', f_photo),
('照片裡有一棟', f_color),
('門口那個穿', Hs({}, (930, 900, 1.9), (930, 900, 2.5))),
('那句話，他每次', I('P02', (1200, 480, 1.4), (1040, 500, 1.15))),
('現在這棟大樓，是一整排', f_demolish),
('他們家的，只有', I('P01', (965, 800, 1.2), (965, 800, 1.9), ov=f_door)),
('那五層樓，是阿公賣', I('P14', (870, 830, 1.9), (960, 540, 1.04))),
('為什麼要蓋五層', Hs(rise('五層'), (960, 700, 1.25), (960, 420, 1.12), .55, ov=persons)),
('這個阿公很會想', I('P14', (900, 450, 1.3), (980, 260, 1.8))),
('也沒拿錢去亂', Hs({}, (970, 540, 1.35), (970, 540, 1.05))),
('那這五層樓，是怎麼', Hs({}, (970, 540, 1.05), (970, 540, 1.0), lambda c: 1 - .6 * ramp(c.t, .2, c.d))),
('先生猜得很直接', husband(1.05, 1.2, ov=lambda cv, c: (pop(cv, c, tag('賭掉的？', 90), 420, 260, c.at('賭掉的'), 3), pop(cv, c, cross(420, 190), 420, 260, c.at('不是')))[0], alt=((560, 420, 1.7), (600, 420, 1.85)))),
('第一個賣的是大伯', Hs({}, (970, 640, 1.2), (970, 890, 2.0), ov=tags(('一樓：大伯', 430, 420, '大伯')))),
('五金行沒人要接', I('P15', (500, 480, 1.6), (900, 420, 1.45))),
('兒子在台中', Hs(off(now=1, frag='他就賣了'), (970, 890, 1.9), (970, 850, 1.7), ov=tags(('兒子在台中，搬過去住', 1530, 700, .2, dict(size=52))))),
('再來是五樓', Hs(off(1), (970, 780, 1.7), (970, 230, 1.7), ov=tags(('五樓：姑姑', 430, 420, '姑姑')))),
('有一次她買菜', I('P16', (880, 260, 1.9), (940, 480, 1.05), ov=tags(('二十分鐘', 1560, 760, '二十分鐘', dict(size=80))))),
('隔年，她也賣了', Hs(off(1, now=5, frag='賣了'), (970, 200, 1.9), (970, 220, 1.75))),
('四樓的叔叔', Hs(off(1, 5, now=4, frag='賣掉'), (970, 260, 1.8), (970, 330, 1.8), ov=tags(('四樓：叔叔', 380, 340, 0), ('兒子結婚，付頭期款', 1540, 700, '賣掉', dict(size=52))))),
('二樓的二伯', Hs(off(1, 5, 4, now=2, frag='搬去'), (970, 560, 1.75), (970, 640, 1.75), ov=tags(('二樓：二伯', 380, 340, 0), ('五個人，換間大的', 1540, 700, '搬去', dict(size=52))))),
('你去問每一個人', T(t_why)),
('賣房子是為了', T(t_not)),
('只是每賣一層', f_tables(lambda c: (1 - ramp(c.t, c.at('就少一家'), c.at('就少一家') + .6), 1, 1), (960, 480, 1.0), (980, 520, 1.08))),
('後來兩張', f_tables(lambda c: (0, 1 - ramp(c.t, c.at('最後剩'), c.at('最後剩') + .5), 1), (980, 520, 1.08), (1000, 760, 1.35))),
('還沒賣的，只有', Hs(L3, (970, 540, 1.0), (970, 520, 1.15), .4, ov=tags(('三樓：爸爸', 430, 480, '阿凱他爸爸')))),
('所以要是真的有人敗家', Hs(L3, (970, 500, 1.2), (956, 455, 2.6), .4)),
('太太問得比較', wife()),
('前面綠燈了', lambda c: camera(img('P01'), (lerp(960, 930, ramp(c.t, .3, 1.6)), 860, lerp(1.7, 1.85, ramp(c.t, .3, 1.6))))),
('阿凱過了一下', eyes(1.0, 1.15)),
('那年他三十出頭', I('P04', (500, 330, 1.9), (1540, 600, 1.7))),
('媽媽走得早', I('P04', (960, 560, 1.35), (960, 540, 1.02))),
('一開始用爸爸自己', T(t_book)),
('爸爸還是要有人', I('P04', (1560, 640, 1.8), (1560, 520, 1.6), ov=tags(('24 小時', 520, 470, '二十四小時', dict(size=130))))),
('送護理之家', T(t_home)),
('三個人就坐在', I('P04', (980, 760, 1.9), (780, 400, 1.5))),
('算到最後', I('P04', (780, 420, 1.35), (800, 420, 1.4))),
('是爸爸先開口', I('P04', (1500, 440, 1.5), (1530, 380, 1.9))),
('如果你也坐在', I('P04', (960, 640, 1.0), (960, 700, 1.15), 'dim', ov=tags(('你會說不要嗎？', 960, 470, '你會說', dict(kind='text', size=150))))),
('爸爸拿三樓跟銀行', T(t_loan)),
('這樣過了八年', T(t_debt)),
('爸爸走了以後', I('P18', (1330, 700, 1.7), (1100, 600, 1.1))),
('假設在台北', T(t_1500)),
('還完銀行', T(t_split)),
('那就只剩一個人', I('P05', (960, 420, 1.9), (960, 410, 2.15))),
('大哥，那你分到', husband(1.0, 1.15, alt=((520, 420, 1.8), (560, 410, 2.0)))),
('阿凱以前在貿易', I('P19', (600, 300, 1.8), (600, 340, 1.7))),
('爸爸中風以後', I('P19', (760, 420, 1.45), (960, 540, 1.0), ov=tags(('一個禮拜 3 次', 480, 780, '復健三次', dict(size=76))))),
('他一直請假', T(t_leave)),
('後來他乾脆', I('P20', (1300, 420, 1.5), (900, 560, 1.15))),
('時間可以自己排', I('P20', (820, 500, 1.3), (900, 640, 1.7))),
('本來想說', X(I('P04', (500, 340, 1.8), (500, 340, 1.9)), I('P02', (1290, 420, 1.9), (1200, 470, 1.4)), '結果一開', 1.2)),
('那三百多萬', I('P21', (1400, 260, 1.5), (960, 700, 1.15))),
('剩下的房貸', I('P21', (1100, 360, 1.3), (1235, 180, 2.1))),
('阿凱不窮', I('P02', (1290, 420, 1.9), (1290, 440, 1.7))),
('只是跟那棟', I('P01', (945, 980, 2.0), (960, 560, 1.0))),
('好，全部查完了', T(t_none)),
('要是真的有人賭掉', T(t_blame)),
('可是都沒有人做錯', Hs({1: 0, 2: 0, 3: 0, 4: 0, 5: 0}, (970, 540, 1.2), (970, 540, 1.0), .4)),
('你可能會說', I('P02', (560, 410, 2.0), (560, 410, 2.1))),
('可是那五層樓，是阿公存', I('P14', (900, 780, 1.6), (960, 380, 1.5))),
('要每一代都再', T(t_again)),
('那五層樓到底', T(t_where)),
('可是分得最兇', T(t_most, .06)),
('是阿公那一次', I('P14', (960, 420, 1.1), (960, 360, 1.3), ov=tags(('五個小孩，一人一層', 480, 780, '五個小孩')))),
('那天沒有人生病', Hs(rise(start=.1), (960, 760, 1.4), (960, 440, 1.1), .6)),
('可是對阿凱他們家', Hs(lambda c: {k: 1 - ramp(c.t, c.at('一棟樓'), c.at('一棟樓') + .8) for k in (1, 2, 4, 5)}, (960, 540, 1.1), (956, 460, 2.0), lambda c: 1 - .6 * ramp(c.t, 0, 2), ov=tags(('一棟 → 一層', 960, 800, '已經變成', dict(size=100))))),
('先生聽完', I('P02', (600, 430, 1.9), (580, 430, 2.0))),
('這句話，阿凱自己', I('P02', (1300, 410, 2.1), (1300, 400, 2.25))),
('因為三樓賣掉', X(Hs(L3, (956, 460, 1.6), (970, 540, 1.0), .6), I('P01', (960, 760, 1.1), (960, 420, 1.1)), '後來變成', 1.2)),
('先生拿出手機', phone((1300, 640, 1.6), (1200, 800, 2.1))),
('一戶三千萬耶', I('P01', (960, 640, 1.2), (960, 380, 1.2), ov=tags(('一戶 3,000 萬', 960, 420, 0, dict(kind='text', size=170)), foot('台北新大樓，假設')))),
('三樓還在的話', T(t_new)),
('扣掉銀行的', T(t_split2)),
('比原來多了', T(t_cmp)),
('只是那時候銀行', I('P04', (1000, 560, 1.2), (960, 740, 1.8), ov=tags(('500 多萬', 480, 330, '五百多萬', dict(size=100))))),
('阿凱苦笑', I('P02', (1300, 410, 1.9), (1300, 410, 2.05))),
('先生看了一下窗外', phone((1330, 620, 1.75), (1380, 330, 1.75))),
('八百多萬，連', T(t_third)),
('先生不死心', I('P04', (1500, 440, 1.6), (1530, 380, 1.95))),
('阿凱說：「那也是三個人', X(I('P18', (1250, 660, 1.4), (1250, 660, 1.45)), Hs(L3, (960, 560, 1.5), (956, 480, 1.75), .5, ov=lambda cv, c: third_cut(cv, c, '一個人，三分')), '分一戶', .9)),
('先生又問：「那五層樓', Hs(rise(start=.2, step=.4), (970, 560, 1.3), (970, 540, 1.0), .7)),
('假設一層換一戶', T(t_five)),
('先生眼睛都亮了', husband(1.0, 1.25, alt=((540, 420, 1.7), (550, 410, 2.1)))),
('阿凱笑了一下', X(I('P02', (1300, 420, 1.8), (1300, 420, 1.9)), I('P17', (820, 480, 1.15), (1080, 520, 1.15)), '你沒看過', 1.0)),
('阿公有五個小孩', T(t_15)),
('桌上，五把鑰匙', I('P22', (960, 540, 1.7), (960, 540, 1.25), ov=tags(('一個人，三分之一戶', 960, 830, '一樣是', dict(size=76))))),
('樓變高了', I('P01', (960, 780, 1.25), (960, 360, 1.25), ov=tags(('鑰匙還是 5 把', 960, 800, '鑰匙沒有', dict(size=84))))),
('變多的，是坐', I('P22', (960, 540, 1.3), (960, 540, 1.0))),
('先生說：「所以富', girl((900, 540, 1.0), (1000, 540, 1.08))),
('太太想到一件事', wife(1.0, 1.12)),
('對，算到現在', I('P02', (1120, 480, 1.45), (1160, 470, 1.55))),
('假設有一對夫妻', T(t_two)),
('生三個小孩', T(t_3to2)),
('太太看了女兒', girl((1100, 500, 1.4), (850, 560, 1.4))),
('那兩把，以後', T(t_girl)),
('所以如果大家都', T(t_rule)),
('阿凱說，他太太家', I('P05', (1240, 660, 1.6), (1100, 640, 1.5))),
('兩邊各拿三分', T(t_sixth)),
('後座的太太說', wife(1.2, 1.3)),
('阿公那個年代，平均', T(t_tfr7)),
('現在，平均連', girl((900, 560, 1.3), (960, 540, 1.0), ov=tags(('民國 113 年，平均 0.89 個', 960, 790, '平均連', dict(size=76)), foot('內政部，總生育率')))),
('你這一輩', T(t_tfr)),
('所以老人家說', I('P17', (980, 260, 1.7), (1000, 620, 1.2))),
('可是到了現在的小孩', T(t_flip)),
('阿凱說：「那妹妹', I('P12', (800, 560, 1.0), (1050, 540, 1.12))),
('太太沒有笑', wife(1.05, 1.18, 'cold')),
('他們這一趟', I('P12', (1100, 520, 1.2), (1180, 480, 1.6))),
('阿凱他爸爸生病', I('P04', (560, 420, 1.6), (1150, 430, 1.6))),
('太太那張桌子', I('P18', (960, 540, 1.0), (900, 600, 1.15), 'dim')),
('所以會不會越來越', I('P22', (960, 540, 1.5), (960, 540, 1.3), 'dim')),
('房子，沒有人跟你分', T(t_alone, -.05)),
('所以，富不過三代，是真的嗎？', I('P13', (960, 540, 1.0), (960, 420, 1.2))),
('在阿公那個年代，很', Hs(rise(start=.3), (960, 700, 1.25), (960, 460, 1.1), .6, ov=tags(('五個人分', 1500, 420, '五個人分')))),
('三個人再分一次', Hs(L3, (960, 520, 1.3), (956, 470, 1.8), .5, ov=lambda cv, c: (tags(('一棟 → 一層', 960, 250, '一棟樓變', dict(size=76)))(cv, c), third_cut(cv, c, '一層變三'))[0])),
('從阿公到阿凱', T(t_3gen)),
('只要沒有人再賺', T(t_thin)),
('到了現在的小孩，就', girl((820, 560, 1.4), (800, 560, 1.6))),
('下次再聽到', I('P02', (1000, 480, 1.35), (960, 540, 1.0))),
('說不定，根本', lambda c: camera(visor(), (985, 520, lerp(1.6, 1.8, c.t / c.d)))),
('那天晚上，阿凱又', I('P13', (960, 560, 1.0), (960, 520, 1.1))),
('報的地址', I('P01', (960, 800, 1.3), (960, 380, 1.3), 'night')),
('客人問：「大哥', eyes(1.0, 1.05, 'night')),
('阿凱說：「知道', I('P05', (960, 420, 1.8), (960, 410, 2.1), 'night')),
('那一路上', I('P13', (960, 430, 1.35), (960, 430, 1.4))),
('車子停在大門口', I('P25', (960, 540, 1.0), (960, 560, 1.3), alt=('P32', (1210, 700, 1.5), (1210, 760, 1.9)))),
('阿凱沒有馬上走', f_ending),
('警衛走過來', I('P32', (1100, 560, 1.0), (1100, 560, 1.0))),
('「先生，這裡不能停', I('P32', (1650, 720, 1.9), (1650, 720, 1.9))),
('阿凱說：「好，馬上', I('P32', (820, 560, 1.9), (820, 560, 1.92))),
('@leave', f_leave),
('@end', f_end),
]
