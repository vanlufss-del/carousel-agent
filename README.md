# carousel_agent

Telegram-бот, который превращает текстовую заметку в Instagram-карусель 1080×1350 в стиле PRIBYTOK (dark + gold).

## Флоу

```
текст → LLM (gpt-4o-mini, structured output) → slides JSON
      → Jinja2 (4 шаблона: hook/quote/list/cta)
      → Playwright превью 540×675
      → Telegram: альбом + кнопки [✅ Ok] [✏️ Правки]
        ├─ Ok      → финал 1080×1350 → альбом
        └─ Правки  → текстовая инструкция → перегенерация
```

## Быстрый старт (локально)

```bash
cp .env.example .env           # заполнить TELEGRAM_BOT_TOKEN и OPENAI_API_KEY
pip install -e .
playwright install chromium
python -m bot.main
```

Python 3.11+. Playwright тянет Chromium при `playwright install chromium`.

## Docker

```bash
cp .env.example .env
docker compose up -d --build
```

Образ наследуется от `mcr.microsoft.com/playwright/python` — Chromium уже внутри. `brand_config.yaml` и `assets/` монтируются как volume, чтобы править без пересборки (`/reload` в боте подхватит).

## Структура

```
bot/           aiogram: FSM, handlers, keyboards
orchestrator/  session store + pipeline (content → template → render)
skills/        content (LLM), template (Jinja2), render (Playwright persistent)
core/          pydantic models, validators, cache, openai client
templates/     shared/base.html, shared/styles.css, hook/quote/list/cta.html
config/        brand_config.yaml, prompts/system_template.md, settings.py
assets/img/    logo + background (взяты из pribytok_constructor)
tests/         smoke-test шаблонов (без LLM/Playwright)
```

## Команды бота

| Команда  | Кто  | Что делает |
|----------|------|------------|
| `/start` | все  | сброс сессии, приветствие |
| `/help`  | все  | описание флоу |
| `/cancel`| все  | сбросить текущую сессию |
| `/reload`| owner| перечитать brand_config.yaml и system_template.md |

`OWNER_USER_ID` и опциональный allow-list `ALLOWED_USER_IDS` — через `.env`.

## Что поменять под другой бренд

Всё в `config/brand_config.yaml`: цвета, шрифты, имя бренда, лимиты символов, тон voice. Дальше — `/reload`.

Если нужен радикально другой вид — правь `templates/shared/styles.css` (это один файл на всё). Структура блоков (hook/quote/list/cta) устойчива.

## Smoke-test шаблонов (без LLM и без Playwright)

```bash
python tests/test_templates_smoke.py   # напишет HTML слайдов в tmp/smoke_html/
pytest tests/                          # минимальный ассерт на рендер
```

Открой `tmp/smoke_html/slide_01.html` в браузере — увидишь слайд без внешних запросов, кроме Google Fonts.

## Стоимость

~$0.001–0.003 на карусель на gpt-4o-mini (учтены 1–2 правки). Плата за системный промпт снижается на ~50% за счёт OpenAI prompt caching — промпт специально >1024 токенов.

## Ограничения MVP

- FSM и сессии — in-memory (живут до рестарта). Для прод-нагрузки подставить Redis-storage в `bot/main.py`.
- Один persistent Chromium на процесс. Для параллельных пользователей — ок, т.к. контексты изолированы, но при >5 RPS стоит поднять 2–3 воркера.
- Нет логирования в файл — structlog пишет JSON в stdout; пусть собирает docker/journald.
