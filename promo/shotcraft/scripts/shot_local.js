const puppeteer = require('puppeteer-core');
const path = require('path');
const EDGE = 'C://Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const OUT = path.join(__dirname, '..', 'out', 'qa');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const browser = await puppeteer.launch({
    executablePath: EDGE, headless: 'new',
    userDataDir: path.join(OUT, 'tmp-local-' + Date.now()),
    args: ['--hide-scrollbars'],
  });
  const page = await browser.newPage();
  const errs = [];
  page.on('pageerror', (e) => errs.push(e.message));
  await page.setViewport({ width: 1440, height: 1000 });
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
  await sleep(1600);

  await page.evaluate(() => { location.hash = '#/keys'; });
  await sleep(2200);
  await page.screenshot({ path: path.join(OUT, 'keys-groups.png'), fullPage: false });
  const opts = await page.evaluate(() =>
    Array.from(document.querySelectorAll('#keyMode option')).map((o) => o.textContent.trim()));
  console.log('分组选项:', JSON.stringify(opts, null, 1));

  await page.evaluate(() => { location.hash = '#/models'; });
  await sleep(2600);
  await page.screenshot({ path: path.join(OUT, 'models-local.png'), fullPage: false });
  const local = await page.evaluate(() =>
    Array.from(document.querySelectorAll('.mcard, .mc-name')).map((e) => e.innerText.replace(/\n/g, ' '))
      .filter((t) => t.includes('本地')));
  console.log('含「本地」的卡:', JSON.stringify(local.slice(0, 4)));
  console.log('JS 错误:', errs.length ? errs.slice(0, 3) : '无');
  await browser.close();
})();
