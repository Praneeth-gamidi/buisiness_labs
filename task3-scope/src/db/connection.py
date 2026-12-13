from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

from config import settings


class PostgresDatabase:
    def __init__(self, url: str) -> None:
        self.url = url
        self.engine: AsyncEngine = create_async_engine(url, echo=False)
        self.session_maker = async_sessionmaker(
            self.engine, class_=AsyncSession, expire_on_commit=False
        )

    async def init_tables(self) -> None:
        async with self.engine.begin() as conn:
            await conn.execute(
                text("ALTER TABLE scopes ADD COLUMN IF NOT EXISTS clarifying_questions JSONB DEFAULT '[]'::jsonb")
            )
            await conn.execute(
                text("ALTER TABLE scopes ADD COLUMN IF NOT EXISTS out_of_scope JSONB DEFAULT '[]'::jsonb")
            )
            await conn.execute(
                text("ALTER TABLE scopes ADD COLUMN IF NOT EXISTS proposal_markdown TEXT DEFAULT ''")
            )


def get_sqlite_path() -> Path:
    url = settings.database.url
    if url.startswith("sqlite:///"):
        return Path(url.replace("sqlite:///", "", 1))
    return settings.base_dir / "data" / "scope.db"
