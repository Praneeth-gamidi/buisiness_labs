import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import Depends, FastAPI
from pydantic import BaseModel
from sqlalchemy import func, select

from api import answer_router, expert_tasks_router, feedback_router, search_router
from api.auth import verify_api_key
from config import settings
from crawler import Crawler
from db.connection import db
from db.schema import Article, ExpertAnswer, Image, UnansweredQuestion
from model_logging.model_logger import model_logger
from sync.daily_sync import DailySync


async def _daily_sync_loop() -> None:
    """Background daily sync loop checking sitemap changes once every 24h."""
    interval_seconds = max(1, settings.daily_sync_interval_hours) * 3600
    syncer = DailySync()
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            await syncer.sync()
        except Exception:
            pass


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    await db.init_tables()
    sync_task = asyncio.create_task(_daily_sync_loop())
    try:
        yield
    finally:
        sync_task.cancel()


app = FastAPI(
    title="Brain API",
    version="1.0.0",
    description="Task 1 Knowledge Brain API for help center search, grounded answers, expert feedback, and daily sync.",
    lifespan=lifespan,
)

# Canonical /api routes
app.include_router(search_router, prefix="/api", tags=["knowledge"])
app.include_router(answer_router, prefix="/api", tags=["knowledge"])
app.include_router(feedback_router, prefix="/api", tags=["feedback"])
app.include_router(expert_tasks_router, prefix="/api", tags=["expert"])

# Root-level aliases matching OpenAPI spec in docs/phase0-plan.md
app.include_router(search_router, include_in_schema=False)
app.include_router(answer_router, include_in_schema=False)
app.include_router(feedback_router, include_in_schema=False)
app.include_router(expert_tasks_router, include_in_schema=False)


class HealthResponse(BaseModel):
    status: str


class CrawlResponse(BaseModel):
    message: str
    total: int
    crawled: int
    failed: int


class SyncResponse(BaseModel):
    added: int
    updated: int
    removed: int
    flagged_expert_answers: int
    errors: list[str]


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health check endpoint."""
    return HealthResponse(status="ok")


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {"message": "Brain API - Task 1", "docs": "/docs"}


@app.post("/crawl", response_model=CrawlResponse, dependencies=[Depends(verify_api_key)])
async def start_crawl(
    resume: bool = False,
    max_pages: int | None = None,
    describe_images: bool = True,
) -> CrawlResponse:
    """Start crawling the sitemap politely with checkpoint/resume support."""
    crawler = Crawler()
    result = await crawler.crawl(
        resume=resume,
        max_pages=max_pages,
        describe_images=describe_images,
    )
    return CrawlResponse(
        message="Crawl completed",
        total=result["total"],
        crawled=result["crawled"],
        failed=result["failed"],
    )


@app.post("/api/sync", response_model=SyncResponse, dependencies=[Depends(verify_api_key)])
async def run_daily_sync(max_pages: int | None = None) -> SyncResponse:
    """Run incremental sitemap sync to detect added, updated, and removed pages."""
    syncer = DailySync()
    result = await syncer.sync(max_pages=max_pages)
    return SyncResponse(
        added=result.added,
        updated=result.updated,
        removed=result.removed,
        flagged_expert_answers=result.flagged_expert_answers,
        errors=result.errors,
    )


@app.get("/api/stats", dependencies=[Depends(verify_api_key)])
async def get_stats() -> dict[str, Any]:
    """Get Knowledge Brain inventory and model cost/latency stats."""
    async with db.session() as session:
        art_count = (
            await session.execute(select(func.count(Article.id)).where(Article.is_removed == False))  # noqa: E712
        ).scalar_one()
        removed_count = (
            await session.execute(select(func.count(Article.id)).where(Article.is_removed == True))  # noqa: E712
        ).scalar_one()
        img_count = (await session.execute(select(func.count(Image.id)))).scalar_one()
        open_tasks = (
            await session.execute(
                select(func.count(UnansweredQuestion.id)).where(UnansweredQuestion.resolved == False)  # noqa: E712
            )
        ).scalar_one()
        expert_count = (
            await session.execute(
                select(func.count(ExpertAnswer.id)).where(ExpertAnswer.is_current == True)  # noqa: E712
            )
        ).scalar_one()

    model_summary = await model_logger.get_summary("brain")
    return {
        "articles_active": int(art_count or 0),
        "articles_removed": int(removed_count or 0),
        "images_indexed": int(img_count or 0),
        "open_expert_tasks": int(open_tasks or 0),
        "expert_answers_active": int(expert_count or 0),
        "model_usage": model_summary,
    }


@app.get("/crawl/checkpoint", dependencies=[Depends(verify_api_key)])
async def get_checkpoint() -> dict[str, Any]:
    """Get current crawl checkpoint."""
    crawler = Crawler()
    checkpoint = await crawler.get_checkpoint()
    if checkpoint is None:
        return {"exists": False}
    return {
        "exists": True,
        "total_urls": checkpoint.total_urls,
        "crawled_count": len(checkpoint.crawled_urls),
        "failed_count": len(checkpoint.failed_urls),
    }


@app.delete("/crawl/checkpoint", dependencies=[Depends(verify_api_key)])
async def clear_checkpoint() -> dict[str, str]:
    """Clear the crawl checkpoint."""
    crawler = Crawler()
    await crawler.clear_checkpoint()
    return {"message": "Checkpoint cleared"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8001)
