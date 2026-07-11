"""HTML -> clean markdown + metadata extraction for marxists.org work pages."""
from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

import trafilatura
from trafilatura.metadata import extract_metadata

MIN_CONTENT_CHARS = 200
YEAR_PATTERN = re.compile(r"\b(1[7-9]\d{2}|20\d{2})\b")
# Matches "/1867/" as well as "/1867-c1/" (Capital's chapter-directory convention).
YEAR_FROM_URL_PATTERN = re.compile(r"/(1[7-9]\d{2}|20\d{2})(?:[/-]|$)")
WRITTEN_PATTERN = re.compile(
    r"Written:?\s*[^0-9<]{0,80}?(1[7-9]\d{2}|20\d{2})", re.IGNORECASE
)
TAG_PATTERN = re.compile(r"<[^>]+>")
ROMAN_NUMERAL_PATTERN = re.compile(r"^[IVXLCDM]+\.?$", re.IGNORECASE)
# marxists.org pulled a batch of Marx-Engels Collected Works transcriptions in
# 2014 after a copyright dispute with Lawrence & Wishart; those URLs now just
# serve a takedown notice. Must not be indexed as if it were real content.
REMOVED_CONTENT_PATTERN = re.compile(r"no longer available", re.IGNORECASE)


@dataclass
class ParsedWork:
    title: str
    author: str
    year: str | None
    markdown: str


def detect_author(html: str, candidates: tuple[str, ...], default: str) -> str:
    if len(candidates) == 1:
        return candidates[0]
    # Word-boundary match: a plain substring check would let "Marxists
    # Internet Archive" (present on nearly every page) falsely match "Marx".
    hits = [
        name
        for name in candidates
        if re.search(rf"\b{re.escape(_surname(name))}\b", html, re.IGNORECASE)
    ]
    if len(hits) == 1:
        return hits[0]
    return default


def _surname(full_name: str) -> str:
    return full_name.split()[-1].lower()


def _fallback_title(html: str) -> str | None:
    match = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    if match:
        return re.sub(r"\s+", " ", match.group(1)).strip()
    return None


def _year_from_url(url: str) -> str | None:
    match = YEAR_FROM_URL_PATTERN.search(urlparse(url).path)
    return match.group(1) if match else None


def _looks_like_chapter_marker(title: str) -> bool:
    stripped = title.strip()
    return bool(ROMAN_NUMERAL_PATTERN.match(stripped)) or len(stripped) <= 2


def _slug_title(url: str) -> str | None:
    # Multi-chapter works often title each chapter page with just a numeral
    # (e.g. "V") - the real work title lives in the URL's directory slug.
    segments = [s for s in urlparse(url).path.split("/") if s]
    segments = segments[:-1]  # drop the filename
    segments = [s for s in segments if not re.fullmatch(r"\d{4}", s)]
    if not segments:
        return None
    words = re.split(r"[-_]+", segments[-1])
    words = [w for w in words if w and not w.isdigit()]
    if not words:
        return None
    return " ".join(w.capitalize() for w in words)


def extract(
    html: str, url: str, default_author: str, candidate_authors: tuple[str, ...]
) -> ParsedWork | None:
    markdown = trafilatura.extract(
        html,
        url=url,
        output_format="markdown",
        include_links=False,
        include_images=False,
        favor_precision=True,
    )
    if not markdown or len(markdown.strip()) < MIN_CONTENT_CHARS:
        return None
    if REMOVED_CONTENT_PATTERN.search(markdown[:500]):
        return None

    meta = extract_metadata(html, default_url=url)
    title = (meta.title.strip() if meta and meta.title else "") or _fallback_title(html) or url
    slug = _slug_title(url)
    if slug and (not title or title == url or _looks_like_chapter_marker(title)):
        title = f"{slug} — {title}" if title and title != url and title != slug else slug

    author = detect_author(html, candidate_authors, default_author)

    # /works/subject/... pages are Progress Publishers-style anthologies that
    # splice together excerpts from many different years - free-text year
    # scanning on these tends to pick up a reprint/copyright year instead of
    # any single authorial date, so skip the low-confidence fallbacks there.
    is_anthology = "/works/subject/" in urlparse(url).path

    # marxists.org's own directory structure (/works/<year>/...) is the most
    # reliable date source - text on the page is often a transcription/
    # copyright year (e.g. "(c) 1999 marxists.org"), not the historical date.
    # meta.date (trafilatura's generic date guess) is tried last, after the
    # page's own byline/body text, since it frequently reflects a
    # transcription/last-modified date rather than when the work was written
    # (e.g. an essay written in 1917 whose page metadata says 2004).
    year = _year_from_url(url)
    if not year and not is_anthology:
        # marxists.org convention: a "Written: <date>" byline, often outside
        # whatever container trafilatura treats as the main article body.
        match = WRITTEN_PATTERN.search(TAG_PATTERN.sub(" ", html))
        if match:
            year = match.group(1)
    if not year and not is_anthology:
        match = YEAR_PATTERN.search(markdown[:1000])
        if match:
            year = match.group(0)
    if not year and not is_anthology and meta and meta.date:
        match = YEAR_PATTERN.search(meta.date)
        if match:
            year = match.group(0)

    return ParsedWork(title=title, author=author, year=year, markdown=markdown.strip())
