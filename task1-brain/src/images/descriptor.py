import asyncio
import base64
import hashlib
import time

import httpx
from anthropic import AsyncAnthropic

from config import settings
from model_logging.model_logger import model_logger
from prompts_loader import load_prompt


class ImageDescriptor:
    def __init__(self) -> None:
        self.provider = settings.get_active_provider()
        self.client = (
            AsyncAnthropic(api_key=settings.anthropic.api_key)
            if self.provider == "anthropic" and settings.anthropic.api_key
            else None
        )
        self.groq_api_key = settings.groq.api_key
        self.model_id = settings.get_model_id("vision", provider=self.provider)
        self.max_tokens = settings.get_model_max_tokens("vision", provider=self.provider)

    async def describe(self, image_url: str, context: str = "") -> str:
        """Describe an image using Claude Vision or Groq Vision with retries and telemetry logging."""
        if self.provider == "offline":
            return ""

        prompt_tmpl = load_prompt("v1_vision")
        prompt_text = prompt_tmpl.render(context=context or "Help center article screenshot")

        try:
            async with httpx.AsyncClient() as http_client:
                response = await http_client.get(image_url, timeout=30.0)
                if response.status_code != 200:
                    return ""
                image_data = response.content
                raw_type = response.headers.get("content-type", "image/jpeg").split(";")[0].strip()
        except Exception:
            return ""

        media_type = (
            raw_type
            if raw_type in {"image/jpeg", "image/png", "image/gif", "image/webp"}
            else "image/png"
        )
        encoded = base64.b64encode(image_data).decode("ascii")

        if self.provider == "groq" and self.groq_api_key:
            return await self._describe_with_groq(
                encoded=encoded,
                media_type=media_type,
                prompt_text=prompt_text,
                prompt_version=prompt_tmpl.version,
            )

        if not self.client:
            return ""

        for attempt in range(3):
            start = time.perf_counter()
            try:
                message = await self.client.messages.create(
                    model=self.model_id,
                    max_tokens=min(self.max_tokens, 512),
                    messages=[
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "image",
                                    "source": {
                                        "type": "base64",
                                        "media_type": media_type,  # type: ignore[typeddict-item]
                                        "data": encoded,
                                    },
                                },
                                {"type": "text", "text": prompt_text},
                            ],
                        }
                    ],
                )
                latency_ms = int((time.perf_counter() - start) * 1000)
                usage = getattr(message, "usage", None)
                await model_logger.log(
                    task="brain",
                    model_id=self.model_id,
                    prompt_version=prompt_tmpl.version,
                    prompt_tokens=int(getattr(usage, "input_tokens", 0) or 0),
                    completion_tokens=int(getattr(usage, "output_tokens", 0) or 0),
                    latency_ms=latency_ms,
                )
                first_block = message.content[0]
                return str(getattr(first_block, "text", "")).strip()
            except Exception:
                if attempt == 2:
                    return ""
                await asyncio.sleep(1.5 * (2**attempt))

        return ""

    async def _describe_with_groq(
        self,
        encoded: str,
        media_type: str,
        prompt_text: str,
        prompt_version: str,
    ) -> str:
        for attempt in range(3):
            start = time.perf_counter()
            try:
                async with httpx.AsyncClient(timeout=45.0) as http_client:
                    resp = await http_client.post(
                        f"{settings.groq.base_url.rstrip('/')}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {self.groq_api_key}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": self.model_id,
                            "max_tokens": min(self.max_tokens, 512),
                            "messages": [
                                {
                                    "role": "user",
                                    "content": [
                                        {"type": "text", "text": prompt_text},
                                        {
                                            "type": "image_url",
                                            "image_url": {"url": f"data:{media_type};base64,{encoded}"},
                                        },
                                    ],
                                }
                            ],
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                latency_ms = int((time.perf_counter() - start) * 1000)
                usage = data.get("usage", {})
                await model_logger.log(
                    task="brain",
                    model_id=self.model_id,
                    prompt_version=prompt_version,
                    prompt_tokens=int(usage.get("prompt_tokens", 0) or 0),
                    completion_tokens=int(usage.get("completion_tokens", 0) or 0),
                    latency_ms=latency_ms,
                )
                return str(data["choices"][0]["message"]["content"]).strip()
            except Exception:
                if attempt == 2:
                    return ""
                await asyncio.sleep(1.5 * (2**attempt))
        return ""

    def compute_hash(self, image_url: str) -> str:
        """Compute a deterministic hash for an image URL."""
        return hashlib.md5(image_url.encode("utf-8")).hexdigest()
