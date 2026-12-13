from dataclasses import dataclass


@dataclass
class Citation:
    url: str
    title: str
    relevance: float


@dataclass
class Answer:
    text: str
    citations: list[Citation]
    confidence: float
    is_from_expert: bool = False
    expert_task_id: int | None = None


class ConfidenceScorer:
    def score(
        self,
        citations: list[Citation],
        answer_length: int,
        is_from_expert: bool = False,
    ) -> float:
        """Score answer confidence in [0.0, 1.0] based on evidence strength."""
        if is_from_expert:
            return 0.95

        if not citations:
            return 0.0

        top_relevance = max(c.relevance for c in citations)
        avg_relevance = sum(c.relevance for c in citations) / len(citations)
        evidence_score = 0.65 * top_relevance + 0.35 * avg_relevance
        citation_bonus = min(len(citations) * 0.08, 0.25)
        length_penalty = 0.0 if answer_length >= 30 else 0.25

        confidence = evidence_score + citation_bonus - length_penalty
        return round(max(0.0, min(1.0, confidence)), 3)

    def is_confident(self, confidence: float) -> bool:
        """Determine if confidence is sufficient to return a direct answer."""
        return confidence >= 0.45
