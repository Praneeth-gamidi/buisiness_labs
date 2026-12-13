import json

import pytest
from httpx import ASGITransport, AsyncClient

from answers.generator import AnswerGenerator
from db.schema import Article, Image
from expert.answer import ExpertAnswerManager
from expert.monitoring import ArticleChangeMonitor
from main import app
from retrieval.rank_fusion import RankFusion
from retrieval.vector import VectorSearch


@pytest.mark.asyncio
async def test_hybrid_search_and_removed_article_exclusion(db_session):
    vs = VectorSearch()
    active_content = (
        "To connect a custom domain name in Brilliant Directories, open Settings -> Domain Manager "
        "and enter your CNAME record."
    )
    removed_content = "Deprecated legacy FTP instructions for old servers."

    a1 = Article(
        url="https://support.brilliantdirectories.com/solutions/articles/1001",
        title="How to Connect a Custom Domain Name",
        content=active_content,
        content_hash="h1",
        is_removed=False,
        embedding_json=json.dumps(await vs.get_embedding(f"Custom Domain Name\n{active_content}")),
    )
    a2 = Article(
        url="https://support.brilliantdirectories.com/solutions/articles/1002",
        title="Legacy FTP Setup",
        content=removed_content,
        content_hash="h2",
        is_removed=True,
        embedding_json=json.dumps(await vs.get_embedding(f"Legacy FTP\n{removed_content}")),
    )
    db_session.add_all([a1, a2])
    await db_session.flush()

    img = Image(
        article_id=a1.id,
        image_url="https://example.com/domain-screenshot.png",
        image_hash="img1",
        position=0,
        description="Screenshot showing Domain Manager screen with Save Primary Domain button.",
    )
    db_session.add(img)
    await db_session.commit()

    rf = RankFusion()
    results = await rf.search("custom domain CNAME Domain Manager", top_k=5)
    assert len(results) >= 1
    assert results[0].url.endswith("/1001")
    assert any("Save Primary Domain" in d for d in results[0].image_descriptions)

    # Removed article must never appear
    removed_results = await rf.search("legacy FTP instructions", top_k=5)
    assert all(not r.url.endswith("/1002") for r in removed_results)


@pytest.mark.asyncio
async def test_unknown_question_creates_expert_task_and_answer_flows_back(db_session):
    gen = AnswerGenerator()
    # Force offline extractive fallback for deterministic unit testing
    gen.client = None

    ans1 = await gen.generate("What is the secret enterprise SLA penalty clause?")
    assert ans1.confidence == 0.0
    assert ans1.expert_task_id is not None
    assert "don't know" in ans1.text.lower()

    # Expert answers the task via API
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        tasks_resp = await client.get("/api/expert-tasks", params={"resolved": False})
        assert tasks_resp.status_code == 200
        tasks = tasks_resp.json()["tasks"]
        assert any(t["id"] == ans1.expert_task_id for t in tasks)

        post_resp = await client.post(
            "/api/expert-tasks",
            json={
                "task_id": ans1.expert_task_id,
                "answer": "Enterprise SLA includes a 10% monthly credit if uptime drops below 99.9%.",
            },
        )
        assert post_resp.status_code == 200
        assert post_resp.json()["version"] == 1

        # Subsequent query should immediately return the expert answer
        ans_resp = await client.post(
            "/api/answer",
            json={"question": "What is the enterprise SLA penalty clause?"},
        )
        assert ans_resp.status_code == 200
        data = ans_resp.json()
        assert data["is_from_expert"] is True
        assert "99.9%" in data["answer"]


@pytest.mark.asyncio
async def test_expert_answer_versioning_rollback_and_flagging(db_session):
    art = Article(
        url="https://example.com/solutions/articles/2001",
        title="Stripe Payment Gateway",
        content="Configure Stripe API keys under Finance -> Payment Settings.",
        content_hash="h2001",
        is_removed=False,
    )
    db_session.add(art)
    await db_session.commit()

    mgr = ExpertAnswerManager()
    v1 = await mgr.add("How do I enable Stripe?", "Use Stripe Live Keys in Settings.", article_id=art.id)
    v2 = await mgr.add("How do I enable Stripe?", "Use Stripe Connect OAuth in Finance.", article_id=art.id)
    assert v1.version == 1
    assert v2.version == 2

    current = await mgr.get_current("How do I enable Stripe?")
    assert current is not None and current.version == 2

    ok = await mgr.rollback("How do I enable Stripe?", 1)
    assert ok is True
    rolled = await mgr.get_current("How do I enable Stripe?")
    assert rolled is not None and rolled.version == 1

    monitor = ArticleChangeMonitor()
    flagged = await monitor.flag_related_answers(art.id)
    assert flagged == 1
    assert len(await monitor.get_flagged_answers()) == 1


@pytest.mark.asyncio
async def test_api_auth_rejects_invalid_key(db_session):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.post(
            "/api/search",
            json={"query": "domain"},
            headers={"X-API-Key": "wrong-key"},
        )
        assert resp.status_code == 401
