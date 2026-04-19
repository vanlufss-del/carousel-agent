from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Literal

import structlog
from playwright.async_api import Browser, async_playwright

from config.settings import BRAND, ROOT, TMP_DIR

log = structlog.get_logger(__name__)

RenderMode = Literal["preview", "final"]


class RenderSkill:
    """Persistent Chromium browser. Starts once on bot startup, reused for every carousel."""

    def __init__(self) -> None:
        self._playwright = None
        self._browser: Browser | None = None
        self._lock = asyncio.Lock()

    async def start(self) -> None:
        async with self._lock:
            if self._browser is not None:
                return
            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.launch(
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
            log.info("render.browser_started")

    async def stop(self) -> None:
        async with self._lock:
            if self._browser is not None:
                await self._browser.close()
                self._browser = None
            if self._playwright is not None:
                await self._playwright.stop()
                self._playwright = None
            log.info("render.browser_stopped")

    def _viewport(self, mode: RenderMode) -> tuple[int, int, float, int | None]:
        r = BRAND.data["render"][mode]
        return (
            int(r["width"]),
            int(r["height"]),
            float(r["scale"]),
            int(r.get("quality")) if "quality" in r else None,
        )

    async def render(
        self,
        html_per_slide: list[str],
        mode: RenderMode,
        out_dir: Path | None = None,
    ) -> list[Path]:
        if self._browser is None:
            await self.start()
        assert self._browser is not None

        width, height, scale, quality = self._viewport(mode)
        out_dir = out_dir or (TMP_DIR / f"render-{mode}")
        out_dir.mkdir(parents=True, exist_ok=True)

        context = await self._browser.new_context(
            viewport={"width": width, "height": height},
            device_scale_factor=scale,
            base_url=f"file://{ROOT}/",
        )
        results: list[Path] = []
        try:
            timeout_ms = int(BRAND.data["render"].get("timeout_ms", 30000))
            max_retries = int(BRAND.data["render"].get("max_retries", 1))

            for i, html in enumerate(html_per_slide, start=1):
                out_path = out_dir / f"slide_{i:02d}.png"
                attempt = 0
                last_err: Exception | None = None
                while attempt <= max_retries:
                    page = await context.new_page()
                    try:
                        await page.set_content(
                            html, wait_until="networkidle", timeout=timeout_ms
                        )
                        shot_args: dict = {"path": str(out_path), "full_page": False}
                        if mode == "preview" and quality is not None:
                            shot_args["type"] = "jpeg"
                            shot_args["quality"] = quality
                            out_path = out_path.with_suffix(".jpg")
                            shot_args["path"] = str(out_path)
                        else:
                            shot_args["type"] = "png"
                        await page.screenshot(**shot_args)
                        results.append(out_path)
                        last_err = None
                        break
                    except Exception as e:  # noqa: BLE001
                        last_err = e
                        log.warning(
                            "render.slide_failed",
                            slide=i,
                            attempt=attempt,
                            error=str(e),
                        )
                        attempt += 1
                    finally:
                        await page.close()
                if last_err is not None:
                    raise last_err
        finally:
            await context.close()

        log.info("render.done", mode=mode, slides=len(results))
        return results
