# Инструкция для Claude Code: Достроить бота PRIBYTOK Carousel

## Контекст

У меня уже есть скелет телеграм-бота в этом проекте (точное расположение посмотри сам). Также в `.claude/skills/pribytok-carousel/` стоит скилл для генерации Instagram-каруселей в фирменном бренде PRIBYTOK (ниша AI/финансы/трейдинг).

**Прежде чем что-либо делать, прочитай:**
1. `.claude/skills/pribytok-carousel/SKILL.md` — workflow и каталог 22 пресетов
2. `.claude/skills/pribytok-carousel/schemas/schemas.json` — JSON-схемы всех пресетов
3. `.claude/skills/pribytok-carousel/brand/voice.md` — правила тона голоса бренда
4. Текущий код бота (`bot/`, `src/`, или где он лежит) — чтобы понять стиль и архитектуру, не ломать существующее

## Цель

Достроить бота так, чтобы он умел:
- Парсить актуальные темы в нише AI/финансы/трейдинг (RSS + web search)
- Генерировать карусели по темам, используя скилл pribytok-carousel
- Рендерить слайды в PNG 1080×1350 через Puppeteer
- Отправлять PNG в Telegram с подписью

## Архитектура (целевая)

```
your-project/
├── .claude/
│   └── skills/
│       └── pribytok-carousel/        # уже стоит, не трогай
├── bot/
│   ├── index.js                      # точка входа (мой скелет)
│   ├── commands/
│   │   ├── start.js                  # /start
│   │   ├── help.js                   # /help
│   │   ├── topics.js                 # /topics — список свежих тем
│   │   ├── carousel.js               # /carousel <id|topic> — сгенерить карусель
│   │   ├── regenerate.js             # /regen — перегенерить последнюю
│   │   └── render.js                 # /render <carousel_id> — пересобрать PNG
│   └── lib/
│       ├── topic-radar.js            # RSS + web search → список тем
│       ├── carousel-generator.js     # вызов Anthropic API → JSON-данные
│       ├── mustache-renderer.js      # шаблонизация {{var}} → HTML
│       ├── puppeteer-renderer.js     # HTML → PNG 1080×1350
│       ├── storage.js                # SQLite или файловое хранилище
│       └── telegram-sender.js        # отправка PNG-альбома в чат
├── config/
│   ├── sources.json                  # RSS-источники для topic-radar
│   └── prompts.json                  # системные промпты для Claude API
├── output/                           # сгенерированные карусели (HTML + PNG)
│   └── 2026-04-21-amazon-anthropic/
│       ├── data.json
│       ├── slide-01.html ... slide-08.html
│       └── slide-01.png ... slide-08.png
├── scripts/
│   └── render.js                     # standalone Puppeteer-рендерер для CLI
├── package.json
├── .env                              # ключи
└── .env.example                      # шаблон, без реальных значений
```

## Зависимости

```bash
npm install \
  @anthropic-ai/sdk \
  node-telegram-bot-api \
  mustache \
  puppeteer \
  rss-parser \
  better-sqlite3 \
  dotenv
```

Если у меня в `package.json` уже что-то стоит — НЕ удаляй, только добавь недостающее.

## Что построить пошагово

### 1. Renderer (`bot/lib/puppeteer-renderer.js` + `scripts/render.js`)

Самое важное и блокирующее всё остальное. Делай первым.

**Логика:**
1. Принимает путь к HTML-файлу (или папке со слайдами)
2. Запускает Puppeteer headless
3. Открывает каждый HTML
4. Устанавливает viewport ровно `1080×1350`
5. Делает `page.screenshot({ type: 'png', omitBackground: false })`
6. Сохраняет в `output/<carousel-id>/slide-NN.png`

**Важно:**
- Дождись загрузки шрифтов: `await page.evaluateHandle('document.fonts.ready')` перед скриншотом, иначе Oswald/Manrope не успеют загрузиться и текст съедет
- `deviceScaleFactor: 2` для retina-чёткости (PNG будет 2160×2700, инстаграм всё равно ужмёт, но качество выше)
- Поставь таймаут на навигацию 15 секунд
- Закрой браузер в `finally` всегда

**Также сделай standalone CLI** в `scripts/render.js`:
```bash
node scripts/render.js output/2026-04-21-amazon-anthropic/
# → создаст slide-NN.png рядом с slide-NN.html
```
Это нужно мне для ручного использования из терминала, без бота.

### 2. Mustache renderer (`bot/lib/mustache-renderer.js`)

**Принимает:** `{ preset_id, data }`, где `preset_id` — например `'13-news-reaction'`, `data` — заполненный JSON по схеме.

**Возвращает:** строку HTML.

