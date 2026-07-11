"""Splits parsed work markdown into paragraph-level chunks for indexing."""
from __future__ import annotations

import re
from dataclasses import dataclass

MIN_CHUNK_CHARS = 40
MAX_CHUNK_CHARS = 1200
HEADING_PATTERN = re.compile(r"^#{1,6}\s+(.*)")
SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[.!?])\s+")


@dataclass
class Chunk:
    section: str | None
    text: str


def chunk_markdown(markdown: str) -> list[Chunk]:
    chunks: list[Chunk] = []
    current_section: str | None = None
    buffer: list[str] = []

    def flush():
        text = " ".join(buffer).strip()
        buffer.clear()
        if len(text) >= MIN_CHUNK_CHARS:
            for piece in _split_long(text):
                chunks.append(Chunk(section=current_section, text=piece))

    for raw_line in markdown.splitlines():
        line = raw_line.strip()
        heading_match = HEADING_PATTERN.match(line)
        if heading_match:
            flush()
            current_section = heading_match.group(1).strip()
            continue
        if not line:
            flush()
            continue
        buffer.append(line)

    flush()
    return chunks


def _split_long(text: str) -> list[str]:
    if len(text) <= MAX_CHUNK_CHARS:
        return [text]
    sentences = SENTENCE_SPLIT_PATTERN.split(text)
    pieces: list[str] = []
    current = ""
    for sentence in sentences:
        if current and len(current) + len(sentence) + 1 > MAX_CHUNK_CHARS:
            pieces.append(current.strip())
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        pieces.append(current.strip())
    return pieces
