// Serves the repo under http://edit.local/ and the CDN copy of three.js from the local npm package.
const fs = require('fs'), path = require('path');
const ROOT = path.resolve(__dirname, '../..');
const THREE_DIR = process.env.THREE_DIR;
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.jpg': 'image/jpeg', '.png': 'image/png', '.mp4': 'video/mp4', '.webm': 'video/webm', '.wav': 'audio/wav' };
module.exports = async function serve(page) {
  await page.route('**/*', (route) => {
    const u = new URL(route.request().url());
    let file = null;
    const m = u.href.match(/cdn\.jsdelivr\.net\/npm\/three@[^/]+\/(.*)$/);
    if (m) file = path.join(THREE_DIR, m[1]);
    else if (u.hostname === 'edit.local') file = path.join(ROOT, decodeURIComponent(u.pathname));
    if (!file || !fs.existsSync(file)) return route.abort();
    route.fulfill({ body: fs.readFileSync(file), contentType: TYPES[path.extname(file)] || 'application/octet-stream' });
  });
};
