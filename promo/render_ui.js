// 逐帧渲染 ui.html（30fps），用 puppeteer 单会话批量截图，避免启动开销
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer-core');

const EDGE = 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe';
const BUILD = path.join(__dirname, 'build');
const FRAMES = path.join(BUILD, 'ui_frames');
const FPS = 30, DUR = 3.2;
const SCENES = (process.env.SCENES || 'dash,models,work,gifts').split(',');

(async () => {
  fs.mkdirSync(FRAMES, { recursive: true });
  const browser = await puppeteer.launch({
    executablePath: EDGE, headless: 'new',
    args: ['--window-size=1920,1080', '--force-device-scale-factor=1', '--hide-scrollbars'],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1920, height: 1080, deviceScaleFactor: 1 });

  for (const scene of SCENES) {
    const url = 'file:///' + path.join(BUILD, 'ui.html').replace(/\\/g, '/') + `?scene=${scene}&dur=${DUR}`;
    await page.goto(url, { waitUntil: 'load' });
    await page.waitForFunction('window.__ready === true', { timeout: 20000 });
    const total = Math.round(FPS * DUR);
    for (let i = 0; i < total; i++) {
      await page.evaluate((t) => window.setT(t), i / FPS);
      await page.screenshot({ path: path.join(FRAMES, `${scene}_${String(i).padStart(4, '0')}.png`) });
    }
    console.log(scene, total, 'frames');
  }
  await browser.close();
})();
