#!/usr/bin/env node
// 出片：node render.js specs/sq16.json            （整支：逐格截圖 → mp4，含配音）
//       node render.js specs/sq16.json --sheet    （只出總覽圖，幾秒鐘，用來先檢查版面）
//       node render.js specs/sq16.json --from 16 --to 19   （只重畫第 16～19 秒的格子，再重新編碼）
// 先跑過 python3 tts.py <spec> 才有 out/<id>/narration.json 和 voice.wav。
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), { execFileSync, spawnSync } = require('child_process');
const FPS = 30, HERE = __dirname;
const args = process.argv.slice(2); const specPath = args[0];
const flag = n => args.includes('--' + n); const opt = (n, d) => { const i = args.indexOf('--' + n); return i >= 0 ? args[i + 1] : d; };
const VARIANT = opt('variant', 'ig');   // ig 或 yt：spec 裡寫成 {"ig":…,"yt":…} 的欄位會依這個挑一個
const pick = v => Array.isArray(v) ? v.map(pick) : (v && typeof v === 'object') ? (('ig' in v && 'yt' in v && Object.keys(v).length === 2) ? pick(v[VARIANT]) : Object.fromEntries(Object.entries(v).map(([k, x]) => [k, pick(x)]))) : v;
const rawSpec = JSON.parse(fs.readFileSync(specPath, 'utf8'));
const ACC = JSON.parse(fs.readFileSync(path.join(HERE, '..', '..', 'account.json'), 'utf8'));   // 片尾的帳號名和網站：設定檔沒寫就用這個帳號的
rawSpec.series = rawSpec.series ?? ACC.series ?? ''; rawSpec.look = rawSpec.look || ACC.look || 'paper'; rawSpec.colors = { ...ACC.colors, ...rawSpec.colors };
const fileUrl = require('url').pathToFileURL;
rawSpec.scenes.forEach(s => {
  if (s.image) s.image = fileUrl(path.resolve(path.dirname(specPath), s.image)).href;   // 圖片路徑從 spec 的位置算
  if (s.type === 'cta' && !s.foot && ACC.foot) { s.foot = ACC.foot; s.footAt = s.footAt || [s.from, 0.7]; }
  if (s.type === 'site' && ACC.site_card) Object.entries(ACC.site_card).forEach(([k, v]) => { if (!s[k]) s[k] = v; });
});
const spec = pick(rawSpec);
const out = path.join(HERE, 'out', spec.id); const nar = JSON.parse(fs.readFileSync(path.join(out, 'narration.json'), 'utf8'));
const SUF = VARIANT === 'ig' ? '' : '_' + VARIANT;
const framesDir = path.join(out, 'frames' + SUF); fs.mkdirSync(framesDir, { recursive: true });
const pad = n => String(n).padStart(5, '0');

async function openPage(browser) {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on('pageerror', e => { console.error('PAGE ERROR', e.message); process.exitCode = 1; });
  await page.goto('file://' + path.join(HERE, 'template.html'));
  const info = await page.evaluate(([s, n]) => window.init(s, n), [spec, nar]);
  return { page, info };
}
async function shot(page, t, file) { await page.evaluate(tt => window.renderAt(tt), t); await page.screenshot({ path: file, type: 'jpeg', quality: 93 }); }

(async () => {
  const browser = await chromium.launch();
  const first = await openPage(browser); const total = first.info.total; const nFrames = Math.round(total * FPS);
  if (flag('sheet')) {
    // 總覽圖：第 0 格、每句開頭後 0.1 秒、每句結尾，再加每個視覺事件後 0.5 秒
    const ts = new Set([0]); nar.lines.forEach(l => { ts.add(+(l.start + 0.1).toFixed(2)); ts.add(+(l.end).toFixed(2)); });
    first.info.events.forEach(e => ts.add(+(e + 0.5).toFixed(2))); ts.add(+(total - 0.05).toFixed(2));
    const list = [...ts].filter(t => t < total).sort((a, b) => a - b); const sd = path.join(out, 'stills'); fs.rmSync(sd, { recursive: true, force: true }); fs.mkdirSync(sd, { recursive: true });
    for (let i = 0; i < list.length; i++) await shot(first.page, list[i], path.join(sd, pad(i) + '.jpg'));
    const cols = 8, rows = Math.ceil(list.length / cols);
    execFileSync('ffmpeg', ['-v', 'error', '-y', '-framerate', '1', '-i', path.join(sd, '%05d.jpg'), '-vf', `scale=270:480,tile=${cols}x${rows}`, '-frames:v', '1', '-q:v', '3', path.join(out, 'sheet.jpg')]);
    fs.writeFileSync(path.join(out, 'stills.json'), JSON.stringify(list));
    console.log('sheet times:', list.join(' ')); console.log('events:', first.info.events.join(' '));
    await browser.close(); return;
  }
  let f0 = Math.max(0, Math.floor(parseFloat(opt('from', '0')) * FPS)); const f1 = Math.min(nFrames, Math.ceil(parseFloat(opt('to', String(total))) * FPS));
  // --share <秒>：yt 版只重畫這個秒數之後的格子，前面的格子直接連到 ig 版（兩版只有片尾不同，省一半時間）
  const share = opt('share', null);
  if (share !== null && SUF) { const igDir = path.join(out, 'frames'); const n = Math.min(nFrames, Math.floor(parseFloat(share) * FPS));
    for (let f = 0; f < n; f++) { const dst = path.join(framesDir, pad(f) + '.jpg'); fs.rmSync(dst, { force: true }); fs.linkSync(path.join(igDir, pad(f) + '.jpg'), dst); } }
  const shareF = (share !== null && SUF) ? Math.min(nFrames, Math.floor(parseFloat(share) * FPS)) : 0;
  const jobs = parseInt(opt('jobs', '4')); const pages = [first.page]; for (let i = 1; i < jobs; i++) pages.push((await openPage(browser)).page);
  f0 = Math.max(f0, shareF);
  const t0 = Date.now(); let next = f0;
  await Promise.all(pages.map(async page => { while (true) { const f = next++; if (f >= f1) break; await shot(page, f / FPS, path.join(framesDir, pad(f) + '.jpg')); } }));
  await browser.close();
  console.log(`frames ${f0}-${f1 - 1} of ${nFrames} rendered in ${((Date.now() - t0) / 1000).toFixed(1)}s`);
  for (let f = 0; f < nFrames; f++) if (!fs.existsSync(path.join(framesDir, pad(f) + '.jpg'))) { console.error('缺格', f, '（先不帶 --from/--to 跑一次整支）'); process.exit(1); }
  const mp4 = path.join(out, spec.id + SUF + '.mp4');
  const r = spawnSync('ffmpeg', ['-v', 'error', '-y', '-framerate', String(FPS), '-i', path.join(framesDir, '%05d.jpg'), '-i', path.join(out, 'voice.wav'),
    '-frames:v', String(nFrames), '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
    '-c:a', 'aac', '-b:a', ACC.audio_bitrate || '192k', '-af', 'apad', '-t', (nFrames / FPS).toFixed(3), '-movflags', '+faststart', mp4], { stdio: 'inherit' });
  if (r.status !== 0) process.exit(1);
  console.log('done', mp4, (nFrames / FPS).toFixed(2) + 's');
})();
