const DEFAULT_KICKERS = {
  '07-cta': 'ФИНАЛЬНЫЙ ВЫВОД',
  '13-news-reaction': 'НОВОСТЬ ДНЯ',
  '15-x-quote': 'X · ЦИТАТА ДНЯ',
  '16-tg-repost': 'КАНАЛ · РАЗБОР ПОСТА',
  '19-testimonial': 'ОТЗЫВ УЧЕНИКА',
};

function preprocess(presetId, data) {
  const out = { ...data };

  if (out.logo === undefined || out.logo === null || out.logo === '') {
    out.logo = 'PRIBYTOK';
  }
  if (!out.kicker && DEFAULT_KICKERS[presetId]) {
    out.kicker = DEFAULT_KICKERS[presetId];
  }

  if (presetId === '20-timeline' && Array.isArray(out.marks)) {
    out.marks = out.marks.map((m) => ({ ...m, future: m.status === 'future' }));
  }

  if (presetId === '17-before-after') {
    if (out.before && !out.before.label) out.before = { ...out.before, label: 'Было' };
    if (out.after && !out.after.label) out.after = { ...out.after, label: 'Стало' };
  }

  return out;
}

module.exports = { preprocess };
