import sqlite3
from dataclasses import dataclass
from typing import Optional

import numpy as np

from bot.embeddings import embed_query

FTS_LIMIT = 5
SEMANTIC_CANDIDATE_LIMIT = 2000  # brute-force cosine scan cap; corpus is small enough


@dataclass
class QuoteResult:
    chunk_id: int
    author: str
    title: str
    section: Optional[str]
    text: str
    anchor: Optional[str]
    source_url: str
    year: Optional[str]
    match_type: str  # "exact" | "semantic"
    score: Optional[float] = None


def _escape_fts_query(query: str) -> str:
    escaped = query.replace('"', '""')
    return f'"{escaped}"'


def _apply_filters(clauses: list, params: list, author, work, year):
    if author:
        clauses.append("works.author = ?")
        params.append(author)
    if work:
        clauses.append("works.title LIKE ?")
        params.append(f"%{work}%")
    if year:
        clauses.append("works.year = ?")
        params.append(year)


def fts_search(
    conn: sqlite3.Connection,
    query: str,
    author: Optional[str] = None,
    work: Optional[str] = None,
    year: Optional[str] = None,
    limit: int = FTS_LIMIT,
) -> list[QuoteResult]:
    clauses = ["chunks_fts MATCH ?"]
    params: list = [_escape_fts_query(query)]
    _apply_filters(clauses, params, author, work, year)
    sql = f"""
        SELECT chunks.id, works.author, works.title, chunks.section, chunks.text,
               chunks.anchor, works.source_url, works.year, bm25(chunks_fts) AS rank
        FROM chunks_fts
        JOIN chunks ON chunks.id = chunks_fts.rowid
        JOIN works ON works.id = chunks.work_id
        WHERE {' AND '.join(clauses)}
        ORDER BY rank
        LIMIT ?
    """
    params.append(limit)
    try:
        rows = conn.execute(sql, params).fetchall()
    except sqlite3.OperationalError:
        return []
    return [
        QuoteResult(
            chunk_id=row["id"],
            author=row["author"],
            title=row["title"],
            section=row["section"],
            text=row["text"],
            anchor=row["anchor"],
            source_url=row["source_url"],
            year=row["year"],
            match_type="exact",
        )
        for row in rows
    ]


def semantic_search(
    conn: sqlite3.Connection,
    query: str,
    exclude_ids: Optional[set] = None,
    author: Optional[str] = None,
    work: Optional[str] = None,
    year: Optional[str] = None,
    limit: int = 3,
) -> list[QuoteResult]:
    exclude_ids = exclude_ids or set()
    clauses = ["1=1"]
    params: list = []
    _apply_filters(clauses, params, author, work, year)
    sql = f"""
        SELECT chunks.id, works.author, works.title, chunks.section, chunks.text,
               chunks.anchor, works.source_url, works.year, chunks.embedding
        FROM chunks
        JOIN works ON works.id = chunks.work_id
        WHERE {' AND '.join(clauses)}
        LIMIT ?
    """
    params.append(SEMANTIC_CANDIDATE_LIMIT)
    rows = conn.execute(sql, params).fetchall()
    if not rows:
        return []

    query_vec = embed_query(query)
    scored = []
    for row in rows:
        if row["id"] in exclude_ids:
            continue
        vec = np.frombuffer(row["embedding"], dtype=np.float16).astype(np.float32)
        score = float(np.dot(query_vec, vec))
        scored.append((score, row))
    scored.sort(key=lambda pair: pair[0], reverse=True)

    return [
        QuoteResult(
            chunk_id=row["id"],
            author=row["author"],
            title=row["title"],
            section=row["section"],
            text=row["text"],
            anchor=row["anchor"],
            source_url=row["source_url"],
            year=row["year"],
            match_type="semantic",
            score=score,
        )
        for score, row in scored[:limit]
    ]


EXACT_MATCH_LIMIT = 10
SEMANTIC_MATCH_LIMIT = 10


@dataclass
class SplitResults:
    exact: list[QuoteResult]
    semantic: list[QuoteResult]

    @property
    def top(self) -> Optional[QuoteResult]:
        if self.exact:
            return self.exact[0]
        if self.semantic:
            return self.semantic[0]
        return None


def search_split(
    conn: sqlite3.Connection,
    query: str,
    author: Optional[str] = None,
    work: Optional[str] = None,
    year: Optional[str] = None,
    exact: bool = False,
) -> SplitResults:
    """Like hybrid_search, but keeps exact/semantic hits as separate lists
    (instead of merging + capping to one list) so callers can page through
    "other matches" per match type rather than only seeing the single best hit.
    """
    exact_hits = fts_search(conn, query, author, work, year, limit=EXACT_MATCH_LIMIT)
    if exact:
        return SplitResults(exact=exact_hits, semantic=[])

    exclude_ids = {hit.chunk_id for hit in exact_hits}
    semantic_hits = semantic_search(
        conn, query, exclude_ids, author, work, year, limit=SEMANTIC_MATCH_LIMIT
    )
    return SplitResults(exact=exact_hits, semantic=semantic_hits)
