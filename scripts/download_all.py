#!/usr/bin/env python3
"""Download every known archive section from marxists.org as clean Markdown.

Usage:
    python scripts/download_all.py

No arguments needed — runs each section in scraper.seeds.ALL_SECTIONS one
after another (Marx & Engels, Lenin, Stalin, Trotsky, Mao, Luxemburg,
Guevara). This is a lot of data and will take hours at the crawler's polite
2-second delay between new requests. Safe to interrupt (Ctrl+C) and re-run:
already-downloaded pages are skipped, so you can resume where you left off,
including running individual scripts (e.g. download_lenin.py) separately.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scraper.download_md import download_section
from scraper.seeds import ALL_SECTIONS

if __name__ == "__main__":
    for section_name, seed in ALL_SECTIONS.items():
        download_section(seed, section_name=section_name)
