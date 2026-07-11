"""All known marxists.org author/section seeds for the standalone
HTML -> Markdown downloader scripts (scripts/download_*.py).

Kept separate from scrape.SEEDS, which build_db.py uses for the bot's
SQLite + embeddings pipeline and intentionally only covers Marx/Engels + Lenin.
"""
from __future__ import annotations

from scraper.scrape import Seed

MARX_ENGELS = Seed(
    default_author="Karl Marx",
    candidate_authors=("Karl Marx", "Friedrich Engels"),
    url="https://www.marxists.org/archive/marx/works/subject/index.htm",
    path_prefix="/archive/marx/works/",
)

LENIN = Seed(
    default_author="V. I. Lenin",
    candidate_authors=("V. I. Lenin",),
    url="https://www.marxists.org/archive/lenin/works/by-date.htm",
    path_prefix="/archive/lenin/works/",
)

STALIN = Seed(
    default_author="J. V. Stalin",
    candidate_authors=("J. V. Stalin",),
    url="https://www.marxists.org/reference/archive/stalin/works/decades-index.htm",
    path_prefix="/reference/archive/stalin/",
)

TROTSKY = Seed(
    default_author="Leon Trotsky",
    candidate_authors=("Leon Trotsky",),
    url="https://www.marxists.org/archive/trotsky/works/index.htm",
    path_prefix="/archive/trotsky/",
)

MAO = Seed(
    default_author="Mao Zedong",
    candidate_authors=("Mao Zedong",),
    url="https://www.marxists.org/reference/archive/mao/selected-works/date-index.htm",
    path_prefix="/reference/archive/mao/",
)

LUXEMBURG = Seed(
    default_author="Rosa Luxemburg",
    candidate_authors=("Rosa Luxemburg",),
    url="https://www.marxists.org/archive/luxemburg/index.htm",
    path_prefix="/archive/luxemburg/",
)

GUEVARA = Seed(
    default_author="Che Guevara",
    candidate_authors=("Che Guevara",),
    url="https://www.marxists.org/archive/guevara/works.htm",
    path_prefix="/archive/guevara/",
)

ALL_SECTIONS: dict[str, Seed] = {
    "marx_engels": MARX_ENGELS,
    "lenin": LENIN,
    "stalin": STALIN,
    "trotsky": TROTSKY,
    "mao": MAO,
    "luxemburg": LUXEMBURG,
    "guevara": GUEVARA,
}
