// 截 Work 页面（登录后），看状态胶囊与统计栏
const puppeteer = require('puppeteer-core');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const OUT = path.join(__dirname, '..', 'out', 'qa');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const browser = await puppeteer.launch({
    executablePath: EDGE, headless: 'new',
    args: ['--hide-scrollbars', '--force-device-scale-factor=1'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1600, height: 1200, deviceScaleFactor: 1 });
  await page.goto('http://127.0.0.1:8000/', { waitUntil: 'networkidle2', timeout: 60000 });
  await sleep(900);
  await page.click('#lEmail', { clickCount: 3 });
  await page.type('#lEmail', 'admin', { delay: 20 });
  await page.click('#lPass', { clickCount: 3 });
  await page.type('#lPass', 'admin', { delay: 20 });
  await Promise.all([
    page.waitForSelector('#app:not(.hidden)', { timeout: 30000 }),
    page.click('#loginForm button[type=submit]'),
  ]);
  await sleep(2500);
  await page.evaluate(() => { location.hash = '#/work'; });
  await sleep(3200);
  await page.screenshot({ path: path.join(OUT, 'work-status.png'), fullPage: false });
  const stats = await page.evaluate(() =>
    Array.from(document.querySelectorAll('.work-stat')).map((e) => e.innerText.replace(/\n/g, ' ')));
  const chips = await page.evaluate(() =>
    Array.from(document.querySelectorAll('.acct .tag')).slice(0, 12).map((e) => e.className + '|' + e.innerText));
  console.log('stats', JSON.stringify(stats));
  console.log('chips', JSON.stringify(chips.slice(0, 12)));
  await browser.close();
})();