**Логика:**
1. Читает шаблон `.claude/skills/pribytok-carousel/presets/${preset_id}.html`
2. **Предобработка для пресета 20-timeline:** если в данных есть `marks`, делает `marks.forEach(m => m.future = m.status === 'future')`. Это написано в SKILL.md в секции «Шаблонизация».
3. Заменяет относительный путь `href="../brand/brand.css"` на абсолютный — `href="${path.resolve('.claude/skills/pribytok-carousel/brand/brand.css')}"` (или копирует CSS в output-папку — выбери вариант, который работает с Puppeteer)
4. Прогоняет через `mustache.render(template, data)`
5. Возвращает готовый HTML

### 3. Carousel generator (`bot/lib/carousel-generator.js`)

**Принимает:** `{ topic, source_url?, slide_count? }`

**Возвращает:** `{ carousel_id, slides: [{ preset, data }] }`

**Логика:**
1. Загружает `SKILL.md`, `voice.md`, `schemas.json` как контекст
2. Зовёт Anthropic API с моделью `claude-sonnet-4-6` (или `claude-opus-4-7` для премиум-каруселей):

```javascript
import Anthropic from '@anthropic-ai/sdk';
const client = new Anthropic({ apiKey: process.env.ANTHROPIC_API_KEY });

const response = await client.messages.create({
  model: 'claude-sonnet-4-6',
  max_tokens: 8000,
  system: `${skillMd}\n\n${voiceMd}\n\nJSON schemas:\n${schemas}`,
  messages: [{
    role: 'user',
    content: `Тема: ${topic}\n${sourceUrl ? `Источник: ${sourceUrl}\n` : ''}
    
Сгенерируй карусель из ${slideCount || 8} слайдов по правилам из SKILL.md.

Верни ТОЛЬКО валидный JSON следующего вида:
{
  "carousel_id": "<дата-слаг>",
  "topic": "<тема>",
  "slides": [
    { "n": 1, "preset": "01-cover-hero", "data": { ... } },
    ...
  ]
}

