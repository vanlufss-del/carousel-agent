const Mustache = require('mustache');
const puppeteer = require('puppeteer');
const { preprocess } = require('./preprocess');

const MODES = {
  preview: { width: 1080, height: 1350, scale: 1, type: 'jpeg', quality: 82 },
  final: { width: 1080, height: 1350, scale: 2, type: 'png' },
};

class RenderEngine {
  constructor(catalog, opts = {}) {
    this.catalog = catalog;
    this.browser = null;
    this._launching = null;
    this.timeoutMs = opts.timeoutMs || 30000;
  }

  async start() {
    if (this.browser) return;
    if (this._launching) return this._launching;
    this._launching = puppeteer
      .launch({
        headless: 'new',
        args: [
          '--no-sandbox',
          '--disable-setuid-sandbox',
          '--disable-dev-shm-usage',
          '--font-render-hinting=none',
        ],
      })
      .then((b) => {
        this.browser = b;
        this._launching = null;
      });
    return this._launching;
  }

  async stop() {
    if (this.browser) {
      await this.browser.close();
      this.browser = null;
    }
  }

  _buildSlideHtml(slideInput, n, total) {
    const { preset_id, data } = slideInput;
    const tpl = this.catalog.templates[preset_id];
    if (!tpl) {
      const ids = this.catalog.presetIds.join(', ');
      throw new Error(`unknown preset_id: ${preset_id}. Known: ${ids}`);
    }
    const progress_pct = total ? Math.round((n / total) * 100) : 0;
    const counter = `${n}/${total}`;
    const merged = preprocess(preset_id, { counter, progress_pct, ...data });
    return Mustache.render(tpl, merged);
  }

  async renderCarousel(slides, mode = 'preview') {
    const cfg = MODES[mode] || MODES.preview;
    const total = slides.length;
    const out = [];
    await this.start();
    for (let i = 0; i < slides.length; i++) {
      const n = i + 1;
      const html = this._buildSlideHtml(slides[i], n, total);
      const buf = await this._screenshot(html, cfg);
      out.push({
        n,
        preset_id: slides[i].preset_id,
        mime: cfg.type === 'jpeg' ? 'image/jpeg' : 'image/png',
        image_base64: buf.toString('base64'),
      });
    }
    return out;
  }

  async _screenshot(html, cfg) {
    const page = await this.browser.newPage();
    try {
      await page.setViewport({
        width: cfg.width,
        height: cfg.height,
        deviceScaleFactor: cfg.scale,
      });
      await page.setContent(html, { waitUntil: 'networkidle0', timeout: this.timeoutMs });
      try {
        await page.evaluate(() => (document.fonts ? document.fonts.ready : null));
      } catch (_) {
        /* ignore */
      }
      await new Promise((r) => setTimeout(r, 200));
      const shotOpts = {
        type: cfg.type,
        clip: { x: 0, y: 0, width: cfg.width, height: cfg.height },
      };
      if (cfg.type === 'jpeg') shotOpts.quality = cfg.quality;
      return await page.screenshot(shotOpts);
    } finally {
      await page.close();
    }
  }
}

module.exports = { RenderEngine };
