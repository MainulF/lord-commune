"""Orchestrates scrape -> parse -> chunk -> embed -> SQLite for Lord Commune.

Run as: python -m scraper.build_db
Offline/manual step; the bot never touches marxists.org at runtime.
"""
from __future__ import annotations

import argparse
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from fastembed import TextEmbedding

from scraper.chunk import chunk_markdown
from scraper.parse import extract
from scraper.scrape import SEEDS, Crawler, Seed, crawl_index

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "quotes.db"
EMBED_MODEL_NAME = "BAAI/bge-small-en-v1.5"
EMBED_BATCH_SIZE = 32

SCHEMA = """
CREATE TABLE IF NOT EXISTS works (
    id INTEGER PRIMARY KEY,
    author TEXT NOT NULL,
    title TEXT NOT NULL,
    year TEXT,
    source_url TEXT NOT NULL UNIQUE,
    scraped_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY,
    work_id INTEGER NOT NULL REFERENCES works(id),
    section TEXT,
    text TEXT NOT NULL,
    anchor TEXT,
    embedding BLOB
);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    text, content='chunks', content_rowid='id'
);

CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
    INSERT INTO chunks_fts(rowid, text) VALUES (new.id, new.text);
END;
"""


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    conn.commit()


def embed_passages(model: TextEmbedding, texts: list[str]) -> list[bytes]:
    blobs = []
    for vector in model.embed(texts, batch_size=EMBED_BATCH_SIZE):
        vector = np.asarray(vector, dtype=np.float32)
        norm = np.linalg.norm(vector)
        if norm > 0:
            vector = vector / norm
        blobs.append(vector.astype(np.float16).tobytes())
    return blobs


def _select_seeds(authors: list[str] | None) -> list[Seed]:
    if not authors:
        return SEEDS
    wanted = {a.lower() for a in authors}
    selected = [
        seed
        for seed in SEEDS
        if any(a.lower() in wanted for a in seed.candidate_authors)
    ]
    if not selected:
        raise ValueError(f"No seeds match authors={authors}. Known: {[s.candidate_authors for s in SEEDS]}")
    return selected


def build(max_pages_per_seed: int = 500, authors: list[str] | None = None) -> None:
    seeds = _select_seeds(authors)

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    init_db(conn)

    crawler = Crawler()
    model = TextEmbedding(model_name=EMBED_MODEL_NAME)

    total_works = 0
    total_chunks = 0

    try:
        for seed in seeds:
            work_urls = crawl_index(crawler, seed, max_pages_per_seed)
            print(f"[{seed.default_author}] discovered {len(work_urls)} candidate pages")

            for url in work_urls:
                if conn.execute("SELECT 1 FROM works WHERE source_url = ?", (url,)).fetchone():
                    continue

                html = crawler.fetch(url)
                if not html:
                    continue

                parsed = extract(html, url, seed.default_author, seed.candidate_authors)
                if not parsed:
                    continue

                chunks = chunk_markdown(parsed.markdown)
                if not chunks:
                    continue

                cursor = conn.execute(
                    "INSERT INTO works (author, title, year, source_url, scraped_at) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        parsed.author,
                        parsed.title,
                        parsed.year,
                        url,
                        datetime.now(timezone.utc).isoformat(),
                    ),
                )
                work_id = cursor.lastrowid
                total_works += 1

                texts = [c.text for c in chunks]
                embeddings = embed_passages(model, texts)

                conn.executemany(
                    "INSERT INTO chunks (work_id, section, text, anchor, embedding) "
                    "VALUES (?, ?, ?, ?, ?)",
                    [
                        (work_id, c.section, c.text, None, blob)
                        for c, blob in zip(chunks, embeddings)
                    ],
                )
                total_chunks += len(chunks)
                conn.commit()
                print(f"  + {parsed.title} ({len(chunks)} chunks)")
    finally:
        crawler.close()
        conn.close()

    print(f"Done. {total_works} works, {total_chunks} chunks -> {DB_PATH}")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--authors",
        type=str,
        default=None,
        help="Comma-separated author filter, e.g. 'Karl Marx,Friedrich Engels'. Default: all seeds.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=500,
        help="Max work pages to crawl per seed (default: 500).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    author_filter = [a.strip() for a in args.authors.split(",")] if args.authors else None
    build(max_pages_per_seed=args.max_pages, authors=author_filter)
