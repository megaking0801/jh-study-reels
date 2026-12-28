"""旁白＋配樂＋畫面合成一支。用法：python3 mix.py 設定.json 畫面.mp4 出片.mp4
設定：{"voice": [[開始秒, 音檔], …], "music": [[開始秒, 結束秒, 音檔, 從音檔第幾秒起, 音量], …], "silence": [[開始秒, 結束秒], …]}
音量是配樂響度比旁白低幾 dB（例 20）；silence 那幾段配樂淡掉，留白給重要的一句。"""
import sys, json, re, subprocess

VOICE, OUT = -16, -14          # LUFS：旁白先拉到 -16，成片 -14


def run(cmd): return subprocess.run(cmd, check=True, capture_output=True, text=True).stderr


def lufs(path, *pre):
    s = run(['ffmpeg', '-hide_banner', '-nostats', *pre, '-i', path, '-af', 'ebur128', '-f', 'null', '-'])
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', s)[-1])


def graph(cfg, T):
    """回傳 (輸入參數, filter_complex)。旁白每句放到自己的時間；配樂照旁白的響度壓低，講話時再多讓一點。"""
    ins, f = [], []
    for i, (t, p) in enumerate(cfg['voice']):
        ins += ['-i', p]; f.append(f'[{i}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={int(t * 1000)}:all=1[v{i}]')
    n = len(cfg['voice'])
    f.append(''.join(f'[v{i}]' for i in range(n)) + f'amix={n}:normalize=0:duration=longest,volume={cfg["gain"]:.2f}dB,apad=whole_dur={T},atrim=0:{T}[voice]')
    M = cfg.get('music', [])
    if not M: return ins, ';'.join(f + ['[voice]anull[mix]'])
    for k, (a, b, p, ss, low) in enumerate(M):
        ins += ['-stream_loop', '-1', '-ss', str(ss), '-i', p]; d = b - a; vol = VOICE - low - lufs(p)
        f.append(f'[{n + k}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{d},asetpts=PTS-STARTPTS,volume={vol:.2f}dB,afade=t=in:d=1.2,afade=t=out:st={max(0, d - 2.5)}:d=2.5,adelay={int(a * 1000)}:all=1[m{k}]')
    quiet = ''.join(f",volume='1-min(1,max(0,min((t-{a})/.8+1,({b}-t)/.8+1)))':eval=frame" for a, b in cfg.get('silence', []))
    f.append(''.join(f'[m{k}]' for k in range(len(M))) + f'amix={len(M)}:normalize=0:duration=longest{quiet},apad=whole_dur={T},atrim=0:{T}[music]')
    f.append('[voice]asplit[v][key];[music][key]sidechaincompress=threshold=0.03:ratio=3:attack=30:release=600[duck];[v][duck]amix=2:normalize=0[mix]')
    return ins, ';'.join(f)


if __name__ == '__main__':
    cfg, video, out = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
    T = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', video]))
    # 旁白整段一起拉到 -16，不一句一句拉：小聲講的句子要保持小聲
    cfg['gain'] = 0; ins, f = graph({**cfg, 'music': []}, T)
    run(['ffmpeg', '-y', *ins, '-filter_complex', f, '-map', '[mix]', out + '.v.wav']); cfg['gain'] = VOICE - lufs(out + '.v.wav')
    ins, f = graph(cfg, T); run(['ffmpeg', '-y', *ins, '-filter_complex', f, '-map', '[mix]', out + '.wav'])
    g = OUT - lufs(out + '.wav')
    run(['ffmpeg', '-y', '-i', video, '-i', out + '.wav', '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-af', f'volume={g:.2f}dB,alimiter=limit=0.84:level=0', '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-movflags', '+faststart', out])
    subprocess.run(['rm', out + '.v.wav', out + '.wav']); print('done', round(T, 1), 's, LUFS', lufs(out))
