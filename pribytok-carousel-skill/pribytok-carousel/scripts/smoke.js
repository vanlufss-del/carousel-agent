const puppeteer = require('puppeteer');
const Mustache = require('mustache');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const PRESETS_DIR = path.join(ROOT, 'presets');
const BRAND_CSS = fs.readFileSync(path.join(ROOT, 'brand', 'brand.css'), 'utf8');
const OUT_DIR = path.join(ROOT, 'output', 'smoke');

const COMMON = { logo: 'PRIBYTOK', counter: '3/7', progress_pct: 43, kicker: 'СМОУК-ТЕСТ' };

const SAMPLES = {
  '01-cover-hero': {
    kicker: 'МАНИФЕСТ · PRIBYTOK',
    title_html: 'Не лотерея — <span class="gold">система</span>.',
    lead: 'Трейдинг — это ремесло с выверенными правилами, а не казино с эмоциями. Разбираем по шагам.',
  },
  '02-stat-grid': {
    kicker: 'СТРУКТУРА ПОРТФЕЛЯ · Q1 2026',
    title_html: 'Где реально <span class="gold">работают</span> деньги',
    body: 'Типичная разбивка капитала у системного трейдера в текущем цикле.',
    stats: [
      { num: '45%', name: 'Длинные позиции', desc: 'Устойчивые тренды, 6+ недель.' },
      { num: '35%', name: 'Кэш и трежеря', desc: 'Сухой порох под коррекции.' },
      { num: '20%', name: 'Асимметрия', desc: 'Опционы, эвенты, тактика.' },
    ],
    note: 'Не финансовый совет. Твоё распределение зависит от горизонта и риск-профиля.',
  },
  '03-checklist-2x2': {
    kicker: 'ТРЕЙДЕР-ЛЮБИТЕЛЬ · ПРИЗНАКИ',
    title_html: '4 <span class="gold">ловушки</span>, которые сжигают счёт',
    body: 'Если узнал хотя бы две — ты не торгуешь, а занимаешь деньги у будущего себя.',
    items: [
      { idx: '01', name: 'Нет журнала', desc: 'Решения не фиксируются, ошибки повторяются.' },
      { idx: '02', name: 'Отсутствие стопов', desc: 'Надежда — это не стратегия выхода.' },
      { idx: '03', name: 'Реакция на новости', desc: 'FOMO и паника вместо плана.' },
      { idx: '04', name: 'Плечо на эмоциях', desc: 'Х10 на «уверенной» сделке — всегда конец.' },
    ],
  },
  '04-compare-bad-good': {
    kicker: 'ДВА ПОДХОДА · ОДНА ТАБЛИЦА',
    title_html: '<span class="gold">Любитель</span> vs системный',
    bad: {
      tag: 'Любитель', name: 'Эмоции и новости',
      items: ['Входит на хайпе', 'Нет журнала сделок', 'Не считает риск на сделку', 'Меняет стратегию каждую неделю'],
    },
    good: {
      tag: 'Системный', name: 'План и дисциплина',
      items: ['Входит только по чек-листу', 'Журнал после каждой сделки', 'Риск 1% от капитала', 'Одна стратегия — 200+ сделок'],
    },
  },
  '05-steps': {
    kicker: 'ПЕРВЫЕ 90 ДНЕЙ',
    title_html: 'Старт <span class="gold">без слёз</span> за 3 шага',
    body: 'Минимальный сетап новичка, который держит капитал целым в первые 90 дней.',
    steps: [
      { idx: '1', name: 'Journal', desc: 'Заведи Notion-таблицу: дата, сетап, вход, стоп, итог.' },
      { idx: '2', name: 'Paper 30d', desc: 'Месяц на демо по одной стратегии. Без отклонений.' },
      { idx: '3', name: 'Real 1%', desc: 'Переход в реал с риском 1% на сделку, не больше.' },
    ],
  },
  '06-quote': {
    quote_html: 'Не <span class="gold">рынок</span> виноват. Виноват тот, кто зашёл без плана.',
    attribution: 'PRIBYTOK · ПРАВИЛО №1',
  },
  '07-cta': {
    kicker: 'ФИНАЛЬНЫЙ ВЫВОД',
    title_html: 'Готов перейти на <span class="gold">систему</span>?',
    lead: 'Дальше — твой выбор: читать инфоцыганство или забрать рабочую карту.',
    cta_word: 'КАРТА',
    cta_desc: 'Пришлю PDF с полной картой: от журнала до чек-листа входа. Бесплатно, без спама.',
    share_text: 'Если было полезно — поделись каруселью с тем, кто ещё «торгует по чутью».',
  },
  '08-split-photo': {
    kicker: 'КЕЙС УЧЕНИКА',
    title_html: 'Из минус 40% в <span class="gold">плюс 120%</span> за 9 месяцев',
    lead: 'Максим, 34, Москва. Раньше жёг депо каждый квартал. Что поменялось — разбираем.',
  },
  '09-full-bleed': {
    kicker: 'РЕЛИЗ · АПРЕЛЬ 2026',
    title_html: 'Новая <span class="gold">система</span> для Bitcoin',
    lead: 'Автоматический скринер по 5 фильтрам и журнал — в одном Telegram-боте.',
  },
  '10-chart-showcase': {
    kicker: 'BTC · 1D · 22 АПР',
    title_html: 'BTC <span class="gold">пробил</span> диапазон',
    insights: [
      { label: 'ЧТО ВИЖУ', name: 'Слом структуры', desc: 'Цена закрылась выше предыдущего максимума на дневке.' },
      { label: 'ЧТО ДЕЛАЮ', name: 'Лонг от ретеста', desc: 'Жду возврат в 68–69k для входа со стопом под уровень.' },
      { label: 'ЧЕГО ЖДУ', name: '74k как цель', desc: 'По фибо 1.618 от импульса. Частичное закрытие там.' },
    ],
  },
  '11-tutorial-3-steps': {
    kicker: 'ТУТОРИАЛ · JOURNAL',
    title_html: 'Журнал сделок в <span class="gold">Notion</span> за 5 минут',
    steps: [
      { idx: '1', name: 'Создай таблицу', desc: 'New database → колонки: Date, Ticker, Setup, Entry, Stop, Result.' },
      { idx: '2', name: 'Шаблон входа', desc: 'Template с авто-формулой R:R. На каждой сделке.' },
      { idx: '3', name: 'Weekly review', desc: 'Каждую пятницу фильтр по результатам, winrate и средний R.' },
    ],
  },
  '12-tool-roundup': {
    kicker: 'ПОДБОРКА · АНАЛИЗ',
    title_html: '4 <span class="gold">сервиса</span>, которые не жалко купить',
    tools: [
      { pill: 'Чарты', name: 'TradingView', desc: 'Стандарт индустрии. Pro плана хватает с головой.' },
      { pill: 'On-chain', name: 'Glassnode', desc: 'Метрики держателей, фандинги, fear/greed.' },
      { pill: 'Скринер', name: 'CoinGlass', desc: 'Ликвидации, OI, premium по биржам в одном месте.' },
      { pill: 'Журнал', name: 'Edgewonk', desc: 'Профессиональный журнал сделок с аналитикой.' },
    ],
  },
  '13-news-reaction': {
    kicker: 'НОВОСТЬ ДНЯ',
    source_name: 'BLOOMBERG', source_date: '22 АПР 2026',
    headline_html: 'ФРС <span class="gold">оставила</span> ставку без изменений на 4,25–4,50%',
    your_take_html: 'Пауэлл прямо сказал: спешить не будут. Для рынков это <strong>не сигнал к ралли</strong>, а сигнал «закладывайтесь на дольше». Длинные ставки выше — длинные дюрации проигрывают, кэш интересен. По крипте — давление сохранится, пока не увидим первый шаг к снижению.',
  },
  '14-concept-map': {
    kicker: 'ТЕРМИН · 1 КАРТИНКА',
    title_html: 'Что такое <span class="gold">ставка ФРС</span>',
    center_term: 'FED RATE',
    nodes: [
      { position: 'tl', name: '1 · Что это', desc: 'Ставка, по которой банки кредитуются друг у друга овернайт.' },
      { position: 'tr', name: '2 · Почему важно', desc: 'Базовая цена денег в долларе — определяет стоимость всего.' },
      { position: 'bl', name: '3 · Куда идёт', desc: 'Рост = удорожание кредита, охлаждение экономики и рынков.' },
      { position: 'br', name: '4 · Как жить', desc: 'Высокие ставки: короткая дюрация, кэш, кач-активы.' },
    ],
  },
  '15-x-quote': {
    kicker: 'X · ЦИТАТА ДНЯ',
    author: 'Chamath Palihapitiya', handle: '@chamath · 22 апр', verified: true,
    body_html: 'Rate cuts are <span class="gold">delayed</span>, not cancelled. The setup for Q4 equities is still intact if you can stomach 10%+ drawdowns.',
    views: '2,1M', reposts: '14K', likes: '89K',
    your_take_html: 'Чамат <strong>не ошибается</strong> по большим циклам. Но «stomach 10%+ drawdowns» — это и есть ключ. У 90% розницы этого желудка нет, вылезут ровно на дне.',
  },
  '16-tg-repost': {
    kicker: 'КАНАЛ · РАЗБОР ПОСТА',
    channel_name: 'MACRO BRIEF', channel_handle: '@macrobrief · 248K подписчиков', channel_verified: true,
    time: '14:32',
    text_html: 'Интересный разрыв: индекс финансовых условий США — <strong>мягче</strong>, чем при ставке 0% в 2021. Значит, жёсткая политика ФРС работает через ожидания.',
    reactions: ['🔥 1,2K', '💯 340', '👀 880', '💭 210'],
    views: '👁 47K',
    your_take_html: 'Это <strong>главная причина</strong>, почему экономика США держится. Но это же причина, по которой ФРС не торопится.',
  },
  '17-before-after': {
    kicker: 'КЕЙС · 9 МЕСЯЦЕВ',
    title_html: 'Хаос → <span class="gold">Система</span>',
    before: { label: 'Было', name: 'Хаос', desc: '–40% за квартал, 3 брокера, нет журнала.' },
    after:  { label: 'Стало', name: 'Система', desc: '+120% за 9 мес, 1 стратегия, журнал 200 сделок.' },
    summary_html: 'Разница не в таланте. Разница в том, что каждое решение теперь <strong>проверяемо</strong>.',
  },
  '18-kpi-hero': {
    label: 'ДОХОДНОСТЬ ЗА КВАРТАЛ · Q1 2026', big_number: '+217%',
    context_html: 'Рост за счёт <span class="gold">3 трендовых входов</span> и дисциплины по стопам. 23 сделки, winrate 61%.',
    sub_metrics: [
      { value: '23', label: 'СДЕЛОК' },
      { value: '61%', label: 'WINRATE' },
      { value: '2.8R', label: 'СРЕДНИЙ R' },
    ],
  },
  '19-testimonial': {
    kicker: 'ОТЗЫВ УЧЕНИКА',
    quote_html: 'До программы я <strong>жёг депо каждый квартал</strong>. Через 6 месяцев — +80% и понимание, почему каждая сделка была правильной или нет.',
    name: 'Максим Т.', role: 'Москва, 34 · 6 месяцев в программе',
  },
  '20-timeline': {
    kicker: 'ЦИКЛ · BITCOIN',
    title_html: 'Где мы <span class="gold">на цикле</span>',
    fill_pct: 65,
    marks: [
      { date: '2022', event: 'Дно', desc: 'Ликвидация FTX', status: 'past' },
      { date: '2023', event: 'Основание', desc: 'Accumulation', status: 'past' },
      { date: '2024', event: 'Halving', desc: 'Следующий цикл', status: 'past' },
      { date: '2025', event: 'Mid-cycle', desc: 'Мы здесь', status: 'present' },
      { date: '2026', event: 'Топ?', desc: 'Euphoria или no', status: 'future' },
    ],
  },
  '21-vs': {
    kicker: 'СРАВНЕНИЕ ИНСТРУМЕНТОВ',
    title_html: 'Spot vs <span class="gold">фьючерсы</span>',
    side_a: { name: 'Spot', points: ['Нет плеча, нет ликвидаций', 'Можно держать хоть 10 лет', 'Комиссии ниже в долгосрок', 'Простота — плюс для новичка'] },
    side_b: { name: 'Futures', points: ['Короткие сделки возможны', 'Кредитное плечо — гибкость', 'Хедж портфеля без продажи', 'Требует жёсткого риска'] },
  },
  '22-manifest': {
    kicker: 'МАНИФЕСТ · PRIBYTOK',
    theses: [
      { idx: '01', text_html: 'Не лотерея — <span class="gold">система</span>.' },
      { idx: '02', text_html: 'Не эмоции — <span class="gold">правила</span>.' },
      { idx: '03', text_html: 'Не «много» — <span class="gold">конкретно</span>.' },
      { idx: '04', text_html: 'Не надежда — <span class="gold">план выхода</span>.' },
    ],
    footer: 'PRIBYTOK · ПРАВИЛА ИГРЫ',
  },
};

