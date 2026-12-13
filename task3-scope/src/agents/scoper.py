import json

from agents.base import BaseAgent
from config import settings
from models import (
    CapabilityCheckOutput,
    ChunkingOutput,
    QuestionerOutput,
    ScopeDraftOutput,
    ScopeItem,
)
from prompts_loader import load_prompt


class ScopeWriterAgent(BaseAgent):
    name = "scoper"

    async def run(
        self,
        chunked: ChunkingOutput,
        checks: CapabilityCheckOutput,
        questions: QuestionerOutput,
    ) -> ScopeDraftOutput:
        rate_low, rate_high, min_hours = settings.get_rates()
        check_by_id = {c.requirement_id: c for c in checks.checks}

        payload = {
            "requirements": [r.model_dump() for r in chunked.requirements],
            "capability_checks": [c.model_dump() for c in checks.checks],
            "open_questions": [q.model_dump() for q in questions.questions],
        }

        tmpl = load_prompt("v1_scope")
        prompt = tmpl.render(
            rate_low=str(int(rate_low)),
            rate_high=str(int(rate_high)),
            min_hours=str(min_hours),
            scoping_inputs_json=json.dumps(payload, indent=2),
        )
        parsed = await self.call_claude_json(
            role="scope",
            prompt_version=tmpl.version,
            prompt_text=prompt,
            schema=ScopeDraftOutput,
        )
        if parsed and parsed.scope_items:
            return parsed

        # Grounded deterministic fallback
        items: list[ScopeItem] = []
        for idx, req in enumerate(chunked.requirements, start=1):
            chk = check_by_id.get(req.id)
            is_built_in = bool(chk and chk.is_built_in)
            impl_type = "built_in_config" if is_built_in else "custom_code"
            if is_built_in:
                h_low, h_high = 1, 3
            elif req.category in {"migration", "integration"}:
                h_low, h_high = 12, 20
            elif req.ambiguity_level == "vague":
                h_low, h_high = 8, 16
            else:
                h_low, h_high = 6, 12

            items.append(
                ScopeItem(
                    id=f"SCOPE-{idx}",
                    title=req.title,
                    description=(
                        f"{req.description} ({chk.brain_evidence})"
                        if chk and chk.is_built_in
                        else req.description
                    ),
                    implementation_type=impl_type,  # type: ignore[arg-type]
                    hours_low=h_low,
                    hours_high=h_high,
                    brain_citation=chk.citation_url if chk and chk.citation_url else None,
                )
            )

        assumptions = [
            "Client provides staging access and timely answers to open clarifying questions.",
            "Built-in product settings will be configured prior to writing any custom code.",
            "Third-party API credentials (Stripe, Google Maps, Zapier, etc.) are supplied by the client.",
        ]
        out_of_scope = [
            "Data entry or manual content rewriting beyond automated CSV/API import",
            "Native iOS/Android App Store submission unless explicitly quoted as a separate item",
            "Ongoing post-launch hosting or 24/7 SRE retainer",
        ]
        return ScopeDraftOutput(
            scope_items=items,
            assumptions=assumptions,
            out_of_scope=out_of_scope,
        )
