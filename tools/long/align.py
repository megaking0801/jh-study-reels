"""照配音長度排畫面和字幕。旁白檔怎麼切都可以（一句一檔、台詞另外一檔），只靠文字對。
fit(SLIDES, 每句, after, before) → 時間表 A：A.voice 給 mix.py 用，A.S('字') / A.E('字') 查某幾個字幾秒開始、幾秒講完，A.T 是總長。
每句 = [dict(文字, 秒數, 檔)]；after = {某句結尾的字: 講完多留幾秒}，before = {某句開頭的字: 開口前先留幾秒}。SLIDES 會直接被改好。"""
import re, subprocess
import numpy as np

norm = lambda x: re.sub(r'[^\u4e00-\u9fffA-Za-z0-9]', '', x)


def pauses(path, floor=-32, least=.1):
    """音檔中間停頓的 (開始, 結束)，頭尾不算。"""
    x = np.abs(np.frombuffer(subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', path, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'], capture_output=True, check=True).stdout, np.float32))
    e = np.convolve(x[:len(x) // 160 * 160].reshape(-1, 160).max(1), np.ones(3) / 3, 'same'); q = np.r_[0, (e < e.max() * 10 ** (floor / 20)).astype(int), 0]; d = np.diff(q)
    return [(a / 100, b / 100) for a, b in zip(np.where(d == 1)[0], np.where(d == -1)[0]) if b - a >= least * 100 and a > 5 and b < len(e) - 5]


def snap(stops, total, path, d):
    """標點（前面有幾個字）對到音檔裡真的停頓：每一段的講話速度越平均越好，漏掉長停頓要扣分。回傳 [(幾個字, 停頓開始, 停頓結束)]。"""
    P = pauses(path); u = (d - sum(b - a for a, b in P)) / total
    N = [(0, 0, 0.0, 0.0)] + [(i + 1, j + 1, a, b) for i in range(len(stops)) for j, (a, b) in enumerate(P)] + [(len(stops) + 1, len(P) + 1, d, d)]
    n = lambda i: 0 if i == 0 else total if i > len(stops) else stops[i - 1]; best = {0: (0.0, None)}
    for y in range(1, len(N)):
        i, j, a, _ = N[y]; c = []
        for x in best:
            i0, j0, _, b0 = N[x]
            if i0 < i and j0 < j:
                want = (n(i) - n(i0)) * u; c.append((best[x][0] + (a - b0 - want) ** 2 / (want * .12) + .35 * (i - i0 - 1) + 3 * sum(q - p for p, q in P[j0:j - 1]), x))
        if c: best[y] = min(c)
    out, y = [], best[len(N) - 1][1]
    while y: out.append((n(N[y][0]), N[y][2], N[y][3])); y = best[y][1]
    return out[::-1]


class Align:
    def __init__(self, items, after, before, gap=.35):
        self.text = ''.join(norm(r['文字']) for r in items); self.pos, self.voice, self.items = [], [], []; t = p = 0
        ends = {self.find(k)[1]: v for k, v in after.items()}; heads = {self.find(k)[0]: v for k, v in before.items()}; self.heads = heads
        for r in items:
            raw = r['文字']; n = len(norm(raw)); t += heads.pop(p, 0) if p in heads else 0
            # 先照字數估（標點算 1.5 個字），再把標點對到音檔裡真的停頓
            w, acc, stops = [], 0, []
            for i, c in enumerate(raw):
                if norm(c): w.append(acc); acc += 1
                elif c in '，。？！：；':
                    if norm(raw[i:]): stops.append((len(w), acc + .75))
                    acc += 1.5
            tail = acc - (1.5 if raw.rstrip('」')[-1:] in '，。？！：；' else 0); d = r['秒數']
            xs, ys = [0], [0]
            for q, a, b in ((dict(stops)[k] * d / tail, a, b) for k, a, b in (snap([k for k, _ in stops], n, r['檔'], d) if r.get('檔') and stops else [])): xs += [q - .75 * d / tail, q + .75 * d / tail]; ys += [a, b]
            self.pos += [t + float(v) for v in np.interp([x * d / tail + 1e-6 for x in w], xs + [d], ys + [d])]; self.items.append((p, p + n, t, t + d)); self.voice.append((t, r['檔'])) if r.get('檔') else None
            p += n; t += d + ends.pop(p, gap)
        assert not ends and not heads, ('停頓不在檔案的頭尾，要先把音檔拆開', [self.text[max(0, k - 10):k] for k in ends], [self.text[k:k + 10] for k in heads])
        self.T = t

    def find(self, k):
        k = norm(k); assert self.text.count(k) == 1, (k, self.text.count(k)); i = self.text.index(k); return i, i + len(k)

    def end(self, q):
        """第 q 個字之前講完的時間：剛好是一個檔的結尾就用檔尾。"""
        return next((b for a0, b0, a, b in self.items if b0 == q), None) or self.pos[q]

    def S(self, k): return self.pos[self.find(k)[0]]
    def E(self, k): return self.end(self.find(k)[1])


def fit(slides, items, after={}, before={}):
    lead = {norm(k): v for k, v in before.items()}; A = Align(items, after, before); p, rows = 0, []; cuts = {a0 for a0, *_ in A.items}
    for s in slides:
        caps, first = [], []
        for x in s['lines']:
            first.append(p); cur, n0 = '', p
            for c in x:  # 換人講話的地方，字幕也換一條；「他說：」這種四個字以內的就跟台詞放一起，不要一閃而過
                if norm(c) and p in cuts and len(norm(cur)) > 4:
                    keep = re.search(r'「*$', cur).start(); caps.append((n0, p, cur[:keep])); cur, n0 = cur[keep:], p
                cur += c; p += len(norm(c))
            caps.append((n0, p, cur))
        q = caps[0][0]; assert A.text[q:p] == norm(''.join(c for *_, c in caps)), (A.text[q:p], caps)
        rows.append((s, caps, first, A.pos[q] - (next((v for k, v in lead.items() if A.text.startswith(k, q)), 0))))
    assert p == len(A.text), ('配音比畫面多', A.text[p:])
    A.t0 = [r[3] for r in rows]; A.t0[0] = 0
    for i, (s, caps, first, _) in enumerate(rows):
        t0, t1 = A.t0[i], A.t0[i + 1] if i + 1 < len(rows) else A.T; lines, durs, t = [], [], t0
        for a, b, x in caps:
            sa, sb = A.pos[a], min(A.end(b), t1)
            if sa - t > .01: lines.append(''); durs.append(sa - t)
            lines.append(x); durs.append(sb - sa); t = sb
        if t1 - t > .01: lines.append(''); durs.append(t1 - t)
        s['marks'] = [(m[0], m[1], m[2] if len(m) > 2 else A.pos[first[m[0]]] - t0 + (.3 if m[0] else .8)) for m in s.get('marks', [])]
        s.update(lines=lines, durs=durs, hold=0)
    return A
