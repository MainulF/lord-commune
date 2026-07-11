#!/usr/bin/env python3
"""Download the entire Che Guevara archive from marxists.org as clean Markdown.

Usage:
    python scripts/download_guevara.py

No arguments needed — running this starts the full download immediately.
Output lands in output/guevara/, mirroring marxists.org's own URL structure.
Safe to interrupt (Ctrl+C) and re-run: already-downloaded pages are skipped,
and every raw HTML fetch is cached under data/cache/ regardless.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scraper.download_md import download_section
from scraper.seeds import GUEVARA

if __name__ == "__main__":
    download_section(GUEVARA, section_name="guevara")
