import json

from agents.base import BaseAgent
from models import ChunkingOutput, ClarifyingQuestion, QuestionerOutput
from prompts_loader import load_prompt


class ClarifyingQuestionerAgent(BaseAgent):
    name = "questioner"

    async def run(self, chunked: ChunkingOutput) -> QuestionerOutput:
        if not chunked.requirements:
            return QuestionerOutput(questions=[])

        tmpl = load_prompt("v1_questions")
        prompt = tmpl.render(
            requirements_json=json.dumps(
                [r.model_dump() for r in chunked.requirements], indent=2
            )
        )
        parsed = await self.call_claude_json(
            role="questions",
            prompt_version=tmpl.version,
            prompt_text=prompt,
            schema=QuestionerOutput,
        )
        if parsed and parsed.questions:
            return parsed

        return self._heuristic_questions(chunked)

    def _heuristic_questions(self, chunked: ChunkingOutput) -> QuestionerOutput:
        questions: list[ClarifyingQuestion] = []
        for req in chunked.requirements:
            low = req.description.lower()
            if req.ambiguity_level == "vague" or "better" in low or "improve" in low:
                questions.append(
                    ClarifyingQuestion(
                        requirement_id=req.id,
                        question=(
                            f'For "{req.title}", what exact criteria define success '
                            "(e.g., which fields, layout, or latency target)?"
                        ),
                        why_it_matters="Distinguishes a 2-hour built-in setting tweak from a 20-hour custom rebuild.",
                    )
                )
            elif req.category == "integration":
                questions.append(
                    ClarifyingQuestion(
                        requirement_id=req.id,
                        question=(
                            f'For "{req.title}", which events should trigger the sync and is it one-way or two-way?'
                        ),
                        why_it_matters="Two-way sync and retry queues double integration testing effort.",
                    )
                )
            elif req.category == "migration":
                questions.append(
                    ClarifyingQuestion(
                        requirement_id=req.id,
                        question=(
                            f'For "{req.title}", how many records are involved and do old URLs require 301 redirects?'
                        ),
                        why_it_matters="Large datasets and SEO redirects require batch validation scripts.",
                    )
                )
        return QuestionerOutput(questions=questions)
