"""旁白＋現場聲＋音樂＋畫面合成一支。用法：python3 mix.py 設定.py 畫面.mp4 出片.mp4
設定檔要有 VOICE = [(開始秒, 音檔)]，CUES = [dict(t=開始秒, d=幾秒, src=音檔, ss=從第幾秒取, db=要多大聲, …)]。
db：環境聲、音樂是那一段的平均音量；peak=True 的單發音效是最大那一下。lp／hp 濾掉高／低頻（車裡悶悶的聲音用 lp），fi／fo 淡入淡出秒數，
duck=True 講話時自動再小聲一點。旁白不壓縮、不硬推（推太多會破）：整體音量由旁白的峰值決定（剛好到 PEAK），環境聲裡突然很尖的那幾下收在 CAP 以內。"""
import runpy, subprocess, sys
import numpy as np

SR, PEAK, CAP, DUCK = 48000, -2.0, -11.0, 5.0
amp = lambda db: 10 ** (db / 20)


def load(path, ss=0, d=None, lp=None, hp=None):
    af = ','.join(x for x in (lp and f'lowpass={lp},lowpass={lp}', hp and f'highpass={hp}') if x) or 'anull'
    cut = ['-t', str(d)] if d else []
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-stream_loop', '-1' if d else '0', '-ss', str(ss), *cut, '-i', path, '-af', af, '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def put(bus, x, t):
    i = int(t * SR); n = min(len(x), len(bus) - i)
    if n > 0: bus[i:i + n] += x[:n]


def cue(c):
    x = load(c['src'], c.get('ss', 0), c['d'], c.get('lp'), c.get('hp'))
    lvl = np.abs(x).max() if c.get('peak') else np.sqrt((x ** 2).mean())
    x *= amp(c['db']) / max(lvl, 1e-6); n = len(x)
    if not c.get('peak'): x = amp(CAP) * np.tanh(x / amp(CAP))
    for key, side in (('fi', slice(None)), ('fo', slice(None, None, -1))):
        k = min(n, int(c.get(key, .02) * SR)); x[side][:k] *= (np.sin(np.linspace(0, np.pi / 2, k)) ** 2)[:, None].astype(np.float32)
    return x


def ducker(voice):
    """旁白有聲音時 1、沒聲音時 0，慢慢來回（進 0.12 秒、退 0.5 秒）。"""
    h = SR // 100; e = np.abs(voice[:len(voice) // h * h, 0]).reshape(-1, h).max(1) > amp(-38); g, y = np.zeros(len(e)), 0.0
    for i, on in enumerate(e): y += (on - y) * (.08 if on else .02); g[i] = y
    return np.interp(np.arange(len(voice)) / h, np.arange(len(g)), g).astype(np.float32)[:, None]


def mix(voice, cues, T):
    n = int(T * SR); v, bg, duck = (np.zeros((n, 2), np.float32) for _ in range(3))
    for t, p in voice: put(v, load(p), t)
    for c in cues: put(duck if c.get('duck', True) else bg, cue(c), c['t'])
    out = v + bg + duck * amp(-DUCK * ducker(v))
    return out * (amp(PEAK) / np.abs(v).max()), v


if __name__ == '__main__':
    cfg, video, out = runpy.run_path(sys.argv[1]), sys.argv[2], sys.argv[3]
    T = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video]))
    x, _ = mix(cfg['VOICE'], cfg['CUES'], T)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', video, '-f', 'f32le', '-ar', str(SR), '-ac', '2', '-i', '-', '-af', f'alimiter=limit={amp(PEAK):.3f}:attack=5:release=80:level=0:latency=1', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', out], input=x.astype(np.float32).tobytes(), check=True)
    print('done', round(T, 1))
