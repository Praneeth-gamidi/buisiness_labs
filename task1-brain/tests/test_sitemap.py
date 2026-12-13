import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from crawler.sitemap import SitemapEntry, SitemapParser


def test_sitemap_parser_basic():
    """Test basic sitemap parsing."""
    content = """
https://example.com/solutions/12000001358 2026-12-06T08:01:04+00:00 always 0.8
https://example.com/solutions/12000001516 2026-12-06T08:01:04+00:00 always 0.8
https://example.com/solutions/folders/5000264973 2026-12-06T08:01:04+00:00 always 0.64
"""
    parser = SitemapParser("https://example.com/sitemap.xml")
    entries = parser.parse(content)

    assert len(entries) == 3
    assert entries[0].url == "https://example.com/solutions/12000001358"
    assert entries[0].article_id == "12000001358"
    assert entries[0].is_folder is False
    assert entries[2].url == "https://example.com/solutions/folders/5000264973"
    assert entries[2].folder_id == "5000264973"
    assert entries[2].is_folder is True


def test_sitemap_parser_article_with_slug():
    """Test parsing article URLs with slugs."""
    content = """
https://example.com/solutions/articles/12000065940-guide-1-how-to-connect-a-live-domain-name 2026-12-06T08:01:04+00:00 always 0.8
"""
    parser = SitemapParser("https://example.com/sitemap.xml")
    entries = parser.parse(content)

    assert len(entries) == 1
    assert entries[0].article_id == "12000065940"
    assert entries[0].is_folder is False


def test_get_article_urls():
    """Test filtering to get only article URLs."""
    content = """
https://example.com/solutions/12000001358 2026-12-06T08:01:04+00:00 always 0.8
https://example.com/solutions/folders/5000264973 2026-12-06T08:01:04+00:00 always 0.64
https://example.com/solutions/articles/12000065940-guide-1 2026-12-06T08:01:04+00:00 always 0.8
"""
    parser = SitemapParser("https://example.com/sitemap.xml")
    entries = parser.parse(content)
    article_urls = parser.get_article_urls(entries)

    assert len(article_urls) == 2
    assert "folders" not in article_urls[0]
    assert "folders" not in article_urls[1]


def test_sitemap_parser_ignore_non_matching():
    """Test that non-matching URLs are ignored."""
    content = """
https://example.com/support/home 2026-12-06T08:01:04+00:00 always 1.0
https://example.com/support/solutions 2026-12-06T08:01:04+00:00 always 0.8
"""
    parser = SitemapParser("https://example.com/sitemap.xml")
    entries = parser.parse(content)

    assert len(entries) == 0
