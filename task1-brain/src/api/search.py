from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from api.auth import verify_api_key
from retrieval.rank_fusion import RankFusion

router = APIRouter(dependencies=[Depends(verify_api_key)])
rank_fusion = RankFusion()


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Search query")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of results to return")
    filters: dict[str, str] = Field(default_factory=dict, description="Optional filters")


class SearchResultResponse(BaseModel):
    url: str
    title: str
    snippet: str
    score: float
    image_descriptions: list[str] = Field(default_factory=list)


class SearchResponse(BaseModel):
    results: list[SearchResultResponse]


@router.post("/search", response_model=SearchResponse)
async def search(request: SearchRequest) -> SearchResponse:
    """Search the knowledge base using hybrid vector + full-text rank fusion."""
    results = await rank_fusion.search(
        request.query,
        top_k=request.top_k,
        filters=request.filters or None,
    )

    return SearchResponse(
        results=[
            SearchResultResponse(
                url=r.url,
                title=r.title,
                snippet=r.snippet,
                score=r.score,
                image_descriptions=r.image_descriptions,
            )
            for r in results
        ]
    )
