import re
from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urlparse

from bs4 import BeautifulSoup


@dataclass
class SitemapEntry:
    url: str
    lastmod: datetime | None
    priority: float
    is_folder: bool
    folder_id: str | None = None
    article_id: str | None = None


class SitemapParser:
    def __init__(self, sitemap_url: str) -> None:
        self.sitemap_url = sitemap_url
        parsed = urlparse(sitemap_url)
        self.base_url = f"{parsed.scheme}://{parsed.netloc}"

    def parse(self, content: str) -> list[SitemapEntry]:
        """Parse XML or plain-text sitemap content and extract entries."""
        stripped = content.strip()
        if not stripped:
            return []

        if "<urlset" in stripped or "<url>" in stripped or "<loc>" in stripped:
            xml_entries = self._parse_xml(stripped)
            if xml_entries:
                return xml_entries

        return self._parse_lines(stripped)

    def _parse_xml(self, content: str) -> list[SitemapEntry]:
        soup = BeautifulSoup(content, "xml")
        entries: list[SitemapEntry] = []
        for url_tag in soup.find_all("url"):
            loc_tag = url_tag.find("loc")
            if not loc_tag:
                continue
            url = loc_tag.get_text(strip=True)
            lastmod: datetime | None = None
            lastmod_tag = url_tag.find("lastmod")
            if lastmod_tag:
                lastmod = self._parse_datetime(lastmod_tag.get_text(strip=True))
            priority = 0.5
            priority_tag = url_tag.find("priority")
            if priority_tag:
                try:
                    priority = float(priority_tag.get_text(strip=True))
                except ValueError:
                    pass
            entry = self._parse_url(url, lastmod, priority)
            if entry:
                entries.append(entry)
        return entries

    def _parse_lines(self, content: str) -> list[SitemapEntry]:
        entries: list[SitemapEntry] = []
        for line in content.split("\n"):
            if not line.strip():
                continue

            parts = line.split()
            if not parts:
                continue

            url = parts[0]
            lastmod: datetime | None = None
            priority = 0.5

            for part in parts[1:]:
                if re.match(r"\d{4}-\d{2}-\d{2}", part):
                    lastmod = self._parse_datetime(part)
                elif re.match(r"0\.\d+", part):
                    priority = float(part)

            entry = self._parse_url(url, lastmod, priority)
            if entry:
                entries.append(entry)

        return entries

    @staticmethod
    def _parse_datetime(raw: str) -> datetime | None:
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            return None

    def _parse_url(self, url: str, lastmod: datetime | None, priority: float) -> SitemapEntry | None:
        """Parse URL to determine if it's a folder or article."""
        parsed = urlparse(url)

        folder_match = re.search(r"/solutions/folders/(\d+)", parsed.path)
        if folder_match:
            return SitemapEntry(
                url=url,
                lastmod=lastmod,
                priority=priority,
                is_folder=True,
                folder_id=folder_match.group(1),
            )

        article_match = re.search(r"/solutions/(\d+)", parsed.path)
        if article_match:
            return SitemapEntry(
                url=url,
                lastmod=lastmod,
                priority=priority,
                is_folder=False,
                article_id=article_match.group(1),
            )

        article_slug_match = re.search(r"/solutions/articles/(\d+)", parsed.path)
        if article_slug_match:
            return SitemapEntry(
                url=url,
                lastmod=lastmod,
                priority=priority,
                is_folder=False,
                article_id=article_slug_match.group(1),
            )

        return None

    def get_article_urls(self, entries: list[SitemapEntry]) -> list[str]:
        """Get article URLs, prioritizing full /solutions/articles/ pages first."""
        non_folders = [e.url for e in entries if not e.is_folder]
        articles_first = [u for u in non_folders if "/solutions/articles/" in u]
        others = [u for u in non_folders if "/solutions/articles/" not in u]
        return articles_first + others
