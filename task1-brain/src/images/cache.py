from collections.abc import AsyncGenerator
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Mapped, mapped_column

from db.connection import db
from db.schema import Image


class ImageCache:
    async def get(self, article_id: int, image_hash: str) -> Image | None:
        """Get a cached image description."""
        async with db.session() as session:
            result = await session.execute(
                select(Image).where(
                    Image.article_id == article_id,
                    Image.image_hash == image_hash,
                )
            )
            return result.scalar_one_or_none()

    async def set(
        self,
        article_id: int,
        image_url: str,
        image_hash: str,
        position: int | None,
        description: str,
    ) -> Image:
        """Store an image description in the cache."""
        async with db.session() as session:
            # Check if already exists
            existing = await self.get(article_id, image_hash)
            if existing:
                return existing

            image = Image(
                article_id=article_id,
                image_url=image_url,
                image_hash=image_hash,
                position=position,
                description=description,
                created_at=datetime.now(timezone.utc).isoformat(),
            )
            session.add(image)
            await session.flush()
            await session.refresh(image)
            return image

    async def get_by_article(self, article_id: int) -> list[Image]:
        """Get all images for an article."""
        async with db.session() as session:
            result = await session.execute(
                select(Image).where(Image.article_id == article_id).order_by(Image.position)
            )
            return list(result.scalars().all())
