const puppeteer = require('puppeteer-core');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const OUT = path.join(__dirname, '..', 'out', 'qa');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const browser = await puppeteer.launch({
    executablePath: EDGE, headless: 'new',
    userDataDir: path.join(OUT, 'tmp-inv-' + Date.now()),
    args: ['--hide-scrollbars', '--force-device-scale-factor=1'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 980, deviceScaleFactor: 1 });
  await page.goto('http://127.0.0.1:8000/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await sleep(2600);
  await page.evaluate(async () => {
    const r = await fetch('/api/auth/login', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email: 'admin', password: 'admin' }),
    });
    const d = await r.json();
    if (d.token) localStorage.setItem('wb_token', d.token);
  });
  await page.reload({ waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForSelector('#app:not(.hidden)', { timeout: 30000 });
  await sleep(2200);
  await page.evaluate(() => { location.hash = '#/channels'; });
  await sleep(2600);
  await page.screenshot({ path: path.join(OUT, 'channels.png'), fullPage: false });
  const info = await page.evaluate(() => ({
    code: (document.querySelector('.invite-code') || {}).innerText,
    link: Array.from(document.querySelectorAll('.endpoint')).map((e) => e.innerText.replace(/\n/g, ' ')),
    nav: Array.from(document.querySelectorAll('#nav .nav-item, #nav a')).map((e) => e.innerText).filter(Boolean).slice(0, 14),
  }));
  console.log(JSON.stringify(info, null, 1));
  await browser.close();
})();
