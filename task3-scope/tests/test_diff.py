from pathlib import Path
from unittest.mock import patch

import pytest
from httpx import ASGITransport, AsyncClient

from agents.orchestrator import ScopePipelineOrchestrator
from main import app


@pytest.mark.asyncio
async def test_followup_meeting_diff_and_approval_gate(temp_repo):
    data_dir = Path(__file__).parent.parent / "data" / "transcripts"
    m1_text = (data_dir / "meeting1_discovery.txt").read_text(encoding="utf-8")
    m2_text = (data_dir / "meeting2_followup_changes.txt").read_text(encoding="utf-8")

    orchestrator = ScopePipelineOrchestrator(repo=temp_repo)

    async def fake_query_brain(_query: str):
        return True, []

    with patch.object(orchestrator.checker, "_query_brain", side_effect=fake_query_brain):
        t1 = await orchestrator.process_meeting("oakwood-diff", m1_text, "Oakwood")

        # Export must be blocked before human approval
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            blocked = await client.get(f"/api/scopes/{t1.scope.id}/export")
            assert blocked.status_code == 403

            # Approve v1 scope
            approved = await client.post(f"/api/scopes/{t1.scope.id}/approve")
            assert approved.status_code == 200
            assert approved.json()["is_approved"] is True

            # Export succeeds after approval
            exported = await client.get(f"/api/scopes/{t1.scope.id}/export")
            assert exported.status_code == 200
            assert "Proposal" in exported.json()["proposal_markdown"] or "Scope" in exported.json()["proposal_markdown"]

        # Follow-up meeting against approved v1 flags out-of-scope additions + extra quote
        t2 = await orchestrator.process_meeting("oakwood-diff", m2_text, "Oakwood")
        assert t2.scope.version == 2
        assert t2.diff is not None
        assert len(t2.diff.out_of_scope_items) >= 1 or len(t2.diff.changed_items) >= 1
        assert len(t2.diff.removed_items) >= 1
        assert t2.diff.extra_quote > 0
