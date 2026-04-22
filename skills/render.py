from __future__ import annotations

import base64
from pathlib import Path
from typing import Any, Literal

import httpx
import structlog

from config.settings import TMP_DIR, get_settings

log = structlog.get_logger(__name__)

RenderMode = Literal["preview", "final"]


# Per-preset primary image slot: when user attaches a photo to a slide,
# bot drops the base64 data URI into this field. Presets not listed here
# don't support single-photo injection (multi-image layouts).
PRIMARY_IMAGE_FIELD: dict[str, str] = {
    "01-cover-hero": "background_image",
    "08-split-photo": "photo",
    "09-full-bleed": "background_image",
    "10-chart-showcase": "chart_image",
    "15-x-quote": "avatar",
    "16-tg-repost": "channel_logo",
    "19-testimonial": "photo",
}


def _bytes_to_data_uri(data: bytes) -> str:
    mime = "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        mime = "image/png"
    elif data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        mime = "image/webp"
    encoded = base64.b64encode(data).decode("ascii")
    return f"data:{mime};base64,{encoded}"


class RenderSkill:
    """HTTP client around the Node renderer service."""

    def __init__(self, base_url: str | None = None, timeout: float = 90.0) -> None:
        self._base_url = (base_url or get_settings().renderer_url).rstrip("/")
        self._client: httpx.AsyncClient | None = None
        self._timeout = timeout

    async def start(self) -> None:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self._timeout)
            log.info("render.client_started", base_url=self._base_url)

    async def stop(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
            log.info("render.client_stopped")

    async def health(self) -> dict[str, Any]:
        assert self._client is not None
        r = await self._client.get(f"{self._base_url}/health")
        r.raise_for_status()
        return r.json()

    async def render(
        self,
        slides_payload: list[dict[str, Any]],
        mode: RenderMode,
        out_dir: Path | None = None,
    ) -> list[Path]:
        if self._client is None:
            await self.start()
        assert self._client is not None

        resp = await self._client.post(
            f"{self._base_url}/render/carousel",
            json={"slides": slides_payload, "mode": mode},
        )
        if resp.status_code >= 400:
            log.error("render.http_error", status=resp.status_code, body=resp.text[:300])
            resp.raise_for_status()
        data = resp.json()
        slides_out = data.get("slides", [])

        out_dir = out_dir or (TMP_DIR / f"render-{mode}")
        out_dir.mkdir(parents=True, exist_ok=True)
        paths: list[Path] = []
        for item in slides_out:
            n = int(item["n"])
            ext = "jpg" if item["mime"] == "image/jpeg" else "png"
            p = out_dir / f"slide_{n:02d}.{ext}"
            p.write_bytes(base64.b64decode(item["image_base64"]))
            paths.append(p)
        log.info(
            "render.done",
            mode=mode,
            slides=len(paths),
            duration_ms=data.get("duration_ms"),
        )
        return paths


def build_slides_payload(
    deck_slides: list[Any],
    images: dict[int, bytes] | None = None,
) -> list[dict[str, Any]]:
    """Convert SlideDeck.slides into the JSON payload for the Node renderer.
    Injects user-attached images into the preset's primary image field."""
    images = images or {}
    out: list[dict[str, Any]] = []
    for i, s in enumerate(deck_slides, start=1):
        data = dict(s.data or {})
        if i in images:
            field = PRIMARY_IMAGE_FIELD.get(s.preset_id)
            if field:
                data[field] = _bytes_to_data_uri(images[i])
        out.append({"preset_id": s.preset_id, "data": data})
    return out
