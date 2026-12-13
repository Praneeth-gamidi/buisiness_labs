from collections import defaultdict

from sqlalchemy import select

from db.connection import db
from db.schema import Image
from retrieval.fulltext import FullTextSearch
from retrieval.vector import SearchResult, VectorSearch


class RankFusion:
    def __init__(self, k: int = 60) -> None:
        self.k = k
        self.vector_search = VectorSearch()
        self.fulltext_search = FullTextSearch()

    async def search(
        self,
        query: str,
        top_k: int = 5,
        filters: dict[str, str] | None = None,
    ) -> list[SearchResult]:
        """Perform hybrid vector + full-text search using Reciprocal Rank Fusion."""
        category = filters.get("category") if filters else None

        query_embedding = await self.vector_search.get_embedding(query)
        vector_results = await self.vector_search.search(
            query_embedding,
            top_k=top_k * 2,
            category=category,
        )
        fulltext_results = await self.fulltext_search.search(
            query,
            top_k=top_k * 2,
            category=category,
        )

        fused_scores: dict[int, float] = defaultdict(float)
        article_data: dict[int, SearchResult] = {}
        max_possible = 2.0 / (self.k + 1)

        for rank, result in enumerate(vector_results, start=1):
            aid = result.article_id
            fused_scores[aid] += 1.0 / (self.k + rank)
            article_data[aid] = result

        for rank, result in enumerate(fulltext_results, start=1):
            aid = result.article_id
            fused_scores[aid] += 1.0 / (self.k + rank)
            if aid not in article_data:
                article_data[aid] = self.fulltext_search.to_search_result(result)

        if not article_data:
            return []

        sorted_ids = sorted(fused_scores.keys(), key=lambda x: fused_scores[x], reverse=True)
        top_ids = sorted_ids[:top_k]

        image_map = await self._load_image_descriptions(top_ids)

        results: list[SearchResult] = []
        for aid in top_ids:
            item = article_data[aid]
            # Normalize RRF into [0, 1] so downstream confidence scoring is meaningful
            item.score = round(min(1.0, fused_scores[aid] / max_possible), 4)
            item.image_descriptions = image_map.get(aid, [])
            results.append(item)

        return results

    async def _load_image_descriptions(self, article_ids: list[int]) -> dict[int, list[str]]:
        if not article_ids:
            return {}
        async with db.session() as session:
            result = await session.execute(
                select(Image)
                .where(Image.article_id.in_(article_ids))
                .order_by(Image.position)
            )
            images = list(result.scalars().all())
        mapping: dict[int, list[str]] = defaultdict(list)
        for img in images:
            if img.description:
                mapping[img.article_id].append(img.description)
        return dict(mapping)
