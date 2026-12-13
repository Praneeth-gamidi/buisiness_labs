import asyncio
import time
from dataclasses import dataclass
from urllib.robotparser import RobotFileParser

import aiohttp
from bs4 import BeautifulSoup


@dataclass
class FetchedPage:
    url: str
    title: str
    content: str
    category: str | None
    folder: str | None
    images: list[str]


class PageFetcher:
    def __init__(
        self,
        rate_limit: float = 1.0,
        timeout: int = 30,
        backoff_max: int = 60,
    ) -> None:
        self.rate_limit = rate_limit
        self.timeout = timeout
        self.backoff_max = backoff_max
        self._last_fetch_time = 0.0
        self._robot_parser: RobotFileParser | None = None
        self._robot_parser_url: str | None = None

    async def _can_fetch(self, url: str) -> bool:
        """Check if robots.txt allows fetching this URL."""
        parsed_url = url.rstrip("/")
        base_url = f"{parsed_url.rsplit('/', 1)[0]}/robots.txt"

        # Cache robot parser per domain
        if self._robot_parser_url != base_url:
            self._robot_parser = RobotFileParser()
            self._robot_parser_url = base_url
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(base_url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                        if resp.status == 200:
                            content = await resp.text()
                            self._robot_parser.parse(content.splitlines())
                        else:
                            # If robots.txt doesn't exist, allow all
                            self._robot_parser = None
            except Exception:
                # If robots.txt fetch fails, allow all
                self._robot_parser = None

        if self._robot_parser is None:
            return True

        return self._robot_parser.can_fetch("*", url)

    async def _rate_limit(self) -> None:
        """Apply rate limiting between requests."""
        now = time.time()
        elapsed = now - self._last_fetch_time
        if elapsed < self.rate_limit:
            await asyncio.sleep(self.rate_limit - elapsed)
        self._last_fetch_time = time.time()

    async def fetch(self, url: str, session: aiohttp.ClientSession) -> FetchedPage | None:
        """Fetch a single page with rate limiting and robots.txt check."""
        if not await self._can_fetch(url):
            return None

        await self._rate_limit()

        retries = 0
        max_retries = 3
        backoff = 1.0

        while retries < max_retries:
            try:
                async with session.get(
                    url,
                    timeout=aiohttp.ClientTimeout(total=self.timeout),
                ) as resp:
                    if resp.status != 200:
                        return None

                    html = await resp.text()
                    return self._parse_page(url, html)

            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                retries += 1
                if retries < max_retries:
                    backoff = min(backoff * 2, self.backoff_max)
                    await asyncio.sleep(backoff)
                else:
                    return None

        return None

    def _parse_page(self, url: str, html: str) -> FetchedPage:
        """Parse HTML to extract title, content, and images."""
        soup = BeautifulSoup(html, "lxml")

        # Extract title
        title = ""
        h1 = soup.find("h1")
        if h1:
            title = h1.get_text(strip=True)

        # Extract content - get main content area
        content = ""
        # Try to find main content area
        main = soup.find("main") or soup.find("article") or soup.find("div", class_="content")
        if main:
            content = main.get_text(separator="\n", strip=True)
        else:
            # Fallback to body
            body = soup.find("body")
            if body:
                content = body.get_text(separator="\n", strip=True)

        # Extract category and folder from URL or breadcrumbs
        category = None
        folder = None

        # Try to extract from URL path
        if "/solutions/" in url:
            parts = url.split("/solutions/")
            if len(parts) > 1:
                folder_match = parts[1].split("/")
                if len(folder_match) > 1 and folder_match[0] == "folders":
                    folder = folder_match[1]

        # Extract images from main article area only, skipping logos/SVGs/banners
        images: list[str] = []
        img_container = main or soup
        for img in img_container.find_all("img"):
            src = img.get("src")
            if not src:
                continue
            low_src = src.lower()
            if low_src.endswith(".svg") or "logo" in low_src or "countdownmail" in low_src:
                continue
            if src.startswith("//"):
                src = f"https:{src}"
            elif src.startswith("/"):
                src = f"{url.split('/')[0]}//{url.split('/')[2]}{src}"
            elif not src.startswith("http"):
                src = f"{url.rsplit('/', 1)[0]}/{src}"
            if src not in images:
                images.append(src)

        return FetchedPage(
            url=url,
            title=title,
            content=content,
            category=category,
            folder=folder,
            images=images,
        )
