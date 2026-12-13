import re
from dataclasses import dataclass

from sqlalchemy import select, text

from db.connection import db
from db.schema import Article, Image
from retrieval.vector import SearchResult

_WORD_RE = re.compile(r"[a-z0-9]{2,}")
_STOP_WORDS = {
    "the",
    "and",
    "for",
    "with",
    "how",
    "what",
    "can",
    "does",
    "you",
    "your",
    "are",
    "from",
    "that",
    "this",
    "into",
    "about",
}


@dataclass
class FullTextResult:
    article_id: int
    url: str
    title: str
    snippet: str
    score: float


def _tokenize_query(query: str) -> list[str]:
    tokens = [t for t in _WORD_RE.findall(query.lower()) if t not in _STOP_WORDS]
    return tokens or _WORD_RE.findall(query.lower())


class FullTextSearch:
    async def search(
        self,
        query: str,
        top_k: int = 5,
        category: str | None = None,
    ) -> list[FullTextResult]:
        """Search articles using Postgres tsvector when available, or portable keyword/image scoring."""
        if not db.is_sqlite and not category:
            try:
                return await self._postgres_search(query, top_k)
            except Exception:
                pass
        return await self._portable_search(query, top_k, category=category)

    async def _postgres_search(self, query: str, top_k: int) -> list[FullTextResult]:
        async with db.session() as session:
            search_query = text("""
                SELECT id, url, title,
                       SUBSTRING(content, 1, 350) as snippet,
                       ts_rank(tsv, websearch_to_tsquery('english', :query)) as score
                FROM articles
                WHERE is_removed = false
                  AND tsv @@ websearch_to_tsquery('english', :query)
                ORDER BY score DESC
                LIMIT :top_k
            """)
            result = await session.execute(search_query, {"query": query, "top_k": top_k})
            rows = result.fetchall()
            return [
                FullTextResult(
                    article_id=int(row.id),
                    url=str(row.url),
                    title=str(row.title),
                    snippet=str(row.snippet),
                    score=float(row.score),
                )
                for row in rows
            ]

    async def _portable_search(
        self,
        query: str,
        top_k: int,
        category: str | None = None,
    ) -> list[FullTextResult]:
        terms = _tokenize_query(query)
        if not terms:
            return []

        async with db.session() as session:
            stmt = select(Article).where(Article.is_removed == False)  # noqa: E712
            if category:
                stmt = stmt.where(Article.category == category)
            art_res = await session.execute(stmt)
            articles = list(art_res.scalars().all())

            img_res = await session.execute(select(Image))
            images_by_art: dict[int, list[str]] = {}
            for img in img_res.scalars().all():
                if img.description:
                    images_by_art.setdefault(img.article_id, []).append(img.description)

        scored: list[FullTextResult] = []
        for art in articles:
            title_low = art.title.lower()
            content_low = art.content.lower()
            img_text = " ".join(images_by_art.get(art.id, [])).lower()

            score = 0.0
            matched_terms = 0
            for term in terms:
                in_title = term in title_low
                in_content = term in content_low
                in_img = term in img_text
                if in_title or in_content or in_img:
                    matched_terms += 1
                if in_title:
                    score += 3.0
                if in_img:
                    score += 2.0
                if in_content:
                    score += min(content_low.count(term), 5) * 0.6

            if matched_terms > 0:
                coverage = matched_terms / len(terms)
                final_score = score * (0.5 + 0.5 * coverage)
                scored.append(
                    FullTextResult(
                        article_id=art.id,
                        url=art.url,
                        title=art.title,
                        snippet=art.content[:350],
                        score=round(final_score, 4),
                    )
                )

        scored.sort(key=lambda r: r.score, reverse=True)
        return scored[:top_k]

    def to_search_result(self, ft_result: FullTextResult) -> SearchResult:
        """Convert FullTextResult to SearchResult."""
        return SearchResult(
            article_id=ft_result.article_id,
            url=ft_result.url,
            title=ft_result.title,
            snippet=ft_result.snippet,
            score=ft_result.score,
        )
