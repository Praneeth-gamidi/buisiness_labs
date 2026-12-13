import asyncio
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import aiohttp
from sqlalchemy import select

from config import settings
from crawler.checkpoint import CheckpointManager, CrawlCheckpoint
from crawler.page_fetcher import FetchedPage, PageFetcher
from crawler.sitemap import SitemapParser
from db.connection import db
from db.schema import Article
from images.cache import ImageCache
from images.descriptor import ImageDescriptor
from retrieval.vector import VectorSearch


class Crawler:
    def __init__(self, checkpoint_dir: Path | None = None) -> None:
        self.sitemap_url = settings.sitemap_url
        self.checkpoint_dir = checkpoint_dir or (settings.base_dir / ".checkpoints")
        self.checkpoint_manager = CheckpointManager(self.checkpoint_dir)
        self.fetcher = PageFetcher(
            rate_limit=settings.crawl_rate_limit,
            timeout=settings.crawl_timeout,
            backoff_max=settings.crawl_backoff_max,
        )
        self.sitemap_parser = SitemapParser(self.sitemap_url)
        self.image_descriptor = ImageDescriptor()
        self.image_cache = ImageCache()
        self.vector_search = VectorSearch()

    async def crawl(
        self,
        resume: bool = False,
        max_pages: int | None = None,
        batch_size: int = 10,
        describe_images: bool = True,
    ) -> dict[str, int]:
        """Politely crawl the sitemap in batches with checkpoint/resume support."""
        checkpoint = self.checkpoint_manager.load(self.sitemap_url) if resume else None

        async with aiohttp.ClientSession() as session:
            async with session.get(self.sitemap_url) as resp:
                if resp.status != 200:
                    raise RuntimeError(f"Failed to fetch sitemap: {resp.status}")
                sitemap_content = await resp.text()

        entries = self.sitemap_parser.parse(sitemap_content)
        article_urls = self.sitemap_parser.get_article_urls(entries)
        if max_pages is not None and max_pages > 0:
            article_urls = article_urls[:max_pages]

        if checkpoint is None:
            checkpoint = CrawlCheckpoint(
                sitemap_url=self.sitemap_url,
                total_urls=len(article_urls),
                crawled_urls=[],
                failed_urls=[],
                started_at=datetime.now(timezone.utc).isoformat(),
                last_updated="",
            )
        else:
            checkpoint.total_urls = len(article_urls)

        already_done = set(checkpoint.crawled_urls)
        remaining_urls = [u for u in article_urls if u not in already_done]

        async with aiohttp.ClientSession() as session:
            for i in range(0, len(remaining_urls), batch_size):
                batch = remaining_urls[i : i + batch_size]
                for url in batch:
                    try:
                        page = await self.fetcher.fetch(url, session)
                        if page:
                            await self._store_page(page, describe_images=describe_images)
                            checkpoint.crawled_urls.append(url)
                        else:
                            checkpoint.failed_urls.append(url)
                    except Exception:
                        checkpoint.failed_urls.append(url)
                self.checkpoint_manager.save(checkpoint)
                if i + batch_size < len(remaining_urls):
                    await asyncio.sleep(0.5)

        self.checkpoint_manager.save(checkpoint)

        return {
            "total": len(article_urls),
            "crawled": len(checkpoint.crawled_urls),
            "failed": len(checkpoint.failed_urls),
        }

    async def _store_page(self, page: FetchedPage, describe_images: bool = True) -> int:
        """Store or update a fetched page, its embedding, and its image descriptions."""
        content_hash = hashlib.sha256(page.content.encode("utf-8")).hexdigest()
        now_iso = datetime.now(timezone.utc).isoformat()
        embedding = await self.vector_search.get_embedding(f"{page.title}\n{page.content}")
        embedding_json = json.dumps(embedding)

        async with db.session() as session:
            result = await session.execute(select(Article).where(Article.url == page.url))
            existing = result.scalar_one_or_none()

            if existing:
                if existing.content_hash != content_hash or existing.is_removed:
                    existing.title = page.title
                    existing.content = page.content
                    existing.content_hash = content_hash
                    existing.category = page.category
                    existing.folder = page.folder
                    existing.is_removed = False
                    existing.updated_at = now_iso
                    existing.embedding_json = embedding_json
                article_id = existing.id
            else:
                article = Article(
                    url=page.url,
                    title=page.title,
                    content=page.content,
                    content_hash=content_hash,
                    category=page.category,
                    folder=page.folder,
                    crawled_at=now_iso,
                    updated_at=now_iso,
                    is_removed=False,
                    embedding_json=embedding_json,
                )
                session.add(article)
                await session.flush()
                await session.refresh(article)
                article_id = article.id

        if describe_images and page.images:
            await self._process_images(article_id, page.title, page.images[:5])

        return article_id

    async def _process_images(self, article_id: int, title: str, image_urls: list[str]) -> None:
        descriptions: list[str] = []
        for idx, img_url in enumerate(image_urls):
            img_hash = self.image_descriptor.compute_hash(img_url)
            cached = await self.image_cache.get(article_id, img_hash)
            if cached:
                if cached.description:
                    descriptions.append(cached.description)
                continue

            desc = await self.image_descriptor.describe(img_url, context=title)
            await self.image_cache.set(
                article_id=article_id,
                image_url=img_url,
                image_hash=img_hash,
                position=idx,
                description=desc,
            )
            if desc:
                descriptions.append(desc)

        if descriptions:
            # Refresh article embedding to include visual descriptions
            async with db.session() as session:
                result = await session.execute(select(Article).where(Article.id == article_id))
                article = result.scalar_one_or_none()
                if article:
                    combined = f"{article.title}\n{article.content}\nScreenshots: {' '.join(descriptions)}"
                    emb = await self.vector_search.get_embedding(combined)
                    article.embedding_json = json.dumps(emb)

    async def get_checkpoint(self) -> CrawlCheckpoint | None:
        """Get current checkpoint."""
        return self.checkpoint_manager.load(self.sitemap_url)

    async def clear_checkpoint(self) -> None:
        """Clear the checkpoint."""
        self.checkpoint_manager.delete(self.sitemap_url)
