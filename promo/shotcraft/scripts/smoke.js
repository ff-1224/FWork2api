const puppeteer = require('puppeteer-core');
const path = require('path');
const EDGE = 'C://Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const OUT = path.join(__dirname, '..', 'out', 'qa');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const browser = await puppeteer.launch({
    executablePath: EDGE, headless: 'new',
    userDataDir: path.join(OUT, 'tmp-smoke-' + Date.now()),
    args: ['--hide-scrollbars'],
  });
  const page = await browser.newPage();
  const errs = [];
  page.on('pageerror', (e) => errs.push('pageerror: ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error') errs.push('console: ' + m.text().slice(0, 160)); });
  await page.setViewport({ width: 1440, height: 960 });
  await page.goto('http://127.0.0.1:8000/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await sleep(2000);
  await page.evaluate(async () => {
    const r = await fetch('/api/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'admin', password: 'admin' }) });
    const d = await r.json();
    if (d.token) localStorage.setItem('wb_token', d.token);
  });
  await page.reload({ waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForSelector('#app:not(.hidden)', { timeout: 30000 });
  await sleep(1500);

  for (const p of ['dashboard', 'models', 'keys', 'logs', 'channels', 'gifts', 'invite', 'rank', 'recharge', 'settings', 'work', 'admin']) {
    await page.evaluate((pg) => { location.hash = '#/' + pg; }, p);
    await sleep(1500);
    const st = await page.evaluate(() => ({
      crumb: (document.querySelector('#crumb') || {}).innerText,
      empty: !!document.querySelector('.empty b'),
      err: (document.querySelector('#view .empty b') || {}).innerText,
      len: (document.querySelector('#view') || {}).innerHTML.length,
    }));
    console.log(`${p.padEnd(10)} crumb=${(st.crumb || '-').padEnd(6)} len=${st.len}${st.empty ? ' empty=' + st.err : ''}`);
  }
  console.log('JS 错误:', errs.length ? errs.slice(0, 6) : '无');
  await browser.close();
})();
