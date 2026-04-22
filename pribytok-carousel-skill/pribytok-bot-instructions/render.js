#!/usr/bin/env node
/**
 * PRIBYTOK Carousel · Standalone PNG Renderer
 *
 * Превращает HTML-слайды в PNG 1080×1350 (Instagram 4:5).
 * Использование:
 *   node render.js path/to/carousel-folder/
 *   node render.js path/to/single-slide.html
 *
 * Зависимости: puppeteer
 *   npm install puppeteer
 */

import { promises as fs } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer';

const SLIDE_WIDTH = 1080;
const SLIDE_HEIGHT = 1350;
const SCALE = 2; // retina

async function renderHtmlToPng(browser, htmlPath, pngPath) {
  const page = await browser.newPage();
  await page.setViewport({
    width: SLIDE_WIDTH,
    height: SLIDE_HEIGHT,
    deviceScaleFactor: SCALE,
  });

  const fileUrl = `file://${path.resolve(htmlPath)}`;
  await page.goto(fileUrl, { waitUntil: 'networkidle0', timeout: 15000 });

  // ВАЖНО: дождись загрузки шрифтов, иначе Oswald/Manrope не успеют и текст уедет
  await page.evaluateHandle('document.fonts.ready');

  // small extra wait for any async layout
  await new Promise((r) => setTimeout(r, 200));

  await page.screenshot({
    path: pngPath,
    type: 'png',
    omitBackground: false,
    clip: { x: 0, y: 0, width: SLIDE_WIDTH, height: SLIDE_HEIGHT },
  });

  await page.close();
  console.log(`  ✓ ${path.basename(pngPath)}`);
}

async function findSlides(inputPath) {
  const stat = await fs.stat(inputPath);
  if (stat.isFile() && inputPath.endsWith('.html')) {
    return [inputPath];
  }
  if (stat.isDirectory()) {
    // Look for slides/ subfolder, fallback to direct files in folder
    const slidesDir = path.join(inputPath, 'slides');
    const dirToScan = (await fs.stat(slidesDir).catch(() => null)) ? slidesDir : inputPath;
    const files = await fs.readdir(dirToScan);
    return files
      .filter((f) => /^slide-\d+\.html$/i.test(f))
      .sort()
      .map((f) => path.join(dirToScan, f));
  }
  throw new Error(`Не найдены HTML-слайды в: ${inputPath}`);
}

async function main() {
  const input = process.argv[2];
  if (!input) {
    console.error('Использование: node render.js <papka-s-slidами | путь/к/slide.html>');
    process.exit(1);
  }

  console.log(`PRIBYTOK Carousel Renderer · ${SLIDE_WIDTH}×${SLIDE_HEIGHT} @${SCALE}x\n`);

  const slides = await findSlides(input);
  if (slides.length === 0) {
    console.error('HTML-файлы не найдены.');
    process.exit(1);
  }
  console.log(`Найдено слайдов: ${slides.length}\n`);

  const browser = await puppeteer.launch({
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox'],
  });

  try {
    for (const htmlPath of slides) {
      const pngPath = htmlPath.replace(/\.html$/i, '.png');
      await renderHtmlToPng(browser, htmlPath, pngPath);
    }
    console.log(`\n✓ Готово. PNG сохранены рядом с HTML.`);
  } finally {
    await browser.close();
  }
}

main().catch((err) => {
  console.error('Ошибка:', err.message);
  process.exit(1);
});
