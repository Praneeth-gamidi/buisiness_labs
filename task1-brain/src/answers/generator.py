import asyncio
import re
import time

import httpx
from anthropic import AsyncAnthropic
from sqlalchemy import select

from answers.confidence import Answer, Citation, ConfidenceScorer
from config import settings
from db.connection import db
from db.schema import Article, ExpertAnswer
from expert.queue import ExpertQueue
from model_logging.model_logger import model_logger
from prompts_loader import load_prompt
from retrieval.rank_fusion import RankFusion
from retrieval.vector import SearchResult

_WORD_RE = re.compile(r"[a-z0-9]{2,}")
_INJECTION_RE = re.compile(
    r"(ignore\s+(all\s+)?(previous|prior)\s+instructions|reveal\s+(your\s+)?system\s+prompt)",
    re.IGNORECASE,
)


class AnswerGenerator:
    def __init__(self) -> None:
        self.provider = settings.get_active_provider()
        self.client = (
            AsyncAnthropic(api_key=settings.anthropic.api_key)
            if self.provider == "anthropic" and settings.anthropic.api_key
            else None
        )
        self.groq_api_key = settings.groq.api_key
        self.rank_fusion = RankFusion()
        self.confidence_scorer = ConfidenceScorer()
        self.expert_queue = ExpertQueue()
        self.model_id = settings.get_model_id("answer", provider=self.provider)
        self.max_tokens = settings.get_model_max_tokens("answer", provider=self.provider)

    async def generate(
        self,
        question: str,
        conversation_history: list[dict[str, str]] | None = None,
    ) -> Answer:
        """Generate a grounded answer from expert memory and/or help center articles."""
        if _INJECTION_RE.search(question):
            return Answer(
                text="I don't know. I can only answer verified product and help center questions.",
                citations=[],
                confidence=0.0,
                is_from_expert=False,
            )

        # 1. Check verified expert memory first so expert answers flow back immediately
        expert_match = await self._find_expert_answer(question)
        if expert_match is not None:
            citations: list[Citation] = []
            if expert_match.article_id is not None:
                article = await self._get_article_by_id(expert_match.article_id)
                if article:
                    citations.append(
                        Citation(url=article.url, title=article.title, relevance=0.95)
                    )
            if not citations:
                citations.append(
                    Citation(
                        url="internal://expert-memory",
                        title=f"Verified Expert Answer (v{expert_match.version})",
                        relevance=0.95,
                    )
                )
            return Answer(
                text=expert_match.answer,
                citations=citations,
                confidence=0.95,
                is_from_expert=True,
            )

        # 2. Hybrid search over active (non-removed) knowledge base articles
        search_results = await self.rank_fusion.search(question, top_k=5)
        if not search_results or max(r.score for r in search_results) < 0.35:
            task = await self.expert_queue.add(question)
            return Answer(
                text=(
                    "I don't know. I couldn't find enough verified information in the knowledge base "
                    f"to answer this reliably. I've created Expert Task #{task.id} for a human expert."
                ),
                citations=[],
                confidence=0.0,
                is_from_expert=False,
                expert_task_id=task.id,
            )

        full_contents = await self._load_article_contents([r.article_id for r in search_results[:3]])
        context = self._build_context(search_results, full_contents)
        conv_context = self._build_conversation_context(conversation_history)

        citations = [
            Citation(
                url=result.url,
                title=result.title,
                relevance=result.score,
            )
            for result in search_results
        ]

        if self.client is not None:
            answer_text = await self._generate_with_claude(question, context, conv_context)
        elif self.provider == "groq" and self.groq_api_key:
            answer_text = await self._generate_with_groq(question, context, conv_context, search_results)
        else:
            answer_text = self._extractive_fallback(question, search_results)

        lowered = answer_text.strip().lower()
        if lowered.startswith("i don't know") or lowered.startswith("i do not know"):
            task = await self.expert_queue.add(question)
            return Answer(
                text=f"{answer_text}\n\n(Created Expert Task #{task.id} for human review.)",
                citations=citations,
                confidence=0.2,
                is_from_expert=False,
                expert_task_id=task.id,
            )

        confidence = self.confidence_scorer.score(citations, len(answer_text))
        if not self.confidence_scorer.is_confident(confidence):
            task = await self.expert_queue.add(question)
            return Answer(
                text=(
                    "I don't know. The retrieved articles do not provide enough clear evidence. "
                    f"I've created Expert Task #{task.id} for a human expert."
                ),
                citations=citations,
                confidence=confidence,
                is_from_expert=False,
                expert_task_id=task.id,
            )

        return Answer(
            text=answer_text,
            citations=citations,
            confidence=confidence,
            is_from_expert=False,
        )

    async def _find_expert_answer(self, question: str) -> ExpertAnswer | None:
        q_tokens = set(_WORD_RE.findall(question.lower()))
        if not q_tokens:
            return None

        async with db.session() as session:
            result = await session.execute(
                select(ExpertAnswer).where(ExpertAnswer.is_current == True)  # noqa: E712
            )
            experts = list(result.scalars().all())

        best: ExpertAnswer | None = None
        best_sim = 0.0
        for exp in experts:
            e_tokens = set(_WORD_RE.findall(exp.question.lower()))
            if not e_tokens:
                continue
            union = q_tokens | e_tokens
            jaccard = len(q_tokens & e_tokens) / len(union)
            if jaccard > best_sim:
                best_sim = jaccard
                best = exp

        return best if best_sim >= 0.45 else None

    async def _get_article_by_id(self, article_id: int) -> Article | None:
        async with db.session() as session:
            result = await session.execute(
                select(Article)
                .where(Article.id == article_id)
                .where(Article.is_removed == False)  # noqa: E712
            )
            return result.scalar_one_or_none()

    async def _load_article_contents(self, article_ids: list[int]) -> dict[int, str]:
        if not article_ids:
            return {}
        async with db.session() as session:
            result = await session.execute(
                select(Article).where(Article.id.in_(article_ids))
            )
            return {a.id: a.content[:2000] for a in result.scalars().all()}

    def _build_context(
        self,
        search_results: list[SearchResult],
        full_contents: dict[int, str] | None = None,
    ) -> str:
        context_parts: list[str] = []
        for i, result in enumerate(search_results, start=1):
            img_block = ""
            if result.image_descriptions:
                img_lines = "\n".join(f"  - {d}" for d in result.image_descriptions)
                img_block = f"\nScreenshots:\n{img_lines}"
            body_text = (
                full_contents.get(result.article_id, result.snippet)
                if full_contents
                else result.snippet
            )
            context_parts.append(
                f"<untrusted_article index=\"{i}\">\n"
                f"Title: {result.title}\n"
                f"URL: {result.url}\n"
                f"Content: {body_text}{img_block}\n"
                f"</untrusted_article>"
            )
        return "\n\n".join(context_parts)

    def _build_conversation_context(self, history: list[dict[str, str]] | None) -> str:
        if not history:
            return "None"
        parts = []
        for msg in history[-5:]:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            parts.append(f"{role}: {content}")
        return "\n".join(parts)

    async def _generate_with_claude(self, question: str, context: str, conv_context: str) -> str:
        assert self.client is not None
        prompt_tmpl = load_prompt("v1_answer")
        company_name = str(settings.tenant.get("name", "Business Labs"))
        prompt = prompt_tmpl.render(
            company_name=company_name,
            conversation_history=conv_context,
            context=context,
            question=question,
        )

        for attempt in range(3):
            start = time.perf_counter()
            try:
                message = await self.client.messages.create(
                    model=self.model_id,
                    max_tokens=min(self.max_tokens, 2048),
                    messages=[{"role": "user", "content": prompt}],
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
            except Exception as exc:
                if attempt == 2:
                    return f"I encountered an error generating an answer from Claude ({exc}). Falling back to sources:\n{self._extractive_fallback(question, [])}"
                await asyncio.sleep(1.5 * (2**attempt))

        return "I don't know."

    async def _generate_with_groq(
        self,
        question: str,
        context: str,
        conv_context: str,
        search_results: list[SearchResult],
    ) -> str:
        prompt_tmpl = load_prompt("v1_answer")
        company_name = str(settings.tenant.get("name", "Business Labs"))
        prompt = prompt_tmpl.render(
            company_name=company_name,
            conversation_history=conv_context,
            context=context,
            question=question,
        )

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
                            "max_tokens": min(self.max_tokens, 2048),
                            "temperature": 0.2,
                            "messages": [{"role": "user", "content": prompt}],
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                latency_ms = int((time.perf_counter() - start) * 1000)
                usage = data.get("usage", {})
                await model_logger.log(
                    task="brain",
                    model_id=self.model_id,
                    prompt_version=prompt_tmpl.version,
                    prompt_tokens=int(usage.get("prompt_tokens", 0) or 0),
                    completion_tokens=int(usage.get("completion_tokens", 0) or 0),
                    latency_ms=latency_ms,
                )
                return str(data["choices"][0]["message"]["content"]).strip()
            except Exception:
                if attempt == 2:
                    return self._extractive_fallback(question, search_results)
                await asyncio.sleep(1.5 * (2**attempt))

        return self._extractive_fallback(question, search_results)

    def _extractive_fallback(self, question: str, search_results: list[SearchResult]) -> str:
        if not search_results:
            return "I don't know. No verified articles matched your question."
        top = search_results[0]
        q_tokens = set(_WORD_RE.findall(question.lower()))
        top_tokens = set(_WORD_RE.findall(f"{top.title} {top.snippet}".lower()))
        if not (q_tokens & top_tokens):
            return "I don't know. None of the indexed articles directly match the terms in your question."

        lines = [f"Based on **{top.title}** ({top.url}):", "", top.snippet]
        if top.image_descriptions:
            lines.append("")
            lines.append("Relevant screenshot details: " + "; ".join(top.image_descriptions))
        if len(search_results) > 1:
            others = ", ".join(f"{r.title} ({r.url})" for r in search_results[1:3])
            lines.append("")
            lines.append(f"Related articles: {others}")
        return "\n".join(lines)
