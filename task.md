# Task Checklist — Lord Commune Phase 1-3 Scaffold

- [x] Repo scaffolding: `.gitignore`, `requirements.txt`, `.env.example`, `Dockerfile`
- [x] `bot/config.py` — env loading, guild lock, db path
- [x] `bot/db.py` — read-only SQLite connection helper
- [x] `bot/embeddings.py` — fastembed singleton, query embedding
- [x] `bot/search.py` — FTS5 exact search, brute-force cosine semantic search, hybrid merge
- [x] `bot/cogs/quote.py` — `/quote` command, autocomplete, embed builder
- [x] `bot/main.py` — guild-locked bot entrypoint, cog loader, guild-scoped sync, auto-leave
- [x] `scraper/scrape.py` — polite crawler (robots.txt, delay, UA, htm-only), local cache
- [x] `scraper/parse.py` — HTML → clean markdown + metadata via trafilatura
- [x] `scraper/chunk.py` — paragraph chunking with anchors
- [x] `scraper/build_db.py` — orchestration + SQLite schema + embeddings
- [x] `README.md` — setup, scraper usage, hosting instructions

## Verification performed (all passing)
- [x] `py_compile` on every new module
- [x] `chunk_markdown`: heading tracking + short-paragraph filtering
- [x] FTS5 schema + trigger + `fts_search` against in-memory SQLite (match, no-match, author filter)
- [x] `scraper.parse.extract`: title/year via "Written:" byline fallback, Marx-vs-Engels
      word-boundary disambiguation (fixed a false-positive bug where "Marxists Internet
      Archive" boilerplate was matching the "Marx" surname substring)
- [x] `scraper.scrape` link filtering: excludes pdf/external-domain/out-of-prefix, keeps
      `.htm` work + index pages
- [x] Bot module imports (`bot.main`, `bot.cogs.quote`) with dummy env vars
- [x] `QuoteCog._build_embed`: exact-match bolding, semantic score formatting, anchor URLs
- [x] Full RAG path: real `fastembed` model download + embedding + cosine ranking against a
      small in-memory corpus, confirmed correct top-1 relevance ranking
