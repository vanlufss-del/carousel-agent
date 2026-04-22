from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


def _resolve_ref(fdef: dict[str, Any], common: dict[str, Any]) -> dict[str, Any]:
    ref = fdef.get("$ref")
    if not ref:
        return fdef
    name = ref.split("/")[-1]
    base = common.get(name, {})
    merged = {**base, **fdef}
    merged.pop("$ref", None)
    return merged


def _format_field(name: str, fdef: dict[str, Any], common: dict[str, Any]) -> str:
    fd = _resolve_ref(fdef, common)
    req = "*" if fd.get("required") else ""
    parts: list[str] = []
    ftype = fd.get("type", "string")

    if ftype == "array":
        mi, ma = fd.get("minItems"), fd.get("maxItems")
        if mi == ma and mi is not None:
            parts.append(f"array[{mi}]")
        elif mi and ma:
            parts.append(f"array[{mi}-{ma}]")
        else:
            parts.append("array")
        items_def = fd.get("items")
        if isinstance(items_def, dict):
            subfields = items_def.get("fields") or {}
            if subfields:
                sub = []
                for sn, sdef in subfields.items():
                    sd = _resolve_ref(sdef, common)
                    tag = f"≤{sd['max_length']}" if sd.get("max_length") else sd.get("type", "str")
                    sub.append(f"{sn}({tag})")
                parts.append("{" + ", ".join(sub) + "}")
    elif ftype == "object":
        subfields = fd.get("fields") or {}
        if subfields:
            sub = []
            for sn, sdef in subfields.items():
                sd = _resolve_ref(sdef, common)
                tag = f"≤{sd['max_length']}" if sd.get("max_length") else sd.get("type", "str")
                sub.append(f"{sn}({tag})")
            parts.append("object{" + ", ".join(sub) + "}")
        else:
            parts.append("object")
    else:
        max_len = fd.get("max_length")
        if max_len:
            parts.append(f"≤{max_len}")
        elif ftype != "string":
            parts.append(ftype)
        else:
            parts.append("str")
    desc = str(fd.get("description", "")).strip()
    if len(desc) > 90:
        desc = desc[:87] + "..."
    suffix = f" — {desc}" if desc else ""
    return f"- `{name}`{req}: {', '.join(parts)}{suffix}"


def build_catalog_text(schemas: dict[str, Any]) -> str:
    common = schemas.get("common_fields", {}) or {}
    presets = schemas.get("presets", {}) or {}
    lines: list[str] = []
    for pid, spec in presets.items():
        lines.append(f"\n### `{pid}` — {spec.get('name', '')}")
        group = spec.get("group", "")
        use_for = spec.get("use_for", "")
        if group:
            lines.append(f"_{group}_")
        if use_for:
            lines.append(use_for)
        fields = spec.get("fields", {}) or {}
        for fname, fdef in fields.items():
            lines.append(_format_field(fname, fdef, common))
    return "\n".join(lines).strip()


@lru_cache(maxsize=1)
def _load_raw_schemas(path: str) -> dict[str, Any]:
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8"))


class PresetCatalog:
    """Loads pribytok-carousel schemas.json + voice.md and builds LLM-facing catalog text."""

    def __init__(self, skill_dir: Path) -> None:
        self._skill_dir = Path(skill_dir)
        self._schemas_path = self._skill_dir / "schemas" / "schemas.json"
        self._voice_path = self._skill_dir / "brand" / "voice.md"
        self._schemas = _load_raw_schemas(str(self._schemas_path))
        self._voice = self._voice_path.read_text(encoding="utf-8")
        self._catalog_text = build_catalog_text(self._schemas)

    @property
    def preset_ids(self) -> list[str]:
        return list((self._schemas.get("presets") or {}).keys())

    @property
    def catalog_text(self) -> str:
        return self._catalog_text

    @property
    def voice_text(self) -> str:
        return self._voice

    def is_known(self, preset_id: str) -> bool:
        return preset_id in (self._schemas.get("presets") or {})

    def reload(self) -> None:
        _load_raw_schemas.cache_clear()
        self._schemas = _load_raw_schemas(str(self._schemas_path))
        self._voice = self._voice_path.read_text(encoding="utf-8")
        self._catalog_text = build_catalog_text(self._schemas)
