// Renders motion/3d/edit3d.html frame by frame (three.js served from the local npm package) and pipes to ffmpeg.
//   THREE_DIR=<three package dir> node render3d.js out.mp4 [audio.wav] [from] [to]
//   THREE_DIR=<three package dir> node render3d.js --stills dir t1 t2 ...
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs'), path = require('path');
const serve = require('./serve.js');
const FPS = 30;
(async () => {
  const args = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  page.on('pageerror', e => console.error('page error:', e.message));
  page.on('console', m => { if (m.type() === 'error' || m.type() === 'warning') console.error('console:', m.text().slice(0, 300)); });
  await serve(page);
  await page.goto('http://edit.local/motion/3d/edit3d.html');
  await page.waitForFunction(() => window.ready === true, null, { timeout: 600000, polling: 500 });
  const grab = async (t) => Buffer.from((await page.evaluate((t) => { render(t); return document.getElementById('cv').toDataURL('image/jpeg', 0.94).split(',')[1]; }, t)), 'base64');
  if (args[0] === '--stills') {
    fs.mkdirSync(args[1], { recursive: true });
    for (const t of args.slice(2)) fs.writeFileSync(path.join(args[1], `t${(+t).toFixed(2).padStart(5, '0')}.jpg`), await grab(+t));
  } else {
    const [out, audio] = args;
    const dur = await page.evaluate(() => window.DURATION), n = Math.round(dur * FPS);
    const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
      ...(audio ? ['-i', audio] : []), '-c:v', 'libx264', '-preset', 'slow', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
      ...(audio ? ['-c:a', 'aac', '-b:a', '256k', '-shortest'] : []), out], { stdio: ['pipe', 'inherit', 'inherit'] });
    const t0 = Date.now();
    for (let i = 0; i < n; i++) {
      const buf = await grab(i / FPS);
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if (i % 30 === 0) console.log(`frame ${i}/${n}  ${((Date.now() - t0) / 1000).toFixed(0)}s`);
    }
    ff.stdin.end(); await new Promise(r => ff.on('close', r));
  }
  await browser.close();
})();
