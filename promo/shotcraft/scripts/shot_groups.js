const puppeteer = require('puppeteer-core');
const path = require('path');
const EDGE = 'C://Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const OUT = path.join(__dirname, '..', 'out', 'qa');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const browser = await puppeteer.launch({
    executablePath: EDGE, headless: 'new',
    userDataDir: path.join(OUT, 'tmp-g-' + Date.now()),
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

  await page.evaluate(() => { location.hash = '#/models'; });
  await sleep(2400);
  await page.evaluate(() => {
    const s = document.querySelector('#modelGroupPick');
    s.value = 'local_unlimited';
    s.dispatchEvent(new Event('change'));
  });
  await sleep(2400);
  await page.screenshot({ path: path.join(OUT, 'models-by-group.png'), fullPage: false });
  const info = await page.evaluate(() => ({
    cards: document.querySelectorAll('.mcard').length,
    group: (document.querySelector('#modelGroupPick') || {}).value,
  }));
  console.log('本地分组模型数:', JSON.stringify(info));

  await page.evaluate(() => { location.hash = '#/admin'; });
  await sleep(2000);
  await page.evaluate(() => {
    const b = Array.from(document.querySelectorAll('#adminTabs button')).find((x) => x.textContent.trim() === '分组');
    if (b) b.click();
  });
  await sleep(1600);
  await page.evaluate(() => {
    const b = document.querySelector('[data-edit-group="local_unlimited"]');
    if (b) b.click();
  });
  await sleep(900);
  await page.screenshot({ path: path.join(OUT, 'group-modal.png'), fullPage: false });
  console.log('JS 错误:', errs.length ? errs.slice(0, 3) : '无');
  await browser.close();
})();
