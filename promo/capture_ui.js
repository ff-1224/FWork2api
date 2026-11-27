// 抓整页截图（真实 UI），供 ui.html 做平滑滚动动画
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer-core');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const SITE = 'http://127.0.0.1:8000';
const OUT = path.join(__dirname, 'build', 'ui');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await puppeteer.launch({
    executablePath: EDGE, headless: 'new',
    args: ['--window-size=1920,1080', '--force-device-scale-factor=1', '--hide-scrollbars'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: 1 });
  await page.goto(SITE, { waitUntil: 'networkidle2', timeout: 60000 });
  await sleep(1000);
  await page.click('#lEmail', { clickCount: 3 });
  await page.type('#lEmail', 'admin', { delay: 30 });
  await page.click('#lPass', { clickCount: 3 });
  await page.type('#lPass', 'admin', { delay: 30 });
  await Promise.all([
    page.waitForSelector('#app:not(.hidden)', { timeout: 30000 }),
    page.click('#loginForm button[type=submit]'),
  ]);
  await sleep(2600);

  const shots = [
    ['dash', '#/dashboard'],
    ['models', '#/models'],
    ['work', '#/work'],
    ['gifts', '#/gifts'],
  ];
  for (const [name, hash] of shots) {
    await page.evaluate((h) => { location.hash = h; }, hash);
    await sleep(2400);
    const f = path.join(OUT, `${name}.png`);
    await page.screenshot({ path: f, fullPage: true });
    const size = await page.evaluate(() => ({ h: document.body.scrollHeight, w: innerWidth }));
    console.log(name, 'full-page', size.w + 'x' + size.h, '->', path.basename(f));
  }
  await browser.close();
})();
