"""Standalone HTML -> Markdown downloader.

No SQLite, no embeddings, no fastembed/discord dependency — just clean
per-work .md files (with a small frontmatter header) mirroring marxists.org's
own URL structure under output/<section>/. Driven by the scripts/download_*.py
entry points; safe to interrupt and re-run — already-downloaded pages are
skipped by checking the destination file, and scrape.Crawler additionally
caches every raw HTML fetch under data/cache/ regardless of section.
"""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse

from scraper.parse import extract
from scraper.scrape import Crawler, Seed, crawl_index

OUTPUT_ROOT = Path(__file__).resolve().parent.parent / "output"
PROGRESS_EVERY = 25


def _local_path(out_dir: Path, url: str) -> Path:
    rel = urlparse(url).path.lstrip("/")
    rel = re.sub(r"\.html?$", ".md", rel, flags=re.IGNORECASE)
    return out_dir / rel


def _frontmatter(title: str, author: str, year: str | None, url: str) -> str:
    def esc(value: str) -> str:
        return value.replace("\\", "\\\\").replace('"', '\\"')

    return (
        "---\n"
        f'title: "{esc(title)}"\n'
        f'author: "{esc(author)}"\n'
        f'year: "{year or ""}"\n'
        f'source_url: "{esc(url)}"\n'
        "---\n\n"
    )


def download_section(
    seed: Seed, section_name: str, max_pages: int = 100_000, output_root: Path = OUTPUT_ROOT
) -> None:
    out_dir = output_root / section_name
    out_dir.mkdir(parents=True, exist_ok=True)

    crawler = Crawler()
    try:
        print(f"[{section_name}] discovering work pages from {seed.url} ...")
        work_urls = crawl_index(crawler, seed, max_pages=max_pages)
        total = len(work_urls)
        print(f"[{section_name}] discovered {total} candidate pages")

        written = skipped = failed = 0
        for i, url in enumerate(work_urls, start=1):
            dest = _local_path(out_dir, url)
            if dest.exists():
                skipped += 1
                continue

            html = crawler.fetch(url)
            if not html:
                failed += 1
                continue

            parsed = extract(html, url, seed.default_author, seed.candidate_authors)
            if not parsed:
                failed += 1
                continue

            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(
                _frontmatter(parsed.title, parsed.author, parsed.year, url) + parsed.markdown,
                encoding="utf-8",
            )
            written += 1

            if i % PROGRESS_EVERY == 0 or i == total:
                print(
                    f"[{section_name}] {i}/{total} processed "
                    f"({written} written, {skipped} skipped, {failed} failed)"
                )
    finally:
        crawler.close()

    print(
        f"[{section_name}] done. {written} written, {skipped} skipped, "
        f"{failed} failed -> {out_dir}"
    )
