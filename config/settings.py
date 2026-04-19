from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"
TEMPLATES_DIR = ROOT / "templates"
ASSETS_DIR = ROOT / "assets"
TMP_DIR = ROOT / "tmp"

# Local .env must win over pre-existing shell/system env vars
# (e.g. stale OPENAI_API_KEY set globally on the user's machine).
load_dotenv(ROOT / ".env", override=True)


class Settings(BaseSettings):
    telegram_bot_token: str = Field(..., alias="TELEGRAM_BOT_TOKEN")
    openai_api_key: str = Field(..., alias="OPENAI_API_KEY")
    openai_model: str = Field("gpt-4o-mini", alias="OPENAI_MODEL")
    allowed_user_ids: str = Field("", alias="ALLOWED_USER_IDS")
    owner_user_id: str = Field("", alias="OWNER_USER_ID")
    log_level: str = Field("INFO", alias="LOG_LEVEL")
    session_ttl_seconds: int = Field(1800, alias="SESSION_TTL_SECONDS")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_ids(self) -> set[int]:
        return {int(x) for x in self.allowed_user_ids.split(",") if x.strip().isdigit()}

    @property
    def owner_id(self) -> int | None:
        return int(self.owner_user_id) if self.owner_user_id.strip().isdigit() else None


def load_brand_config() -> dict[str, Any]:
    path = CONFIG_DIR / "brand_config.yaml"
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_system_prompt_template() -> str:
    path = CONFIG_DIR / "prompts" / "system_template.md"
    return path.read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


class BrandConfig:
    """Mutable wrapper so `/reload` can swap values without restarting the bot."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = load_brand_config()
        self._system_template: str = load_system_prompt_template()

    @property
    def data(self) -> dict[str, Any]:
        return self._data

    @property
    def system_template(self) -> str:
        return self._system_template

    def reload(self) -> None:
        self._data = load_brand_config()
        self._system_template = load_system_prompt_template()

    # ---- presets ---------------------------------------------------------
    def presets(self) -> dict[str, Any]:
        return self._data.get("presets", {}) or {}

    def preset_names(self) -> list[str]:
        return [n for n in self.presets().keys() if n != "default"]

    def default_preset_name(self) -> str:
        return str(self.presets().get("default", "standard"))

    def resolve_preset(self, name: str | None) -> dict[str, Any]:
        """Return {limits, target_slides, tone_hint, name, label}. Unknown -> default."""
        presets = self.presets()
        chosen = name if name in presets and name != "default" else self.default_preset_name()
        p = presets.get(chosen) or {}
        base_limits = dict(self._data.get("content_limits", {}))
        for k, v in (p.get("limits") or {}).items():
            base_limits[k] = v
        target = int(p.get("target_slides", base_limits.get("target_slides_default", 6)))
        base_limits["target_slides_default"] = target
        return {
            "name": chosen,
            "label": str(p.get("label", chosen)),
            "description": str(p.get("description", "")),
            "limits": base_limits,
            "target_slides": target,
            "tone_hint": str(p.get("tone_hint", "")),
        }

    # ---- themes ----------------------------------------------------------
    def themes(self) -> dict[str, Any]:
        return self._data.get("themes", {}) or {}

    def default_theme(self) -> str:
        return str(self.themes().get("default", "classic"))

    def theme_order(self) -> list[str]:
        order = self.themes().get("order") or []
        return [t for t in order if t in self.themes()]

    def resolve_theme(self, name: str | None) -> dict[str, Any]:
        """Return {name, label, description, template_dir, frame, chrome, bg}.
        Unknown theme -> default.
        """
        themes = self.themes()
        chosen = name if name in themes and name not in ("default", "order") else self.default_theme()
        t = themes.get(chosen) or {}
        return {
            "name": chosen,
            "label": str(t.get("label", chosen)),
            "description": str(t.get("description", "")),
            "template_dir": str(t.get("template_dir", "")),
            "frame": str(t.get("frame", "")),
            "chrome": str(t.get("chrome", "")),
            "bg": str(t.get("bg", "")),
        }


BRAND = BrandConfig()
