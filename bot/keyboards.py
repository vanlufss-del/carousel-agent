from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from config.settings import BRAND


def approval_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Ok", callback_data="approve"),
                InlineKeyboardButton(text="✏️ Правки", callback_data="edit"),
            ],
            [InlineKeyboardButton(text="✖ Отмена", callback_data="cancel")],
        ]
    )


def theme_kb(current: str) -> InlineKeyboardMarkup:
    rows = []
    for i, name in enumerate(BRAND.theme_order(), start=1):
        t = BRAND.resolve_theme(name)
        mark = "• " if name == current else ""
        rows.append([InlineKeyboardButton(
            text=f"{i}. {mark}{t['label']}",
            callback_data=f"theme:{name}",
        )])
    rows.append([InlineKeyboardButton(text="Закрыть", callback_data="theme:close")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