function preprocess(id, data) {
  if (id === '20-timeline' && data.marks) {
    data.marks.forEach(m => m.future = m.status === 'future');
  }
  if (id === '17-before-after') {
    if (data.before && !data.before.label) data.before.label = 'Было';
    if (data.after && !data.after.label) data.after.label = 'Стало';
  }
  return data;
}

async function main() {
  fs.mkdirSync(OUT_DIR, { recursive: true });

  const presets = fs.readdirSync(PRESETS_DIR).filter(f => f.endsWith('.html')).sort();
  console.log(`found ${presets.length} presets`);

  const pages = [];
  for (const file of presets) {
    const id = file.replace('.html', '');
    let template = fs.readFileSync(path.join(PRESETS_DIR, file), 'utf8');
    template = template.replace(
      /<link rel="stylesheet" href="[^"]*brand\.css"[^>]*\/?>/,
      `<style>${BRAND_CSS}</style>`
    );
    const data = preprocess(id, { ...COMMON, ...(SAMPLES[id] || {}) });
    const html = Mustache.render(template, data);
    const htmlPath = path.join(OUT_DIR, `${id}.html`);
    fs.writeFileSync(htmlPath, html);
    pages.push({ id, htmlPath });
  }

  const browser = await puppeteer.launch({
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--font-render-hinting=none'],
  });
  try {
    for (const { id, htmlPath } of pages) {
      const page = await browser.newPage();
      await page.setViewport({ width: 1080, height: 1350, deviceScaleFactor: 1 });
      const url = 'file:///' + htmlPath.replace(/\\/g, '/');
      await page.goto(url, { waitUntil: 'networkidle0', timeout: 30000 });
      try { await page.evaluate(() => document.fonts ? document.fonts.ready : null); } catch (_) {}
      await new Promise(r => setTimeout(r, 300));
      const pngPath = path.join(OUT_DIR, `${id}.png`);
      await page.screenshot({ path: pngPath, type: 'png', clip: { x: 0, y: 0, width: 1080, height: 1350 } });
      console.log('rendered', id);
      await page.close();
    }
  } finally {
    await browser.close();
  }

  const indexHtml = `<!DOCTYPE html><html><head><meta charset="utf-8"><title>Smoke test · 22 presets</title><style>
  body{background:#111;margin:0;padding:24px;font-family:system-ui,sans-serif;color:#fff}
  h1{margin:0 0 18px;font-size:20px;letter-spacing:.04em}
  .sub{color:#888;margin:0 0 24px;font-size:13px}
  .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:18px}
  .cell{background:#1a1a1a;padding:10px;border-radius:8px}
  .cell h3{margin:0 0 8px;font-size:13px;color:#dea033;font-family:ui-monospace,monospace;font-weight:600}
  .cell img{width:100%;height:auto;display:block;border-radius:4px;background:#000}
  </style></head><body>
    <h1>PRIBYTOK carousel · smoke test</h1>
    <p class="sub">${pages.length} пресетов · 1080×1350 · dummy-data</p>
    <div class="grid">${pages.map(({ id }) => `<div class="cell"><h3>${id}</h3><img src="${id}.png" loading="lazy"/></div>`).join('')}</div>
  </body></html>`;
  fs.writeFileSync(path.join(OUT_DIR, 'index.html'), indexHtml);

  console.log(`\nDone. Open: ${path.join(OUT_DIR, 'index.html')}`);
}

main().catch(err => { console.error(err); process.exit(1); });
