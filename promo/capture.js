// 抓取网站真实 UI 动画：登录 → 仪表盘 → 模型广场 → Work → 礼包
// 用 CDP screencast 真实录制，输出到 build/ui/<scene>/frame_0001.jpg
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer-core');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const SITE = 'http://127.0.0.1:8000';
const OUT = path.join(__dirname, 'build', 'ui');

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function captureScene(page, client, name, durationMs, action) {
  const dir = path.join(OUT, name);
  fs.rmSync(dir, { recursive: true, force: true });
  fs.mkdirSync(dir, { recursive: true });
  let n = 0;
  client.on('Page.screencastFrame', async ({ data, sessionId }) => {
    fs.writeFileSync(path.join(dir, `frame_${String(n++).padStart(4, '0')}.jpg`), Buffer.from(data, 'base64'));
    try { await client.send('Page.screencastFrameAck', { sessionId }); } catch (e) {}
  });
  await client.send('Page.startScreencast', {
    format: 'jpeg', quality: 82, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1,
  });
  const t0 = Date.now();
  await action();
  await sleep(Math.max(0, durationMs - (Date.now() - t0)));
  await client.send('Page.stopScreencast');
  await sleep(200);
  const secs = (Date.now() - t0) / 1000;
  console.log(`${name}: ${n} frames / ${secs.toFixed(2)}s => ${(n / secs).toFixed(1)} fps`);
  return { name, frames: n, secs };
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await puppeteer.launch({
    executablePath: EDGE,
    headless: 'new',
    args: ['--window-size=1920,1080', '--force-device-scale-factor=1', '--hide-scrollbars',
           '--disable-lcd-text', '--font-render-hinting=none'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: 1 });
  const client = await page.target().createCDPSession();

  console.log('打开站点…');
  await page.goto(SITE, { waitUntil: 'networkidle2', timeout: 60000 });
  await sleep(1200);

  console.log('登录…');
  await page.click('#lEmail', { clickCount: 3 });
  await page.type('#lEmail', 'admin', { delay: 40 });
  await page.click('#lPass', { clickCount: 3 });
  await page.type('#lPass', 'admin', { delay: 40 });
  await Promise.all([
    page.waitForSelector('#app:not(.hidden)', { timeout: 30000 }),
    page.click('#loginForm button[type=submit]'),
  ]);
  await sleep(2500);

  const results = [];

  // 场景 1：仪表盘 —— 鼠标在统计卡上滑过 + 缓慢下滚
  results.push(await captureScene(page, client, 's2_dashboard', 4200, async () => {
    await page.mouse.move(700, 420, { steps: 18 });
    await sleep(500);
    await page.mouse.move(1250, 620, { steps: 22 });
    await sleep(400);
    await page.evaluate(async () => {
      const target = document.body.scrollHeight * 0.42;
      const steps = 90, dt = 2400 / steps;
      for (let i = 1; i <= steps; i++) {
        window.scrollTo(0, (target * i) / steps);
        await new Promise((r) => setTimeout(r, dt));
      }
    });
  }));

  // 场景 2：模型广场 —— 滚动模型网格 + 悬停卡片
  await page.evaluate(() => { location.hash = '#/models'; });
  await sleep(1600);
  results.push(await captureScene(page, client, 's3_models', 4000, async () => {
    await page.evaluate(async () => {
      const steps = 80, dt = 2200 / steps;
      for (let i = 1; i <= steps; i++) {
        window.scrollTo(0, (520 * i) / steps);
        await new Promise((r) => setTimeout(r, dt));
      }
    });
    await page.mouse.move(520, 500, { steps: 20 });
    await sleep(300);
    await page.mouse.move(960, 640, { steps: 20 });
    await sleep(400);
  }));

  // 场景 3：Work 页 —— 分组汇总 + 账号卡
  await page.evaluate(() => { location.hash = '#/work'; });
  await sleep(2200);
  results.push(await captureScene(page, client, 's4_work', 4200, async () => {
    await page.mouse.move(980, 360, { steps: 24 });
    await page.evaluate(async () => {
      const steps = 70, dt = 2000 / steps;
      for (let i = 1; i <= steps; i++) {
        window.scrollTo(0, (700 * i) / steps);
        await new Promise((r) => setTimeout(r, dt));
      }
    });
    await page.mouse.move(760, 520, { steps: 18 });
  }));

  // 场景 4：礼包墙 —— 悬停卡片 + 打开详情弹窗
  await page.evaluate(() => { location.hash = '#/gifts'; });
  await sleep(2000);
  results.push(await captureScene(page, client, 's5_gifts', 4400, async () => {
    await page.mouse.move(420, 620, { steps: 20 });
    await sleep(500);
    await page.mouse.move(760, 660, { steps: 24 });
    await sleep(400);
    await page.mouse.click(760, 660);
    await sleep(1200);
  }));

  fs.writeFileSync(path.join(OUT, 'scenes.json'), JSON.stringify(results, null, 2));
  await browser.close();
  console.log('done');
})();
