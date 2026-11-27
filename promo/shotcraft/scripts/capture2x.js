// 采集真实站点 2x 全页纹理 + 元素切片 + layout.json（供 PageCam 2.5D 运镜）
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer-core');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const SITE = 'http://127.0.0.1:8000';
const OUT = path.join(__dirname, '..', 'public', 'textures', 'live');
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const PAGES = [
  { name: 'dash', hash: '#/dashboard' },
  { name: 'models', hash: '#/models' },
  { name: 'work', hash: '#/work' },
  { name: 'gifts', hash: '#/gifts' },
];

const CUTS = {
  dash: [
    ['kpi', '.stats, .kpi-row, .cards'],
    ['usage', '.card:nth-of-type(1)'],
    ['recent', 'table'],
  ],
  models: [['grid', '.mgrid, .model-grid, .grid']],
  work: [['summary', 'table']],
  gifts: [['wall', '.ggrid, .gift-grid']],
};

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await puppeteer.launch({
    executablePath: EDGE,
    headless: 'new',
    args: ['--window-size=1920,1080', '--hide-scrollbars', '--font-render-hinting=none'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: 2 });
  await page.goto(SITE, { waitUntil: 'networkidle2', timeout: 60000 });
  await sleep(1200);
  await page.click('#lEmail', { clickCount: 3 });
  await page.type('#lEmail', 'admin', { delay: 25 });
  await page.click('#lPass', { clickCount: 3 });
  await page.type('#lPass', 'admin', { delay: 25 });
  await Promise.all([
    page.waitForSelector('#app:not(.hidden)', { timeout: 30000 }),
    page.click('#loginForm button[type=submit]'),
  ]);
  await sleep(2800);

  const layout = {};
  for (const p of PAGES) {
    await page.evaluate((h) => { location.hash = h; }, p.hash);
    await sleep(2600);
    await page.evaluate(() => document.fonts.ready);
    await sleep(600);
    const file = path.join(OUT, `${p.name}@2x.png`);
    await page.screenshot({ path: file, fullPage: true });
    const meta = await page.evaluate(() => ({
      pageH: document.documentElement.scrollHeight,
      pageW: document.documentElement.scrollWidth,
    }));
    const boxes = {};
    for (const [key, sel] of CUTS[p.name] || []) {
      const b = await page.evaluate((s) => {
        const el = document.querySelector(s);
        if (!el) return null;
        const r = el.getBoundingClientRect();
        return { x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: r.height };
      }, sel);
      if (b && b.w > 10 && b.h > 10) boxes[key] = b;
    }
    layout[p.name] = { ...meta, boxes };
    console.log(p.name, `${meta.pageW}x${meta.pageH}`, JSON.stringify(boxes));
  }
  fs.writeFileSync(path.join(OUT, 'layout.json'), JSON.stringify(layout, null, 2));
  await browser.close();
})();
