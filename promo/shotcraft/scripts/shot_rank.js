const puppeteer = require('puppeteer-core');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const OUT = path.join(__dirname, '..', 'out', 'qa');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const browser = await puppeteer.launch({
    executablePath: EDGE, headless: 'new',
    userDataDir: path.join(OUT, 'tmp-rk-' + Date.now()),
    args: ['--hide-scrollbars', '--force-device-scale-factor=1'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 1000, deviceScaleFactor: 1 });
  await page.goto('http://127.0.0.1:8000/', { waitUntil: 'domcontentloaded', timeout: 60000 });
  await sleep(2200);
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
  await sleep(2000);

  const navText = await page.evaluate(() =>
    Array.from(document.querySelectorAll('#nav .navitem')).map((e) => e.innerText.trim()).filter(Boolean));
  console.log('导航项:', JSON.stringify(navText));

  // 排行榜：三个 tab 各截一张
  for (const b of ['invite', 'spend', 'work']) {
    await page.evaluate((board) => {
      const el = document.querySelector(`[data-board="${board}"]`);
      if (el) el.click();
      else location.hash = '#/rank';
    }, b);
    await sleep(2200);
    await page.screenshot({ path: path.join(OUT, `rank-${b}.png`), fullPage: false });
  }

  // 设置页 + 编辑资料弹窗
  await page.evaluate(() => { location.hash = '#/settings'; });
  await sleep(2200);
  await page.screenshot({ path: path.join(OUT, 'settings.png'), fullPage: false });
  const opened = await page.evaluate(() => {
    const b = document.querySelector('#btnEditProfile');
    if (b) { b.click(); return true; }
    return false;
  });
  console.log('编辑资料按钮:', opened);
  await sleep(900);
  await page.screenshot({ path: path.join(OUT, 'profile-edit.png'), fullPage: false });

  const info = await page.evaluate(() => ({
    rankNav: !!Array.from(document.querySelectorAll('#nav .navitem')).find((e) => e.innerText.includes('排行榜')),
    modal: !!document.querySelector('.modal'),
    emojis: document.querySelectorAll('.pf-emo').length,
    colors: document.querySelectorAll('.pf-color').length,
  }));
  console.log(JSON.stringify(info, null, 1));
  await browser.close();
})();
