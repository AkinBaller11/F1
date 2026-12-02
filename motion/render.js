// Renders motion/edit.html frame by frame and pipes the frames to ffmpeg.
//   node motion/render.js out.mp4 [audio.wav]      full video
//   node motion/render.js --stills dir t1 t2 ...   single frames as JPEG (for checking)
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const fs = require('fs'), path = require('path');
const FPS = 30;
(async () => {
  const args = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  page.on('pageerror', e => console.error('page error:', e.message));
  await page.goto('file://' + path.join(__dirname, 'edit.html'));
  await page.evaluate(() => window.ready);
  const grab = async (t) => Buffer.from((await page.evaluate((t) => { render(t); return document.getElementById('cv').toDataURL('image/jpeg', 0.93).split(',')[1]; }, t)), 'base64');
  if (args[0] === '--stills') {
    fs.mkdirSync(args[1], { recursive: true });
    for (const t of args.slice(2)) fs.writeFileSync(path.join(args[1], `t${(+t).toFixed(2)}.jpg`), await grab(+t));
  } else {
    const out = args[0], audio = args[1];
    const dur = await page.evaluate(() => window.DURATION), n = Math.round(dur * FPS);
    const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
      ...(audio ? ['-i', audio] : []), '-c:v', 'libx264', '-preset', 'slow', '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
      ...(audio ? ['-c:a', 'aac', '-b:a', '256k', '-shortest'] : []), out], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let i = 0; i < n; i++) {
      const buf = await grab(i / FPS);
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
      if (i % 60 === 0) console.log(`frame ${i}/${n}`);
    }
    ff.stdin.end(); await new Promise(r => ff.on('close', r));
  }
  await browser.close();
})();
