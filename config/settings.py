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
TMP_DIR = ROOT / "tmp"

_DEFAULT_SKILL_DIR = ROOT / "pribytok-carousel-skill" / "pribytok-carousel"

# Local .env must win over pre-existing shell/system env vars.
load_dotenv(ROOT / ".env", override=True)


class Settings(BaseSettings):
    telegram_bot_token: str = Field(..., alias="TELEGRAM_BOT_TOKEN")
    openai_api_key: str = Field(..., alias="OPENAI_API_KEY")
    openai_model: str = Field("gpt-4o-mini", alias="OPENAI_MODEL")
    allowed_user_ids: str = Field("", alias="ALLOWED_USER_IDS")
    owner_user_id: str = Field("", alias="OWNER_USER_ID")
    log_level: str = Field("INFO", alias="LOG_LEVEL")
    session_ttl_seconds: int = Field(1800, alias="SESSION_TTL_SECONDS")
    renderer_url: str = Field("http://localhost:3000", alias="RENDERER_URL")
    skill_dir: str = Field(str(_DEFAULT_SKILL_DIR), alias="SKILL_DIR")

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def allowed_ids(self) -> set[int]:
        return {int(x) for x in self.allowed_user_ids.split(",") if x.strip().isdigit()}

    @property
    def owner_id(self) -> int | None:
        return int(self.owner_user_id) if self.owner_user_id.strip().isdigit() else None

    @property
    def skill_path(self) -> Path:
        return Path(self.skill_dir)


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

    # ---- formats --------------------------------------------------------
    def formats(self) -> dict[str, Any]:
        return self._data.get("formats", {}) or {}

    def default_format(self) -> str:
        return str(self.formats().get("default", "auto"))

    def format_order(self) -> list[str]:
        order = self.formats().get("order") or []
        return [f for f in order if f in self.formats()]

    def resolve_format(self, name: str | None) -> dict[str, Any]:
        """Return {name, label, description, allowed_presets, suggested_sequence, target_slides, hint}."""
        fmts = self.formats()
        chosen = (
            name
            if name in fmts and name not in ("default", "order")
            else self.default_format()
        )
        f = fmts.get(chosen) or {}
        return {
            "name": chosen,
            "label": str(f.get("label", chosen)),
            "description": str(f.get("description", "")),
            "allowed_presets": list(f.get("allowed_presets") or []),
            "suggested_sequence": list(f.get("suggested_sequence") or []),
            "target_slides": int(f.get("target_slides", 7)),
            "hint": str(f.get("hint", "")),
        }

    # ---- limits & llm ---------------------------------------------------
    def input_limits(self) -> tuple[int, int]:
        il = self._data.get("input_limits", {}) or {}
        return int(il.get("min_chars", 200)), int(il.get("max_chars", 5000))

    def carousel_limits(self) -> tuple[int, int]:
        cl = self._data.get("carousel_limits", {}) or {}
        return int(cl.get("min_slides", 3)), int(cl.get("max_slides", 10))

    def llm_settings(self) -> dict[str, Any]:
        return self._data.get("llm", {}) or {}

    def renderer_default_mode(self) -> str:
        r = self._data.get("renderer", {}) or {}
        return str(r.get("mode_default", "preview"))


BRAND = BrandConfig()
