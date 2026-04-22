from __future__ import annotations

import json

import structlog
from openai import AsyncOpenAI
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from config.settings import get_settings

from .models import SlideDeck, TokenUsage

log = structlog.get_logger(__name__)


class LLMClient:
    def __init__(self) -> None:
        s = get_settings()
        self._client = AsyncOpenAI(api_key=s.openai_api_key)
        self._model = s.openai_model

    async def generate_slides(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.7,
        max_output_tokens: int = 4000,
    ) -> tuple[SlideDeck, TokenUsage]:
        async for attempt in AsyncRetrying(
            stop=stop_after_attempt(3),
            wait=wait_exponential(multiplier=1, min=1, max=10),
            retry=retry_if_exception_type(Exception),
            reraise=True,
        ):
            with attempt:
                resp = await self._client.chat.completions.create(
                    model=self._model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=temperature,
                    max_tokens=max_output_tokens,
                    response_format={"type": "json_object"},
                )
                content = resp.choices[0].message.content or "{}"
                data = json.loads(content)
                deck = SlideDeck.model_validate(data)

                usage_obj = resp.usage
                cached = 0
                if usage_obj is not None:
                    details = getattr(usage_obj, "prompt_tokens_details", None)
                    if details is not None:
                        cached = getattr(details, "cached_tokens", 0) or 0
                usage = TokenUsage(
                    input_tokens=(usage_obj.prompt_tokens if usage_obj else 0),
                    output_tokens=(usage_obj.completion_tokens if usage_obj else 0),
                    cached_tokens=cached,
                )
                log.info(
                    "llm.call",
                    input_tokens=usage.input_tokens,
                    output_tokens=usage.output_tokens,
                    cached_tokens=usage.cached_tokens,
                    slides=len(deck.slides),
                )
                return deck, usage

        raise RuntimeError("unreachable")
