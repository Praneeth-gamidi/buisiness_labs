import json
from dataclasses import dataclass
from datetime import datetime, timezone

import aiohttp
from sqlalchemy import select

from config import settings
from crawler.crawler import Crawler
from crawler.page_fetcher import FetchedPage, PageFetcher
from crawler.sitemap import SitemapParser
from db.connection import db
from db.schema import Article
from expert.monitoring import ArticleChangeMonitor
from retrieval.vector import VectorSearch
from sync.content_hash import compute_content_hash


@dataclass
class SyncResult:
    added: int
    updated: int
    removed: int
    flagged_expert_answers: int
    errors: list[str]


class DailySync:
    def __init__(self) -> None:
        self.sitemap_url = settings.sitemap_url
        self.fetcher = PageFetcher(
            rate_limit=settings.crawl_rate_limit,
            timeout=settings.crawl_timeout,
            backoff_max=settings.crawl_backoff_max,
        )
        self.sitemap_parser = SitemapParser(self.sitemap_url)
        self.change_monitor = ArticleChangeMonitor()
        self.vector_search = VectorSearch()

    async def sync(self, max_pages: int | None = None) -> SyncResult:
        """Perform daily sync to detect added, updated, and removed pages."""
        async with aiohttp.ClientSession() as session:
            async with session.get(self.sitemap_url) as resp:
                if resp.status != 200:
                    return SyncResult(
                        added=0,
                        updated=0,
                        removed=0,
                        flagged_expert_answers=0,
                        errors=[f"Failed to fetch sitemap: {resp.status}"],
                    )
                sitemap_content = await resp.text()

        return await self.sync_from_sitemap_xml(sitemap_content, max_pages=max_pages)

    async def sync_from_sitemap_xml(
        self,
        sitemap_content: str,
        max_pages: int | None = None,
    ) -> SyncResult:
        """Sync from an already-fetched sitemap payload (handy for tests and scheduled jobs)."""
        entries = self.sitemap_parser.parse(sitemap_content)
        current_urls = self.sitemap_parser.get_article_urls(entries)
        if max_pages is not None and max_pages > 0:
            current_urls = current_urls[:max_pages]

        existing_articles = await self._get_existing_articles()
        existing_by_url = {a.url: a for a in existing_articles}
        existing_urls = set(existing_by_url.keys())

        added_count = 0
        updated_count = 0
        flagged_count = 0
        errors: list[str] = []

        async with aiohttp.ClientSession() as session:
            for url in current_urls:
                try:
                    page = await self.fetcher.fetch(url, session)
                    if not page:
                        errors.append(f"Failed to fetch {url}")
                        continue

                    content_hash = compute_content_hash(page.content)
                    if url not in existing_urls:
                        await self._add_article(page, content_hash)
                        added_count += 1
                    else:
                        existing = existing_by_url[url]
                        if existing.content_hash != content_hash:
                            await self._update_article(existing.id, page, content_hash)
                            updated_count += 1
                            flagged_count += await self.change_monitor.flag_related_answers(
                                existing.id
                            )
                except Exception as exc:
                    errors.append(f"Error processing {url}: {exc}")

        removed_urls = existing_urls - set(current_urls)
        removed_count = 0
        for url in removed_urls:
            try:
                article = existing_by_url[url]
                await self._remove_article(url)
                removed_count += 1
                flagged_count += await self.change_monitor.flag_related_answers(article.id)
            except Exception as exc:
                errors.append(f"Error removing {url}: {exc}")

        return SyncResult(
            added=added_count,
            updated=updated_count,
            removed=removed_count,
            flagged_expert_answers=flagged_count,
            errors=errors,
        )

    async def _get_existing_articles(self) -> list[Article]:
        async with db.session() as session:
            result = await session.execute(select(Article).where(Article.is_removed == False))  # noqa: E712
            return list(result.scalars().all())

    async def _add_article(self, page: FetchedPage, content_hash: str) -> int:
        now_iso = datetime.now(timezone.utc).isoformat()
        embedding = await self.vector_search.get_embedding(f"{page.title}\n{page.content}")
        async with db.session() as session:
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
                embedding_json=json.dumps(embedding),
            )
            session.add(article)
            await session.flush()
            await session.refresh(article)
            article_id = article.id

        if page.images:
            crawler = Crawler()
            await crawler._process_images(article_id, page.title, page.images[:5])
        return article_id

    async def _update_article(self, article_id: int, page: FetchedPage, content_hash: str) -> None:
        now_iso = datetime.now(timezone.utc).isoformat()
        embedding = await self.vector_search.get_embedding(f"{page.title}\n{page.content}")
        async with db.session() as session:
            result = await session.execute(select(Article).where(Article.id == article_id))
            article = result.scalar_one_or_none()
            if article:
                article.title = page.title
                article.content = page.content
                article.content_hash = content_hash
                article.category = page.category
                article.folder = page.folder
                article.updated_at = now_iso
                article.embedding_json = json.dumps(embedding)

        if page.images:
            crawler = Crawler()
            await crawler._process_images(article_id, page.title, page.images[:5])

    async def _remove_article(self, url: str) -> None:
        async with db.session() as session:
            result = await session.execute(select(Article).where(Article.url == url))
            article = result.scalar_one_or_none()
            if article:
                article.is_removed = True
