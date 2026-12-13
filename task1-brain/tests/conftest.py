import asyncio
import sys
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Add src directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config import settings
from db import schema as _schema  # noqa: F401
from db.connection import Base, db


@pytest.fixture(scope="session")
def event_loop():
    """Create an event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def db_session(tmp_path: Path) -> AsyncGenerator[AsyncSession, None]:
    """Create an isolated temporary SQLite database and bind global db singleton."""
    db_file = tmp_path / "test_brain.db"
    test_url = f"sqlite+aiosqlite:///{db_file.as_posix()}"
    engine = create_async_engine(test_url, echo=False)
    session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    old_engine = db.engine
    old_maker = db.async_session_maker
    old_is_sqlite = db.is_sqlite
    old_url = db.url
    old_anth_key = settings.anthropic.api_key
    old_groq_key = settings.groq.api_key

    db.engine = engine
    db.async_session_maker = session_maker
    db.is_sqlite = True
    db.url = test_url
    settings.anthropic.api_key = ""
    settings.groq.api_key = ""

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    try:
        async with session_maker() as session:
            yield session
    finally:
        await engine.dispose()
        db.engine = old_engine
        db.async_session_maker = old_maker
        db.is_sqlite = old_is_sqlite
        db.url = old_url
        settings.anthropic.api_key = old_anth_key
        settings.groq.api_key = old_groq_key
