const path = require('path');
const express = require('express');
const { loadCatalog } = require('./lib/catalog');
const { RenderEngine } = require('./lib/render');

const PORT = parseInt(process.env.PORT || '3000', 10);
const SKILL_DIR =
  process.env.SKILL_DIR ||
  path.resolve(__dirname, '..', 'pribytok-carousel-skill', 'pribytok-carousel');

async function main() {
  const catalog = loadCatalog(SKILL_DIR);
  const engine = new RenderEngine(catalog);
  await engine.start();

  const app = express();
  app.use(express.json({ limit: '50mb' }));

  app.get('/health', (_req, res) => {
    res.json({ ok: true, presets_loaded: catalog.presetIds.length });
  });

  app.get('/presets', (_req, res) => {
    res.json({ presets: catalog.metadata });
  });

  app.post('/render/carousel', async (req, res) => {
    const started = Date.now();
    try {
      const { slides, mode = 'preview' } = req.body || {};
      if (!Array.isArray(slides) || slides.length === 0) {
        return res.status(400).json({ error: 'slides must be a non-empty array' });
      }
      for (const s of slides) {
        if (!s || typeof s.preset_id !== 'string') {
          return res.status(400).json({ error: 'each slide must have preset_id (string)' });
        }
      }
      const out = await engine.renderCarousel(slides, mode);
      const ms = Date.now() - started;
      console.log(`rendered ${out.length} slides · ${mode} · ${ms}ms`);
      res.json({ slides: out, mode, duration_ms: ms });
    } catch (err) {
      console.error('render failed:', err.stack || err.message);
      res.status(500).json({ error: err.message });
    }
  });

  const server = app.listen(PORT, '0.0.0.0', () => {
    console.log(`pribytok-renderer listening on :${PORT}`);
    console.log(`skill dir: ${SKILL_DIR}`);
    console.log(`presets loaded: ${catalog.presetIds.length}`);
  });

  const shutdown = async (signal) => {
    console.log(`${signal} received, shutting down`);
    server.close();
    await engine.stop();
    process.exit(0);
  };
  process.on('SIGTERM', () => shutdown('SIGTERM'));
  process.on('SIGINT', () => shutdown('SIGINT'));
}

main().catch((err) => {
  console.error('startup failed:', err);
  process.exit(1);
});
