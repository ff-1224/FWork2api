// 验证：登录页示例文案、侧边栏切换/退出按钮、切换账号后的最近账号
const puppeteer = require('puppeteer-core');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const OUT = path.join(__dirname, '..', 'out', 'qa');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const browser = await puppeteer.launch({
    executablePath: EDGE, headless: 'new',
    userDataDir: path.join(OUT, 'tmp-acc-' + Date.now()),
    args: ['--hide-scrollbars', '--force-device-scale-factor=1'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1440, height: 980, deviceScaleFactor: 1 });
  await page.goto('http://127.0.0.1:8000/', { waitUntil: 'networkidle2', timeout: 60000 });
  await page.evaluate(() => localStorage.clear());
  await page.reload({ waitUntil: 'networkidle2' });
  await sleep(800);

  const ph = await page.evaluate(() => (document.querySelector('#lEmail') || {}).placeholder);
  console.log('登录框 placeholder:', JSON.stringify(ph));
  await page.screenshot({ path: path.join(OUT, 'auth-login.png') });

  // 登录
  await page.click('#lEmail', { clickCount: 3 });
  await page.type('#lEmail', 'admin', { delay: 15 });
  await page.click('#lPass', { clickCount: 3 });
  await page.type('#lPass', 'admin', { delay: 15 });
  await Promise.all([
    page.waitForSelector('#app:not(.hidden)', { timeout: 30000 }),
    page.click('#loginForm button[type=submit]'),
  ]);
  await sleep(2000);

  const btns = await page.evaluate(() => ({
    sw: !!document.querySelector('#btnSwitch'),
    lo: !!document.querySelector('#btnLogout'),
    swHTML: (document.querySelector('#btnSwitch') || {}).innerHTML?.slice(0, 40),
    loHTML: (document.querySelector('#btnLogout') || {}).innerHTML?.slice(0, 40),
    swTitle: (document.querySelector('#btnSwitch') || {}).title,
    loTitle: (document.querySelector('#btnLogout') || {}).title,
  }));
  console.log('侧边栏按钮:', JSON.stringify(btns));
  await page.screenshot({ path: path.join(OUT, 'sb-buttons.png') });

  // 点切换账号
  await page.click('#btnSwitch');
  await sleep(1200);
  const after = await page.evaluate(() => ({
    onAuth: !document.querySelector('#auth').classList.contains('hidden'),
    email: (document.querySelector('#lEmail') || {}).value,
    chips: Array.from(document.querySelectorAll('.recent-chip')).map((e) => e.innerText),
    hint: (document.querySelector('#lRecent') || {}).innerText,
  }));
  console.log('切换后:', JSON.stringify(after));
  await page.screenshot({ path: path.join(OUT, 'auth-switched.png') });

  await browser.close();
})();
