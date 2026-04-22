from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from config.settings import BRAND


def approval_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Ok", callback_data="approve"),
                InlineKeyboardButton(text="✏️ Правки", callback_data="edit"),
            ],
            [
                InlineKeyboardButton(text="🔄 Другой формат", callback_data="format:open"),
                InlineKeyboardButton(text="✖ Отмена", callback_data="cancel"),
            ],
        ]
    )


def format_kb(current: str) -> InlineKeyboardMarkup:
    rows: list[list[InlineKeyboardButton]] = []
    for name in BRAND.format_order():
        f = BRAND.resolve_format(name)
        mark = "• " if name == current else ""
        rows.append([
            InlineKeyboardButton(
                text=f"{mark}{f['label']}",
                callback_data=f"format:{name}",
            )
        ])
    rows.append([InlineKeyboardButton(text="Закрыть", callback_data="format:close")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
