# Handoff — Lord Commune (as of 2026-07-10)

## Current state
- Discord bot **is live and running** in your server (guild-locked to `1513716654708625438`), PID `2413399`, started via:
  `nohup .venv/bin/python -m bot.main > /tmp/lord_commune_bot.log 2>&1 &`
  Check it's still up: `kill -0 2413399`. Restart if needed: same command (kill the old PID first if it's still alive).
- `.env` holds `DISCORD_TOKEN` + `GUILD_ID` (gitignored, never committed). **Not yet rotated** — the token was pasted into this chat session; regenerate it in the Discord Developer Portal when convenient, then update `.env` and restart the bot.
- `data/quotes.db` has **118 works / 6,053 chunks**, Marx & Engels only, years 1839–1894. This is a capped ~150-page sample crawl (`--authors "Karl Marx,Friedrich Engels" --max-pages 150`), **not** the full archive and **not yet including Lenin**.
- `data/cache/` holds every fetched HTML page — re-running the scraper against already-cached URLs costs zero new network requests.

## Verified working
- `/quote` registered and synced, tested live in Discord.
- Hybrid search confirmed correct: literal FTS5 match always ranks first when present; semantic (RAG) fills in otherwise, including cross-chapter relevance (e.g. finds the class-struggle thesis in Ch2 of the Manifesto even without Ch1 in the corpus).
- Bot re-reads `data/quotes.db` fresh per query — no restart needed after re-running the scraper.

## Bugs found + fixed this session (all in `scraper/parse.py` / `scraper/scrape.py`)
1. **Copyright takedown stubs**: ~30 marxists.org URLs are 2014 MECW-removal notices ("File No Longer Available"), not real content — now filtered out via `REMOVED_CONTENT_PATTERN`.
2. **Character encoding**: pages with undeclared ISO-8859-1 (no charset in HTTP header, only in HTML `<meta>`) were mojibake'd by httpx's UTF-8 default — now decoded via `bs4.UnicodeDammit`.
3. **Wrong years**: Capital's `/1867-c1/`-style URLs weren't matched by the year regex (fixed); Progress Publishers anthology pages under `/works/subject/...` were picking up copyright/last-modified years (one showed "2024") instead of a real date — now suppressed to `NULL` rather than guessing wrong.
4. **Marx/Engels misattribution**: naive substring match on "Marx" false-positived against "Marxists Internet Archive" boilerplate on every page — fixed with word-boundary regex.
5. **Crash on transient network errors**: `Crawler.fetch()` had no retry/error handling around the HTTP call, so one dropped connection killed the whole multi-minute crawl — now retries twice with backoff before skipping that page.

## Not done yet
- Lenin hasn't been scraped at all (`SEEDS[1]` in `scraper/scrape.py` is ready, just not run).
- Only a 150-page sample of Marx/Engels, not the full subject archive — some famous chapters (e.g. Manifesto Ch1, Ch3, Ch4) are missing.
- Deep-link anchors always point to the source page, not the exact paragraph (trafilatura strips HTML ids during markdown conversion — documented in `README.md`).
- Dockerfile/hosting deploy is written but untested (bot has only been run directly via `python -m bot.main`, not containerized).

## Useful commands
```bash
# Re-run/extend the scrape (dedupes by source_url, safe to re-run)
.venv/bin/python -m scraper.build_db --authors "Karl Marx,Friedrich Engels" --max-pages 500
.venv/bin/python -m scraper.build_db --authors "V. I. Lenin" --max-pages 150   # Lenin, not yet run

# Run the bot in foreground (Ctrl+C to stop) or background as above
.venv/bin/python -m bot.main
```

See [implementation_plan.md](implementation_plan.md) for the original design and [README.md](README.md) for full setup/hosting docs.
