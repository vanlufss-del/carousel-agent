const fs = require('fs');
const path = require('path');

function _loadBrandCss(skillDir) {
  let css = fs.readFileSync(path.join(skillDir, 'brand', 'brand.css'), 'utf8');

  // Inline the brand logo as a CSS override so every slide's .logo chip
  // renders the real mark instead of the plain "PRIBYTOK" text.
  const logoFile = ['logo.png', 'logo.jpg', 'logo.jpeg', 'logo.webp']
    .map((f) => path.join(skillDir, 'brand', f))
    .find((p) => fs.existsSync(p));
  if (logoFile) {
    const bytes = fs.readFileSync(logoFile);
    const ext = path.extname(logoFile).toLowerCase();
    const mime =
      ext === '.png' ? 'image/png' : ext === '.webp' ? 'image/webp' : 'image/jpeg';
    const dataUri = `data:${mime};base64,${bytes.toString('base64')}`;
    css += `
/* ==== LOGO IMAGE OVERRIDE (injected at runtime) ==== */
.logo {
  font-size: 0 !important;
  color: transparent !important;
  padding: 4px 10px !important;
  min-height: 54px;
  line-height: 0;
}
.logo::before {
  content: '';
  display: block;
  height: 40px;
  aspect-ratio: 1138 / 264;
  background-image: url('${dataUri}');
  background-size: contain;
  background-repeat: no-repeat;
  background-position: center center;
}
.slide.light .logo {
  background: rgba(17, 17, 17, 0.92) !important;
  border-color: rgba(17, 17, 17, 0.2) !important;
}
`;
  }
  return css;
}


function loadCatalog(skillDir) {
  const presetsDir = path.join(skillDir, 'presets');
  const brandCss = _loadBrandCss(skillDir);
  const schemas = JSON.parse(
    fs.readFileSync(path.join(skillDir, 'schemas', 'schemas.json'), 'utf8')
  );

  const templates = {};
  const presetIds = [];
  for (const file of fs.readdirSync(presetsDir).sort()) {
    if (!file.endsWith('.html')) continue;
    const id = file.replace('.html', '');
    let tpl = fs.readFileSync(path.join(presetsDir, file), 'utf8');
    tpl = tpl.replace(
      /<link rel="stylesheet" href="[^"]*brand\.css"[^>]*\/?>/,
      `<style>${brandCss}</style>`
    );
    templates[id] = tpl;
    presetIds.push(id);
  }

  const metadata = presetIds.map((id) => {
    const p = (schemas.presets && schemas.presets[id]) || {};
    return {
      id,
      name: p.name || id,
      group: p.group || '',
      use_for: p.use_for || '',
      theme: p.theme || '',
    };
  });

  return { templates, presetIds, metadata, schemas };
}

module.exports = { loadCatalog };
