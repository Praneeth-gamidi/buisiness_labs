import asyncio
import sys
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config import settings
from db.repository import ScopeRepository, scope_repo


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def temp_repo(tmp_path: Path) -> AsyncGenerator[ScopeRepository, None]:
    db_file = tmp_path / "test_scope.db"
    old_pg = scope_repo.pg
    old_use_pg = scope_repo.use_postgres
    old_path = scope_repo.sqlite_path
    old_anth_key = settings.anthropic.api_key
    old_groq_key = settings.groq.api_key

    scope_repo.use_postgres = False
    scope_repo.pg = None
    scope_repo.sqlite_path = db_file
    settings.anthropic.api_key = ""
    settings.groq.api_key = ""
    await scope_repo.init()

    try:
        yield scope_repo
    finally:
        scope_repo.pg = old_pg
        scope_repo.use_postgres = old_use_pg
        scope_repo.sqlite_path = old_path
        settings.anthropic.api_key = old_anth_key
        settings.groq.api_key = old_groq_key
