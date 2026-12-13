from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from agents.chunker import split_transcript_chunks
from agents.orchestrator import ScopePipelineOrchestrator


@pytest.mark.asyncio
async def test_long_transcript_chunking():
    long_text = "\n".join(
        [f"Client: We need custom feature number {i} for member dashboards." for i in range(120)]
    )
    chunks = split_transcript_chunks(long_text, max_chars=800)
    assert len(chunks) >= 3


@pytest.mark.asyncio
async def test_multi_agent_pipeline_uses_task1_builtin_settings(temp_repo):
    transcript = Path(__file__).parent.parent / "data" / "transcripts" / "meeting1_discovery.txt"
    text = transcript.read_text(encoding="utf-8")

    orchestrator = ScopePipelineOrchestrator(repo=temp_repo)

    async def fake_query_brain(query: str):
        low = query.lower()
        if "domain" in low or "stripe" in low or "phone" in low:
            return True, [
                {
                    "url": "https://support.brilliantdirectories.com/solutions/articles/100",
                    "title": "Built-in Admin Settings",
                    "snippet": "Configure this directly in Admin Settings without custom code.",
                    "score": 0.88,
                }
            ]
        return True, []

    with patch.object(orchestrator.checker, "_query_brain", side_effect=fake_query_brain):
        trace = await orchestrator.process_meeting(
            meeting_id="oakwood-1",
            transcript=text,
            client_name="Oakwood Local",
        )

    assert trace.scope.version == 1
    assert trace.scope.is_approved is False
    assert len(trace.scope.scope_items) >= 3
    # At least one item solved via built-in config from Task 1 Brain
    assert any(i.implementation_type == "built_in_config" for i in trace.scope.scope_items)
    # Vague "make the search better" produces clarifying question
    assert len(trace.scope.clarifying_questions) >= 1
    assert trace.scope.total_price_high >= trace.scope.total_price_low > 0