Без преамбулы, без \`\`\`json — только сам объект.`
  }]
});
```

3. Парсит ответ как JSON. Если парсинг падает — повтор с инструкцией исправить.
4. **Валидация:** для каждого слайда проверь, что `preset` существует в `schemas.json` и что обязательные поля заполнены. Если нет — повтор с указанием на проблему.
5. Сохраняет в storage через `storage.saveCarousel(carousel_id, data)`
6. Возвращает результат

### 4. Topic radar (`bot/lib/topic-radar.js`)

**Принимает:** `{ niche?, hours? }` — например `{ niche: 'ai', hours: 24 }`

**Возвращает:** `[{ id, title, source, url, published_at, category, relevance }]`

**Источники (определи в `config/sources.json`):**
```json
{
  "ai": [
    { "name": "Anthropic Blog", "rss": "https://www.anthropic.com/news/rss.xml" },
    { "name": "OpenAI Blog", "rss": "https://openai.com/blog/rss.xml" },
    { "name": "The AI Insider", "rss": "https://theaiinsider.tech/feed/" },
    { "name": "TechCrunch AI", "rss": "https://techcrunch.com/category/artificial-intelligence/feed/" }
  ],
  "finance": [
    { "name": "CoinDesk", "rss": "https://www.coindesk.com/arc/outboundfeeds/rss/" },
    { "name": "The Block", "rss": "https://www.theblock.co/rss.xml" },
    { "name": "Bloomberg Markets", "rss": "https://feeds.bloomberg.com/markets/news.rss" },
    { "name": "FT Alphaville", "rss": "https://www.ft.com/alphaville?format=rss" }
  ]
}
```

**Логика:**
1. Парсит все RSS-фиды через `rss-parser`
2. Фильтрует по `pubDate` за последние N часов
3. Для каждой темы оценивает релевантность через дешёвую модель (`claude-haiku-4-5`):
   - Передай заголовок + 200 символов описания
   - Спроси: «Эта новость интересна для аудитории трейдеров и инвесторов в AI/крипто? Оцени релевантность 1–10»
4. Сортирует по релевантности
5. Возвращает топ-10

**Опционально:** если `process.env.TAVILY_API_KEY` задан, дополнительно делает поиск через Tavily для тем «текущая повестка». Если не задан — пропускает молча.

### 5. Storage (`bot/lib/storage.js`)

Простое SQLite-хранилище через `better-sqlite3`. Таблицы:

- `carousels(id, topic, data_json, created_at, status)`  
- `slides(carousel_id, n, preset, html_path, png_path)`
- `topics(id, title, source, url, published_at, relevance, used)`

Методы:
- `saveCarousel(id, data)`, `getCarousel(id)`, `getLatestCarousel()`
- `saveTopics(topics[])`, `getRecentTopics(hours)`, `markTopicUsed(id)`
- `saveSlide(carousel_id, n, paths)`, `getSlides(carousel_id)`

Файл БД: `output/pribytok.db`.

### 6. Telegram sender (`bot/lib/telegram-sender.js`)

**Принимает:** `{ chat_id, carousel_id }`

**Логика:**
1. Из storage берёт пути ко всем PNG-файлам карусели
2. Отправляет media group (Telegram поддерживает до 10 фото в одном сообщении — а у нас 8)
3. Подпись (caption) к первой картинке: тема + хэштеги
4. После альбома отправляет отдельным сообщением кнопки: `[Перегенерить]` `[Изменить тему]` `[Опубликовать в Instagram]` (последняя — заглушка пока)

### 7. Команды бота (`bot/commands/*.js`)

| Команда | Что делает |
|---|---|
| `/start` | Приветствие, краткое описание |
| `/help` | Список команд + примеры |
| `/topics` | Запускает topic-radar, возвращает топ-10 в виде нумерованного списка с кнопками `[Сделать карусель по этой теме]` |
| `/topics_ai` или `/topics_finance` | То же, но фильтр по нише |
| `/carousel <id_темы>` или `/carousel <текст темы>` | Генерит карусель по теме, рендерит, отправляет PNG-альбом |
| `/regen` | Перегенерирует последнюю карусель (другой текст, те же пресеты) |
| `/render <carousel_id>` | Если карусель есть в БД, но PNG нет — рендерит |

Используй `node-telegram-bot-api` или то, что уже стоит в моём скелете. Не меняй фреймворк без необходимости.

## Окружение (`.env.example`)

Создай файл `.env.example` со всеми ключами и пустыми значениями + комментариями:

```env
# Anthropic API — где взять: console.anthropic.com → API Keys
ANTHROPIC_API_KEY=

# Telegram Bot — где взять: @BotFather → /newbot
TELEGRAM_BOT_TOKEN=

# Опционально — глубокий поиск через Tavily (tavily.com)
TAVILY_API_KEY=

# Окружение
NODE_ENV=development
LOG_LEVEL=info

# ID разрешённых пользователей через запятую (чтобы только я мог пользоваться ботом)
ALLOWED_USER_IDS=
```

В `.gitignore` добавь `.env` и `output/` (если не добавлены).

## Что НЕ делать

- ❌ Не выдумывай новые пресеты — используй только 22 из `schemas.json`. Если у меня будет нужда в новом — скажу.
- ❌ Не редактируй `brand.css` — это единый источник истины бренда.
- ❌ Не правь `voice.md` — правила тона зафиксированы.
- ❌ Не используй localStorage / sessionStorage — только SQLite или файлы.
- ❌ Не публикуй ничего в Instagram автоматически в этой версии — только генерация и отправка PNG в Telegram.
- ❌ Не переписывай мой существующий скелет бота. Расширяй его.

## Тесты, которые я хочу видеть

Напиши минимум:

1. **`tests/mustache-renderer.test.js`** — берёт пример `examples/13-news-reaction.json` из скилла, рендерит, проверяет что результат содержит ожидаемые строки
2. **`tests/topic-radar.test.js`** — мок RSS, проверяет фильтрацию и сортировку
3. **`tests/carousel-generator.test.js`** — мок Anthropic API, проверяет что ответ парсится в валидный JSON и проходит валидацию по schemas.json

`package.json`:
```json
"scripts": {
  "test": "node --test tests/",
  "render": "node scripts/render.js",
  "start": "node bot/index.js",
  "dev": "node --watch bot/index.js"
}
```

## После того как закончишь

1. Запусти `npm test` — все тесты должны быть зелёные
2. Запусти `npm run render -- .claude/skills/pribytok-carousel/examples/full-carousel-fed-rate.json` — должен сгенерить тестовую карусель и положить PNG в `output/`
3. Покажи мне:
   - Список созданных/изменённых файлов
   - Команду для первого запуска бота
   - Что мне нужно вписать в `.env`
   - Любые edge-cases или ограничения, на которые наткнулся

## Если возникнут вопросы

Лучше задай мне 2–3 уточняющих вопроса В НАЧАЛЕ, чем построить не то и переделывать. Особенно:

- Какой у меня сейчас фреймворк бота? (telegraf, node-telegram-bot-api, grammy?)
- Где предпочитаю хранить данные — SQLite, JSON-файлы, что-то ещё?
- Нужна ли мульти-пользовательская поддержка или только для меня одного?

Начинай.
