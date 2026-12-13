import hashlib
import json
import math
import re
from dataclasses import dataclass, field

from sqlalchemy import select

from db.connection import db
from db.schema import Article

_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")


@dataclass
class SearchResult:
    article_id: int
    url: str
    title: str
    snippet: str
    score: float
    image_descriptions: list[str] = field(default_factory=list)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class VectorSearch:
    def __init__(self) -> None:
        self.embedding_dim = 256

    async def search(
        self,
        query_embedding: list[float],
        top_k: int = 5,
        category: str | None = None,
    ) -> list[SearchResult]:
        """Search non-removed articles using cosine similarity over stored embeddings."""
        async with db.session() as session:
            stmt = select(Article).where(Article.is_removed == False)  # noqa: E712
            if category:
                stmt = stmt.where(Article.category == category)
            result = await session.execute(stmt)
            articles = list(result.scalars().all())

        scored: list[SearchResult] = []
        for article in articles:
            emb: list[float] | None = None
            if article.embedding_json:
                try:
                    emb = json.loads(article.embedding_json)
                except ValueError:
                    emb = None
            if emb is None:
                emb = await self.get_embedding(f"{article.title}\n{article.content}")

            sim = cosine_similarity(query_embedding, emb)
            if sim >= 0.22:
                scored.append(
                    SearchResult(
                        article_id=article.id,
                        url=article.url,
                        title=article.title,
                        snippet=article.content[:350],
                        score=float(sim),
                    )
                )

        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:top_k]

    async def get_embedding(self, text: str) -> list[float]:
        """Compute a normalized deterministic feature-hashed n-gram embedding."""
        tokens = _TOKEN_RE.findall(text.lower())
        vec = [0.0] * self.embedding_dim
        if not tokens:
            return vec

        features: list[tuple[str, float]] = []
        for tok in tokens:
            features.append((tok, 1.0))
            if len(tok) >= 4:
                for i in range(len(tok) - 3):
                    features.append((f"c:{tok[i:i+4]}", 0.35))
        for i in range(len(tokens) - 1):
            features.append((f"{tokens[i]}_{tokens[i+1]}", 1.25))

        for feat, weight in features:
            digest = hashlib.sha256(feat.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self.embedding_dim
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign * weight

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0.0:
            vec = [round(v / norm, 6) for v in vec]
        return vec
