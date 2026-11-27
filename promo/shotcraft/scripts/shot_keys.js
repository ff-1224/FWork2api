// 截 API 密钥页，确认「一个地址 + 分组选择」的文案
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
  await page.setViewport({ width: 1500, height: 1150, deviceScaleFactor: 1 });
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
  await sleep(2200);
  await page.evaluate(() => { location.hash = '#/keys'; });
  await sleep(2600);

  await page.screenshot({ path: path.join(OUT, 'keys-group.png'), fullPage: false });

  const info = await page.evaluate(() => ({
    head: (document.querySelector('.page-head p') || {}).innerText || '',
    opts: Array.from(document.querySelectorAll('#keyMode option')).map((o) => o.innerText),
    endpoints: Array.from(document.querySelectorAll('.endpoint')).map((e) => e.innerText.replace(/\n/g, ' ')),
    tags: Array.from(document.querySelectorAll('.keyrow .tag')).slice(0, 8).map((e) => e.innerText),
  }));
  console.log(JSON.stringify(info, null, 1));
  await browser.close();
})();
