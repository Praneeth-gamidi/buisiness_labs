import asyncio
import json

import httpx

from agents.base import BaseAgent
from config import settings
from models import (
    CapabilityCheckOutput,
    ChunkingOutput,
    ProductCapabilityCheck,
)
from prompts_loader import load_prompt


class Task1CapabilityCheckerAgent(BaseAgent):
    """Calls Task 1 Brain HTTP API to see if requirements are already solved by built-in settings."""

    name = "checker"

    def __init__(self, brain_api_url: str | None = None, brain_api_key: str | None = None) -> None:
        super().__init__()
        self.brain_api_url = (brain_api_url or settings.brain.api_url).rstrip("/")
        self.brain_api_key = brain_api_key or settings.brain.api_key

    async def _query_brain(self, query: str) -> tuple[bool, list[dict[str, object]]]:
        headers = {"X-API-Key": self.brain_api_key}
        for attempt in range(3):
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.post(
                        f"{self.brain_api_url}/api/search",
                        headers=headers,
                        json={"query": query, "top_k": 3},
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        return True, list(data.get("results", []))
            except Exception:
                if attempt < 2:
                    await asyncio.sleep(0.3 * (2**attempt))
        return False, []

    async def run(self, chunked: ChunkingOutput) -> CapabilityCheckOutput:
        brain_reachable = False
        enriched: list[dict[str, object]] = []
        raw_checks: list[ProductCapabilityCheck] = []

        for req in chunked.requirements:
            ok, results = await self._query_brain(f"{req.title} {req.description}")
            if ok:
                brain_reachable = True

            top = results[0] if results else None
            top_score = float(top.get("score", 0.0)) if top else 0.0
            top_url = str(top.get("url", "")) if top else ""
            top_title = str(top.get("title", "")) if top else ""
            top_snippet = str(top.get("snippet", "")) if top else ""

            enriched.append(
                {
                    "requirement": req.model_dump(),
                    "brain_results": results,
                }
            )

            is_built_in = bool(top and top_score >= 0.45)
            approach = "built_in_setting" if is_built_in else "custom_development"
            evidence = (
                f"Matched Knowledge Brain article '{top_title}': {top_snippet[:180]}"
                if top
                else "No matching built-in setting found in Knowledge Brain."
            )
            savings_note = (
                "Solved via existing product configuration — avoids custom code."
                if is_built_in
                else "Requires custom development."
            )
            raw_checks.append(
                ProductCapabilityCheck(
                    requirement_id=req.id,
                    is_built_in=is_built_in,
                    solution_approach=approach,  # type: ignore[arg-type]
                    brain_evidence=evidence,
                    citation_url=top_url,
                    estimated_savings_note=savings_note,
                )
            )

        # Let Claude refine built_in vs hybrid vs custom when API key is configured
        if self.client is not None and enriched:
            tmpl = load_prompt("v1_check_task1")
            prompt = tmpl.render(requirements_with_brain_json=json.dumps(enriched, indent=2))
            parsed = await self.call_claude_json(
                role="check_task1",
                prompt_version=tmpl.version,
                prompt_text=prompt,
                schema=CapabilityCheckOutput,
            )
            if parsed and parsed.checks:
                return CapabilityCheckOutput(
                    brain_reachable=brain_reachable,
                    checks=parsed.checks,
                )

        return CapabilityCheckOutput(brain_reachable=brain_reachable, checks=raw_checks)
