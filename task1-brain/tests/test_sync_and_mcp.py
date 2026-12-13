from unittest.mock import AsyncMock, patch

import pytest

from crawler.page_fetcher import FetchedPage
from crawler.sitemap import SitemapParser
from db.schema import Article
from expert.answer import ExpertAnswerManager
from mcp.server import handle_rpc_request
from sync.content_hash import compute_content_hash
from sync.daily_sync import DailySync


def test_xml_sitemap_parsing():
    xml = """<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url>
        <loc>https://support.brilliantdirectories.com/support/solutions/articles/12000065940-connect-domain</loc>
        <lastmod>2026-12-01T10:00:00Z</lastmod>
        <priority>0.8</priority>
      </url>
      <url>
        <loc>https://support.brilliantdirectories.com/support/solutions/folders/5000264973</loc>
        <lastmod>2026-12-01T10:00:00Z</lastmod>
        <priority>0.6</priority>
      </url>
    </urlset>"""
    parser = SitemapParser("https://support.brilliantdirectories.com/support/sitemap.xml")
    entries = parser.parse(xml)
    assert len(entries) == 2
    urls = parser.get_article_urls(entries)
    assert urls == [
        "https://support.brilliantdirectories.com/support/solutions/articles/12000065940-connect-domain"
    ]


@pytest.mark.asyncio
async def test_daily_sync_add_update_remove_and_flag(db_session):
    # Seed 2 existing articles: one stays/updates, one gets removed from sitemap
    keep_url = "https://support.brilliantdirectories.com/support/solutions/articles/100-billing"
    remove_url = "https://support.brilliantdirectories.com/support/solutions/articles/200-old"
    new_url = "https://support.brilliantdirectories.com/support/solutions/articles/300-new"

    a_keep = Article(
        url=keep_url,
        title="Billing Basics",
        content="Old billing text",
        content_hash=compute_content_hash("Old billing text"),
        is_removed=False,
    )
    a_remove = Article(
        url=remove_url,
        title="Old Feature",
        content="Old feature text",
        content_hash=compute_content_hash("Old feature text"),
        is_removed=False,
    )
    db_session.add_all([a_keep, a_remove])
    await db_session.commit()

    # Attach expert answer to keep_url so updating it flags the expert answer
    mgr = ExpertAnswerManager()
    await mgr.add("How does billing work?", "Check Billing Basics.", article_id=a_keep.id)

    sitemap_xml = f"""<?xml version="1.0" encoding="UTF-8"?>
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
      <url><loc>{keep_url}</loc></url>
      <url><loc>{new_url}</loc></url>
    </urlset>"""

    pages = {
        keep_url: FetchedPage(
            url=keep_url,
            title="Billing Basics",
            content="Updated billing text with new Stripe fee rules.",
            category="Billing",
            folder=None,
            images=[],
        ),
        new_url: FetchedPage(
            url=new_url,
            title="New Search Widget",
            content="Configure search filters in Design Settings.",
            category="Design",
            folder=None,
            images=[],
        ),
    }

    syncer = DailySync()

    async def fake_fetch(url: str, _session: object) -> FetchedPage | None:
        return pages.get(url)

    with patch.object(syncer.fetcher, "fetch", side_effect=fake_fetch):
        result = await syncer.sync_from_sitemap_xml(sitemap_xml)

    assert result.added == 1
    assert result.updated == 1
    assert result.removed == 1
    assert result.flagged_expert_answers >= 1
    assert result.errors == []


@pytest.mark.asyncio
async def test_mcp_server_tools_list_and_call(db_session):
    art = Article(
        url="https://support.brilliantdirectories.com/support/solutions/articles/555-refund",
        title="Refund Policy",
        content="Refunds are processed within 5-7 business days.",
        content_hash="hr555",
        is_removed=False,
    )
    db_session.add(art)
    await db_session.commit()

    list_resp = await handle_rpc_request({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    assert list_resp is not None
    tool_names = [t["name"] for t in list_resp["result"]["tools"]]
    assert "search_knowledge_base" in tool_names
    assert "ask_knowledge_brain" in tool_names

    call_resp = await handle_rpc_request(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "search_knowledge_base", "arguments": {"query": "refund policy"}},
        }
    )
    assert call_resp is not None
    assert "Refund Policy" in call_resp["result"]["content"][0]["text"]
