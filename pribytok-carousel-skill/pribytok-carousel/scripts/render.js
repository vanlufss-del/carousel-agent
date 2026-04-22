const puppeteer = require('puppeteer');
const fs = require('fs');
const path = require('path');

async function main() {
  const targetDir = process.argv[2];
  if (!targetDir) {
    console.error('Usage: node render.js <output-dir>');
    process.exit(1);
  }
  const absDir = path.resolve(targetDir);
  const files = fs.readdirSync(absDir)
    .filter(f => /^slide-\d+\.html$/.test(f))
    .sort((a, b) => {
      const na = parseInt(a.match(/\d+/)[0], 10);
      const nb = parseInt(b.match(/\d+/)[0], 10);
      return na - nb;
    });

  if (files.length === 0) {
    console.error('No slide-*.html files found in', absDir);
    process.exit(1);
  }

  const browser = await puppeteer.launch({
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--font-render-hinting=none']
  });

  for (const f of files) {
    const htmlPath = path.join(absDir, f);
    const pngName = f.replace(/\.html$/, '.png');
    const pngPath = path.join(absDir, pngName);
    const url = 'file://' + htmlPath.replace(/\\/g, '/');

    const page = await browser.newPage();
    await page.setViewport({ width: 1080, height: 1350, deviceScaleFactor: 1 });
    await page.goto(url, { waitUntil: 'networkidle0', timeout: 30000 });
    try {
      await page.evaluate(() => document.fonts ? document.fonts.ready : null);
    } catch (_) {}
    await new Promise(r => setTimeout(r, 400));
    await page.screenshot({ path: pngPath, type: 'png', clip: { x: 0, y: 0, width: 1080, height: 1350 } });
    console.log('rendered', pngName);
    await page.close();
  }

  await browser.close();
  console.log('done');
}

main().catch(err => { console.error(err); process.exit(1); });
