import asyncio
import json
import time
from typing import TypeVar

import httpx
from anthropic import AsyncAnthropic
from pydantic import BaseModel

from config import settings
from model_logging.model_logger import log_model_call

T = TypeVar("T", bound=BaseModel)


class BaseAgent:
    """Shared base class for Task 3 specialist agents with Anthropic/Groq support, retries, and validation."""

    name: str = "base"

    def __init__(self) -> None:
        self.provider = settings.get_active_provider()
        self.client = (
            AsyncAnthropic(api_key=settings.anthropic.api_key)
            if self.provider == "anthropic" and settings.anthropic.api_key
            else None
        )
        self.groq_api_key = settings.groq.api_key

    @staticmethod
    def extract_json(raw: str) -> object:
        text = raw.strip()
        if "```" in text:
            parts = text.split("```")
            for part in parts:
                cleaned = part.strip()
                if cleaned.startswith("json"):
                    cleaned = cleaned[4:].strip()
                if cleaned.startswith("{") or cleaned.startswith("["):
                    text = cleaned
                    break
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end < start:
            raise ValueError("No JSON object found in agent output")
        return json.loads(text[start : end + 1])

    async def _call_raw_text(
        self,
        role: str,
        prompt_version: str,
        prompt_text: str,
        max_tokens_cap: int,
    ) -> str | None:
        if self.client is None and not (self.provider == "groq" and self.groq_api_key):
            return None

        active = "anthropic" if self.client is not None else "groq"
        model_id = settings.get_model_id(role, provider=active)
        max_tokens = min(settings.get_model_max_tokens(role, provider=active), max_tokens_cap)

        if active == "anthropic" and self.client is not None:
            started = time.perf_counter()
            msg = await self.client.messages.create(
                model=model_id,
                max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt_text}],
            )
            latency_ms = int((time.perf_counter() - started) * 1000)
            usage = getattr(msg, "usage", None)
            await log_model_call(
                model_id=model_id,
                prompt_version=prompt_version,
                prompt_tokens=int(getattr(usage, "input_tokens", 0) or 0),
                completion_tokens=int(getattr(usage, "output_tokens", 0) or 0),
                latency_ms=latency_ms,
            )
            return str(getattr(msg.content[0], "text", "")).strip()

        started = time.perf_counter()
        async with httpx.AsyncClient(timeout=45.0) as http_client:
            resp = await http_client.post(
                f"{settings.groq.base_url.rstrip('/')}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.groq_api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model_id,
                    "max_tokens": max_tokens,
                    "temperature": 0.2,
                    "messages": [{"role": "user", "content": prompt_text}],
                },
            )
            resp.raise_for_status()
            data = resp.json()
        latency_ms = int((time.perf_counter() - started) * 1000)
        usage = data.get("usage", {})
        await log_model_call(
            model_id=model_id,
            prompt_version=prompt_version,
            prompt_tokens=int(usage.get("prompt_tokens", 0) or 0),
            completion_tokens=int(usage.get("completion_tokens", 0) or 0),
            latency_ms=latency_ms,
        )
        return str(data["choices"][0]["message"]["content"]).strip()

    async def call_claude_json(
        self,
        role: str,
        prompt_version: str,
        prompt_text: str,
        schema: type[T],
        max_attempts: int = 3,
    ) -> T | None:
        if self.client is None and not (self.provider == "groq" and self.groq_api_key):
            return None

        for attempt in range(max_attempts):
            try:
                raw = await self._call_raw_text(role, prompt_version, prompt_text, 2048)
                if raw is None:
                    return None
                data = self.extract_json(raw)
                return schema.model_validate(data)
            except Exception:
                if attempt < max_attempts - 1:
                    await asyncio.sleep(0.5 * (2**attempt))
        return None

    async def call_claude_text(
        self,
        role: str,
        prompt_version: str,
        prompt_text: str,
        max_attempts: int = 3,
    ) -> str | None:
        if self.client is None and not (self.provider == "groq" and self.groq_api_key):
            return None

        for attempt in range(max_attempts):
            try:
                return await self._call_raw_text(role, prompt_version, prompt_text, 2500)
            except Exception:
                if attempt < max_attempts - 1:
                    await asyncio.sleep(0.5 * (2**attempt))
        return None
