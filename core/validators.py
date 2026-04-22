from __future__ import annotations

from config.settings import BRAND


def validate_input_text(text: str) -> tuple[bool, str]:
    stripped = text.strip()
    lo, hi = BRAND.input_limits()
    if len(stripped) < lo:
        return False, (
            f"Текст слишком короткий. Минимум {lo} символов — иначе нечего "
            "разбивать на слайды."
        )
    if len(stripped) > hi:
        return False, f"Текст слишком длинный. Сократи до {hi} символов."
    return True, ""
