# Lord Commune

A single-server Discord bot with `/quote` and `/library` commands searching
Marx, Engels & Lenin texts scraped from marxists.org (hybrid literal +
semantic search). Also includes standalone `scripts/download_*.py` archive
downloaders (HTML -> Markdown, no bot/DB needed) covering Marx & Engels,
Lenin, Stalin, Trotsky, Mao, Luxemburg, and Guevara.
See [implementation_plan.md](implementation_plan.md) for the full design.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in DISCORD_TOKEN and GUILD_ID
```

## 1. Build the database (offline, run once / whenever you want to refresh)

```bash
python -m scraper.build_db
```

This crawls marxists.org (Marx/Engels subject index, Lenin by-date index),
respects `robots.txt`, caches every fetched page under `data/cache/`, and
writes `data/quotes.db` — a self-contained SQLite file with FTS5 literal
search and per-paragraph embeddings for semantic search. The bot never
contacts marxists.org at runtime; it only reads this file.

## 2. Run the bot

```bash
python -m bot.main
```

The bot registers `/quote` **only** to the guild in `GUILD_ID` and leaves any
other guild it's added to (`on_guild_join` auto-leave), so it's safe even if
the token or invite link leaks.

## `/quote` usage

```
/quote query:"The history of all hitherto existing society is the history of class struggles."
/quote query:class struggle author:Karl Marx work:Manifesto
/quote query:imperialism author:V. I. Lenin exact:true
```

- `query` — required, text or phrase to search for.
- `author` / `work` / `year` — optional filters (`work` autocompletes).
- `exact` — restrict to literal FTS5 phrase matches only.

The reply shows the single best match (exact literal match wins over
semantic if one exists). If the same query also matches elsewhere in the
corpus, up to two buttons appear below the result — **Other exact matches**
and **Other semantic matches** — each opening an ephemeral, paginated view
(◀ Prev / Next ▶) of the remaining hits of that type, so you can see the
same literal phrase across different works, or browse further down the RAG
similarity ranking.

## `/library` usage

```
/library
/library author:Friedrich Engels
```

Lists every title in the archive, grouped by author and paginated
(◀ Prev / Next ▶) — a way to browse what's actually in `data/quotes.db`
without guessing via `/quote`'s work autocomplete.

## Standalone archive downloader (HTML -> Markdown, no bot/DB required)

`scripts/download_*.py` are zero-argument, ready-to-run scripts that crawl
one marxists.org author archive each and write clean Markdown files (with a
small YAML frontmatter header: title/author/year/source_url) to `output/<section>/`,
mirroring marxists.org's own URL structure. No SQLite, no embeddings — just
HTML in, Markdown out. Useful for handing off to someone who wants the raw
text archive without running the Discord bot at all.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-download.txt   # lighter than requirements.txt: no discord.py/fastembed

python scripts/download_marx_engels.py   # -> output/marx_engels/
python scripts/download_lenin.py         # -> output/lenin/
python scripts/download_stalin.py        # -> output/stalin/
python scripts/download_trotsky.py       # -> output/trotsky/
python scripts/download_mao.py           # -> output/mao/
python scripts/download_luxemburg.py     # -> output/luxemburg/
python scripts/download_guevara.py       # -> output/guevara/

python scripts/download_all.py           # runs all seven, one after another
```

Each script needs no flags or config — running it starts the full download
for that section immediately. All of them are safe to `Ctrl+C` and re-run:
already-downloaded pages are skipped (checked by destination path), and
every raw HTML fetch is cached under `data/cache/` regardless of which
script triggered it, so nothing is ever re-downloaded from marxists.org
twice. Respects `robots.txt` and the same polite 2-second delay between new
requests as the bot's own scraper — a full run across all seven archives is
realistically **hours**, not minutes.

To add another author later: add a `Seed` to `scraper/seeds.py` (index URL +
path prefix) and a matching one-line entry point script.

## Hosting

`Dockerfile` builds a `python:3.12-slim` image containing the bot and the
prebuilt `data/quotes.db` (run the scraper locally first, then build/deploy
the image — the scraper itself is not meant to run inside the production
container). Fits free tiers such as Fly.io, Railway, or an Oracle Cloud free
VM: single process, no external services, ~150–250MB RAM.

```bash
docker build -t lord-commune .
docker run --env-file .env lord-commune
```

## Notes / known limitations

- Marx vs. Engels attribution on the shared marxists.org archive is
  detected heuristically per page (surname mentions in the HTML); ambiguous
  pages fall back to "Karl Marx". Refine `scraper/parse.py::detect_author`
  if you notice misattributions.
- Deep-link anchors to the exact paragraph on marxists.org aren't currently
  extracted (trafilatura strips HTML ids during markdown conversion), so
  `/quote` links point to the source page, not the exact paragraph anchor.
- To add more authors to the bot's own DB pipeline (`scraper/build_db.py`),
  add a `Seed` to the `SEEDS` list in `scraper/scrape.py`. The standalone
  downloader scripts use a separate, larger seed list in `scraper/seeds.py`
  (see above) and are unaffected by that list.
- The same Marx/Engels misattribution caveat above also affects the
  standalone downloader's `output/marx_engels/` frontmatter `author:` field.
