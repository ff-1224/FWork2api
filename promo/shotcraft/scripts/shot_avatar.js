const puppeteer = require('puppeteer-core');
const path = require('path');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const OUT = path.join(__dirname, '..', 'out', 'qa');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const browser = await puppeteer.launch({
    executablePath: EDGE, headless: 'new',
    userDataDir: path.join(OUT, 'tmp-av-' + Date.now()),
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
  await sleep(1800);

  // 用弹窗真实设置一次资料
  await page.evaluate(() => { location.hash = '#/settings'; });
  await sleep(2000);
  await page.evaluate(() => document.querySelector('#btnEditProfile').click());
  await sleep(700);
  await page.type('#pfNick', '蛋壳老王');
  await page.evaluate(() => {
    document.querySelector('[data-emo="🐣"]').click();
    document.querySelector('[data-color="#f5a524"]').click();
  });
  await sleep(400);
  await page.screenshot({ path: path.join(OUT, 'profile-filled.png'), fullPage: false });
  await page.evaluate(() => {
    const btns = Array.from(document.querySelectorAll('.mfoot .btn'));
    const save = btns.find((b) => b.innerText.trim() === '保存');
    if (save) save.click();
  });
  await sleep(2600);
  await page.screenshot({ path: path.join(OUT, 'settings-after.png'), fullPage: false });

  const state = await page.evaluate(() => ({
    sbName: (document.querySelector('#sbEmail') || {}).innerText,
    sbAvatar: (document.querySelector('#sbAvatar') || {}).textContent,
    avatarColor: (document.querySelector('#sbAvatar') || {}).style.color,
    setAvatar: (document.querySelector('#setAvatar') || {}).textContent,
  }));
  console.log(JSON.stringify(state, null, 1));

  // 回榜单看昵称与头像
  await page.evaluate(() => { location.hash = '#/rank'; });
  await sleep(2200);
  await page.screenshot({ path: path.join(OUT, 'rank-with-avatar.png'), fullPage: false });
  await browser.close();
})();
