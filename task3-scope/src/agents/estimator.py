import json

from agents.base import BaseAgent
from config import settings
from models import (
    ProposalOutput,
    QuestionerOutput,
    ScopeDraftOutput,
    ScopeItem,
)
from prompts_loader import load_prompt


class EstimatorAndProposalAgent(BaseAgent):
    name = "estimator"

    async def run(
        self,
        client_name: str,
        draft: ScopeDraftOutput,
        questions: QuestionerOutput,
    ) -> ProposalOutput:
        rate_low, rate_high, min_hours = settings.get_rates()

        priced_items: list[ScopeItem] = []
        raw_low_hours = 0
        raw_high_hours = 0

        for item in draft.scope_items:
            h_low = max(1, item.hours_low)
            h_high = max(h_low, item.hours_high)
            p_low = round(h_low * rate_low, 2)
            p_high = round(h_high * rate_high, 2)
            raw_low_hours += h_low
            raw_high_hours += h_high
            priced_items.append(
                item.model_copy(
                    update={
                        "hours_low": h_low,
                        "hours_high": h_high,
                        "price_low": p_low,
                        "price_high": p_high,
                    }
                )
            )

        total_hours_low = max(min_hours, raw_low_hours) if priced_items else 0
        total_hours_high = max(total_hours_low, raw_high_hours) if priced_items else 0
        total_price_low = round(total_hours_low * rate_low, 2)
        total_price_high = round(total_hours_high * rate_high, 2)

        company_name = str(settings.tenant.get("name", "Business Labs"))
        proposal_data = {
            "client_name": client_name,
            "scope_items": [i.model_dump() for i in priced_items],
            "clarifying_questions": [q.model_dump() for q in questions.questions],
            "assumptions": draft.assumptions,
            "out_of_scope": draft.out_of_scope,
            "total_hours_low": total_hours_low,
            "total_hours_high": total_hours_high,
            "total_price_low": total_price_low,
            "total_price_high": total_price_high,
        }

        tmpl = load_prompt("v1_proposal")
        prompt = tmpl.render(
            company_name=company_name,
            proposal_data_json=json.dumps(proposal_data, indent=2),
        )
        markdown = await self.call_claude_text(
            role="proposal",
            prompt_version=tmpl.version,
            prompt_text=prompt,
        )
        if not markdown:
            markdown = self._fallback_markdown(
                company_name=company_name,
                client_name=client_name,
                items=priced_items,
                questions=questions,
                assumptions=draft.assumptions,
                out_of_scope=draft.out_of_scope,
                total_hours_low=total_hours_low,
                total_hours_high=total_hours_high,
                total_price_low=total_price_low,
                total_price_high=total_price_high,
            )

        return ProposalOutput(
            scope_items=priced_items,
            clarifying_questions=questions.questions,
            assumptions=draft.assumptions,
            out_of_scope=draft.out_of_scope,
            total_hours_low=total_hours_low,
            total_hours_high=total_hours_high,
            total_price_low=total_price_low,
            total_price_high=total_price_high,
            proposal_markdown=markdown,
        )

    @staticmethod
    def _fallback_markdown(
        company_name: str,
        client_name: str,
        items: list[ScopeItem],
        questions: QuestionerOutput,
        assumptions: list[str],
        out_of_scope: list[str],
        total_hours_low: int,
        total_hours_high: int,
        total_price_low: float,
        total_price_high: float,
    ) -> str:
        built_in = [i for i in items if i.implementation_type == "built_in_config"]
        custom = [i for i in items if i.implementation_type != "built_in_config"]

        lines = [
            f"# Project Scope & Proposal — {client_name}",
            f"*Prepared by {company_name} (Pending Human Consultant Approval)*",
            "",
            "## Executive Summary",
            f"- **Total Estimated Effort:** {total_hours_low}–{total_hours_high} hours",
            f"- **Estimated Investment:** ${total_price_low:,.2f} – ${total_price_high:,.2f}",
            f"- **Built-in Configuration Items (Cost Savers):** {len(built_in)} items",
            f"- **Custom Engineering Items:** {len(custom)} items",
            "",
            "## Scope & Task Breakdown",
        ]
        for item in items:
            tag = "Built-in Setting" if item.implementation_type == "built_in_config" else "Custom Dev"
            cite = f" ([Brain ref]({item.brain_citation}))" if item.brain_citation else ""
            lines.append(
                f"- **{item.id} — {item.title}** [{tag}]: {item.hours_low}–{item.hours_high} hrs "
                f"(${item.price_low:,.0f}–${item.price_high:,.0f}){cite}  \n  {item.description}"
            )

        if questions.questions:
            lines.extend(["", "## Clarifying Questions Before Kickoff"])
            for q in questions.questions:
                lines.append(f"- **[{q.requirement_id}]** {q.question} *(Why: {q.why_it_matters})*")

        lines.extend(["", "## Assumptions"])
        for a in assumptions:
            lines.append(f"- {a}")

        lines.extend(["", "## Explicitly Out of Scope"])
        for o in out_of_scope:
            lines.append(f"- {o}")

        return "\n".join(lines)
