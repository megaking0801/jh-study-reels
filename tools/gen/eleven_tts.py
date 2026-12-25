#!/usr/bin/env python3
"""正式配音：用 ElevenLabs（Tiffy、eleven_v4）把 spec 的旁白一句一個檔產生出來，放進 out/<id>/audio/。
用法：python3 eleven_tts.py specs/107_sq16.json [specs/…]        （已經有、而且文字沒變的句子會跳過，不重複花額度）
      python3 eleven_tts.py specs/107_sq16.json --only L4,L7b    （只重錄這幾句）
      python3 eleven_tts.py --check                              （只查能不能連線，不花字數）
接著跑：python3 tts.py specs/107_sq16.json --reuse

金鑰：雲端環境的 Network secrets 設好 api.elevenlabs.io 之後，代理會自己把金鑰加在請求上，程式看不到也不用管。
在別的電腦上跑時，才把金鑰放進環境變數 ELEVENLABS_API_KEY。金鑰不要寫進檔案，也不要印出來。"""
import sys, os, json, hashlib, subprocess, time, urllib.request, urllib.error
HERE = os.path.dirname(os.path.abspath(__file__))
API = 'https://api.elevenlabs.io/v1'
VOICE, MODEL, STABILITY, TEMPO = '1AKkSX7KMPHIWuz76m0n', 'eleven_v4', 0.5, 1.2

def call(path, body=None):
    h = {'Content-Type': 'application/json'}
    if os.environ.get('ELEVENLABS_API_KEY'): h['xi-api-key'] = os.environ['ELEVENLABS_API_KEY']
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None, headers=h)
    for k in range(4):
        try: return urllib.request.urlopen(req, timeout=90).read()
        except urllib.error.HTTPError as e:
            msg = e.read().decode('utf8', 'replace')[:300]
            if e.code in (429, 500, 502, 503) and k < 3: time.sleep(3 * 2 ** k); continue
            sys.exit(f'ElevenLabs 回 HTTP {e.code}：{msg}')
        except urllib.error.URLError as e: sys.exit(f'連不上 api.elevenlabs.io：{e.reason}')

def main():
    args = sys.argv[1:]
    if '--check' in args:
        v = json.loads(call('/voices/' + VOICE)); print('連線正常，聲音：', v.get('name')); return
    only = None
    if '--only' in args: i = args.index('--only'); only = set(args[i + 1].split(',')); del args[i:i + 2]
    used = 0
    for sp in args:
        spec = json.load(open(sp)); ad = os.path.join(HERE, 'out', spec['id'], 'audio'); os.makedirs(ad, exist_ok=True)
        mf = os.path.join(ad, 'eleven.json'); done = json.load(open(mf)) if os.path.exists(mf) else {}
        for n in spec['narration']:
            if n.get('silent') or (only and n['id'] not in only): continue
            key = hashlib.sha1(f"{VOICE}|{MODEL}|{STABILITY}|{TEMPO}|{n['tts']}".encode()).hexdigest()
            wav = os.path.join(ad, n['id'] + '.wav')
            if not only and done.get(n['id']) == key and os.path.exists(wav): continue
            mp3 = os.path.join(ad, n['id'] + '.src.mp3')
            with open(mp3, 'wb') as f:
                f.write(call(f'/text-to-speech/{VOICE}?output_format=mp3_44100_128', {'text': n['tts'], 'model_id': MODEL, 'voice_settings': {'stability': STABILITY}}))
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', mp3, '-af', f'atempo={TEMPO}', '-ar', '44100', '-ac', '1', wav], check=True)
            done[n['id']] = key; json.dump(done, open(mf, 'w')); used += len(n['tts'])
        print(spec['id'], '配音完成')
    print('這次送出', used, '字')
main()
