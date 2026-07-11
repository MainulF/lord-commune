"""Polite crawler for marxists.org text works (Marx, Engels, Lenin).

Text-only: any link ending in a non-.htm/.html extension (pdf, images, docs,
archives) is skipped outright. Respects robots.txt, uses a fixed delay
between live requests, and caches every fetched page on disk so re-runs
don't re-hit the server.
"""
from __future__ import annotations

import logging
import time
import urllib.robotparser as robotparser
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup, UnicodeDammit

log = logging.getLogger(__name__)

USER_AGENT = "LordCommuneBot/1.0 (+quote archive for a private Discord server; contact: kelime2027@gmail.com)"
REQUEST_DELAY_SECONDS = 2.0
CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "cache"
TEXT_EXTENSIONS = (".htm", ".html")
SKIP_EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png", ".gif", ".zip", ".doc", ".docx", ".djvu", ".mp3")
MAX_PAGES_PER_SEED = 500
MAX_INDEX_DEPTH = 4
MAX_FETCH_RETRIES = 2
RETRY_BACKOFF_SECONDS = 3.0


@dataclass(frozen=True)
class Seed:
    default_author: str
    candidate_authors: tuple[str, ...]
    url: str
    path_prefix: str


SEEDS = [
    Seed(
        default_author="Karl Marx",
        candidate_authors=("Karl Marx", "Friedrich Engels"),
        url="https://www.marxists.org/archive/marx/works/subject/index.htm",
        path_prefix="/archive/marx/works/",
    ),
    Seed(
        default_author="V. I. Lenin",
        candidate_authors=("V. I. Lenin",),
        url="https://www.marxists.org/archive/lenin/works/by-date.htm",
        path_prefix="/archive/lenin/works/",
    ),
]


class Crawler:
    def __init__(self, cache_dir: Path = CACHE_DIR):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._robots: dict[str, robotparser.RobotFileParser] = {}
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT}, timeout=30, follow_redirects=True
        )

    def _robots_for(self, url: str) -> robotparser.RobotFileParser:
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self._robots:
            rp = robotparser.RobotFileParser()
            rp.set_url(urljoin(origin, "/robots.txt"))
            try:
                rp.read()
            except Exception:
                pass
            self._robots[origin] = rp
        return self._robots[origin]

    def _allowed(self, url: str) -> bool:
        return self._robots_for(url).can_fetch(USER_AGENT, url)

    def _cache_path(self, url: str) -> Path:
        parsed = urlparse(url)
        safe = parsed.path.strip("/").replace("/", "__") or "index"
        return self.cache_dir / f"{parsed.netloc}__{safe}.html"

    def fetch(self, url: str) -> str | None:
        if not self._allowed(url):
            return None
        cache_path = self._cache_path(url)
        if cache_path.exists():
            return cache_path.read_text(encoding="utf-8", errors="ignore")
        time.sleep(REQUEST_DELAY_SECONDS)

        for attempt in range(MAX_FETCH_RETRIES + 1):
            try:
                response = self._client.get(url)
            except httpx.RequestError as exc:
                if attempt == MAX_FETCH_RETRIES:
                    log.warning("Giving up on %s after %d attempts: %s", url, attempt + 1, exc)
                    return None
                time.sleep(RETRY_BACKOFF_SECONDS)
                continue

            if response.status_code != 200:
                return None
            # httpx defaults to utf-8 when the Content-Type header omits a
            # charset, even if the page's own <meta charset> says otherwise
            # (common on marxists.org's older iso-8859-1 pages). Sniff properly.
            html = UnicodeDammit(response.content).unicode_markup
            cache_path.write_text(html, encoding="utf-8")
            return html
        return None

    def discover_links(self, page_url: str, path_prefix: str) -> list[str]:
        html = self.fetch(page_url)
        if not html:
            return []
        soup = BeautifulSoup(html, "lxml")
        links: list[str] = []
        for a in soup.find_all("a", href=True):
            absolute = urljoin(page_url, a["href"]).split("#")[0]
            parsed = urlparse(absolute)
            if parsed.netloc != urlparse(page_url).netloc:
                continue
            if not parsed.path.startswith(path_prefix):
                continue
            path_lower = parsed.path.lower()
            if any(path_lower.endswith(ext) for ext in SKIP_EXTENSIONS):
                continue
            if not any(path_lower.endswith(ext) for ext in TEXT_EXTENSIONS):
                continue
            links.append(absolute)
        seen: set[str] = set()
        deduped = []
        for link in links:
            if link not in seen:
                seen.add(link)
                deduped.append(link)
        return deduped

    def close(self):
        self._client.close()


def _looks_like_index(path: str) -> bool:
    name = path.rsplit("/", 1)[-1].lower()
    return "index" in name or name.startswith("by-")


def crawl_index(crawler: Crawler, seed: Seed, max_pages: int = MAX_PAGES_PER_SEED) -> list[str]:
    """BFS over nested index pages, returns leaf work-page URLs."""
    visited_index: set[str] = set()
    queue: list[tuple[str, int]] = [(seed.url, 0)]
    seen_work: set[str] = set()
    work_pages: list[str] = []

    while queue and len(work_pages) < max_pages:
        url, depth = queue.pop(0)
        if url in visited_index:
            continue
        visited_index.add(url)

        for link in crawler.discover_links(url, seed.path_prefix):
            if link in seen_work or link in visited_index:
                continue
            if _looks_like_index(urlparse(link).path) and depth < MAX_INDEX_DEPTH:
                queue.append((link, depth + 1))
            else:
                seen_work.add(link)
                work_pages.append(link)
                if len(work_pages) >= max_pages:
                    break

    return work_pages


if __name__ == "__main__":
    _crawler = Crawler()
    try:
        for _seed in SEEDS:
            _pages = crawl_index(_crawler, _seed, max_pages=50)
            print(f"{_seed.default_author}: {len(_pages)} pages discovered (sample run, max 50)")
    finally:
        _crawler.close()
