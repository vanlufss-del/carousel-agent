# PRIBYTOK Carousel · Claude Code Skill

Скилл для Claude Code, который генерирует Instagram-карусели в фирменной системе бренда PRIBYTOK. От темы до готовых HTML-слайдов 1080×1350 в одном промпте.

## Установка

```bash
# В корне твоего Claude Code проекта
mkdir -p .claude/skills
cp -r path/to/pribytok-carousel .claude/skills/

# Проверь структуру
.claude/skills/pribytok-carousel/
├── SKILL.md
├── brand/
├── presets/
├── schemas/
├── examples/
└── README.md
```

После этого Claude Code автоматически подхватит скилл при запросах вроде «сделай карусель про X».

## Quick start

Открой Claude Code в проекте и пиши:

```
Сделай карусель из 6 слайдов: ФРС оставила ставку. 
Заверни в стиль PRIBYTOK.
```

Что произойдёт:
1. Claude прочитает SKILL.md и поймёт workflow
2. Выберет пресеты под структуру (cover → новость → разбор → CTA)
3. Откроет schemas.json, заполнит данные по схеме
4. Подставит в шаблоны из `presets/`
5. Сложит HTML-файлы в `output/2026-04-21-fed-rate/`
6. Покажет тебе превью

Остаётся открыть HTML в браузере или прогнать через `render.js` (Puppeteer) для PNG-экспорта в Instagram.

## Что внутри

- **`SKILL.md`** — главный файл с workflow и каталогом пресетов
- **`brand/brand.css`** — все CSS-токены и базовые классы (~600 строк, не редактировать без необходимости)
- **`brand/voice.md`** — гайд по тону голоса PRIBYTOK
- **`schemas/schemas.json`** — JSON Schema для всех 22 пресетов с ограничениями полей
- **`presets/*.html`** — HTML-шаблоны с {{handlebars}}-плейсхолдерами
- **`examples/*.json`** — примеры заполненных данных

## Что готово сейчас (v1.0)

- ✅ SKILL.md с workflow и таблицей выбора пресета
- ✅ brand.css со всеми стилями для 22 пресетов
- ✅ voice.md с правилами тона
- ✅ schemas.json со всеми 22 схемами
- ✅ 3 ключевых шаблона: 07-cta, 13-news-reaction, 18-kpi-hero
- ✅ Пример данных для 13-news-reaction

## Что нужно доделать

1. **Остальные 19 шаблонов** в `presets/` — по той же схеме, что три готовых (handlebars + классы из brand.css). Можно попросить Claude: «добавь шаблон 04-compare-bad-good по образцу 13-news-reaction».
2. **Положить лого** в `brand/logo.png` (исходник у тебя уже есть).
3. **Подключить шаблонизатор** — Mustache/Handlebars/Liquid (для рендера {{плейсхолдеров}}).
4. **`scripts/render.js`** — Puppeteer-скрипт, который из `{preset, data}` делает PNG 1080×1350.
5. **Интеграция с телеграм-ботом** — отдельный слой поверх скилла.

## Как добавить новый пресет

1. Спроектируй HTML-блок в `catalog.html` (использовать существующие классы из brand.css)
2. Опиши JSON Schema в `schemas/schemas.json`
3. Сохрани шаблон с {{плейсхолдерами}} в `presets/NN-slug.html`
4. Добавь строку в таблицу выбора в SKILL.md
5. Положи пример в `examples/NN-slug.json`

## Лицензия

Личный пользовательский скилл. Бренд-ассеты PRIBYTOK принадлежат владельцу.
