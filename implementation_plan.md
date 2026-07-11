# Lord Commune — Discord Bot: Implementation Plan

## 1. Goals & Constraints
- Single-guild only (hard-restricted, not just "intended for").
- Core feature: `/quote` — hybrid literal + semantic (RAG) search over Marx/Engels/Lenin texts scraped from marxists.org.
- Free/cheap to host, low CPU+RAM footprint, no paid external services (no vector DB, no embedding API, no LLM API for the core feature).
- Secure by default: least-privilege Discord intents, no secrets in repo, no code injection surface, respectful scraping.

## 2. Tech Stack (recommendation)
| Concern | Choice | Why |
|---|---|---|
| Language | Python 3.12 | Best library support for scraping/text/embeddings; async fits Discord well |
| Discord lib | `discord.py` (2.x, app_commands) | Mature, active, slash-command native, no message-content intent needed |
| Storage | SQLite (single file) | Zero-ops, embeds in the repo/container, no DB server to host or pay for |
| Literal search | SQLite **FTS5** virtual table | Built into SQLite, fast phrase/prefix search, no extra deps |
| Semantic search (RAG) | `fastembed` (ONNX runtime, e.g. `BAAI/bge-small-en-v1.5`, ~130MB) + brute-force cosine similarity via `numpy` over float16 blobs stored in SQLite | Avoids `torch`/`sentence-transformers` bloat (700MB+); corpus is small (thousands of paragraphs) so brute force is <50ms, no vector-DB service needed |
| HTML→Markdown | `trafilatura` (extraction) + `markdownify` (clean MD) | Strips nav/ads reliably, keeps text clean |
| Scraper HTTP | `httpx` with delay + custom User-Agent, `robots.txt` respected | Politeness to marxists.org, avoid rate-limit/ban |
| Config | `.env` via `python-dotenv` | Keeps token/guild ID out of source |
| Packaging | Docker (`python:3.12-slim`) | Deployable free-tier anywhere (Fly.io, Railway, Oracle free VM, home server) |

Estimated runtime footprint: ~150–250MB RAM (mostly the ONNX embedding model), negligible CPU at idle, sub-100ms search latency.

## 3. Repo Structure
```
LordCommune/
├── bot/
│   ├── main.py            [NEW] entrypoint: client setup, guild-lock, cog loader
│   ├── config.py          [NEW] env loading (TOKEN, GUILD_ID)
│   ├── cogs/
│   │   └── quote.py        [NEW] /quote slash command + autocomplete
│   ├── db.py               [NEW] SQLite connection, FTS5 + vector query helpers
│   ├── search.py           [NEW] hybrid ranking: FTS5 exact/phrase + embedding cosine sim
│   └── embeddings.py       [NEW] loads fastembed model, embeds query at runtime
├── scraper/                (offline, run manually / via cron, NOT part of bot runtime)
│   ├── scrape.py           [NEW] crawls marxists.org author archive index pages
│   ├── parse.py            [NEW] HTML → clean Markdown + metadata (title, author, date, url)
│   ├── chunk.py            [NEW] splits works into paragraph-level chunks with stable IDs
│   └── build_db.py         [NEW] orchestrates scrape → parse → chunk → embed → writes data/quotes.db
├── data/
│   └── quotes.db            [NEW] (generated artifact, gitignored, built by scraper)
├── requirements.txt         [NEW]
├── .env.example              [NEW]
├── .gitignore                [NEW]
├── Dockerfile                [NEW]
└── README.md                 [NEW] setup, scraper usage, hosting instructions
```

## 4. Data Model (SQLite)
```sql
-- works.db
CREATE TABLE works (
  id INTEGER PRIMARY KEY,
  author TEXT NOT NULL,          -- 'Karl Marx' | 'Friedrich Engels' | 'V. I. Lenin'
  title TEXT NOT NULL,           -- e.g. "The Communist Manifesto"
  year TEXT,
  source_url TEXT NOT NULL,
  scraped_at TEXT NOT NULL
);

CREATE TABLE chunks (
  id INTEGER PRIMARY KEY,
  work_id INTEGER REFERENCES works(id),
  section TEXT,                   -- chapter/section heading, if any
  text TEXT NOT NULL,             -- clean paragraph, markdown-lite
  anchor TEXT,                    -- URL fragment for deep-linking, if available
  embedding BLOB                  -- float16 vector, fixed dim (384)
);

CREATE VIRTUAL TABLE chunks_fts USING fts5(
  text, content='chunks', content_rowid='id'
);
```

## 5. Scraper Design
1. `scrape.py`: fetch author index pages on marxists.org for Marx, Engels, Lenin (archive listing pages only — text works, explicitly skip `.pdf`/image links).
2. `parse.py`: for each work page, use `trafilatura` to extract main content, convert to clean Markdown, pull metadata (title, date, author) from page structure.
3. `chunk.py`: split into paragraph-sized chunks (target ~50–200 words), preserving section headings for context and building an anchor for deep-linking back to marxists.org.
4. `build_db.py`: writes `works`/`chunks` rows, populates `chunks_fts`, computes embeddings in batches with `fastembed`, stores as float16 blobs. Run manually/offline (not on every bot boot) — output `data/quotes.db` is the single artifact the bot loads at runtime, read-only.
5. Politeness: fixed delay between requests, single custom User-Agent identifying the bot, respects `robots.txt`, local page cache during dev to avoid re-fetching.

## 6. `/quote` Command Design
```
/quote query:<text> [author:<Marx|Engels|Lenin>] [work:<autocomplete>] [year:<text>] [exact:<bool>]
```
- `query` — free text or exact phrase.
- `author` — Discord choice enum, optional filter.
- `work` — autocomplete populated from `works.title`, optional filter.
- `year` — optional filter.
- `exact` — if true, literal FTS5 match only; if false/default, hybrid: try FTS5 phrase match first (high-confidence exact hits ranked top), then blend in top-N cosine-similarity semantic hits for recall on paraphrased/misremembered quotes.

**Ranking**: exact FTS5 hits shown first with "Exact match"; otherwise best semantic hit(s) shown with a similarity score, so the user can tell literal vs. RAG-sourced results apart.

**Embed output**:
- Title: work title (+ section if present)
- Description: the paragraph (bold the matched phrase on exact hits)
- Field: Author
- Field: Match type (Exact / Semantic XX%)
- Footer + URL: deep link to the marxists.org source page/anchor

## 7. Security & Guild-Lock
- Slash commands registered **guild-scoped** (`GUILD_ID` from `.env`), never global.
- Runtime check on every interaction: ignore/reject if `interaction.guild_id != GUILD_ID`.
- `on_guild_join`: bot automatically leaves any guild that isn't the configured one (defense in depth against being added elsewhere).
- Intents: default only — no privileged `message_content` intent needed since everything is slash-command based.
- Token/secrets only via `.env` (gitignored), never committed; `.env.example` documents required vars.
- All DB queries parameterized (no string-built SQL).
- Scraper and bot are fully decoupled: bot never makes outbound requests to marxists.org at runtime, eliminating that as a live attack/availability surface.

## 8. Hosting Plan
- `Dockerfile` based on `python:3.12-slim`, copies `bot/` + `data/quotes.db`, runs `python -m bot.main`.
- Fits comfortably in free tiers (Fly.io free allowance, Railway free tier, Oracle Cloud free VM) or a home box — single process, no external services, image size target <300MB.

## 9. Phased Delivery
1. **Phase 1**: repo scaffold, `.env`/config, DB schema, guild-lock skeleton bot with a trivial `/ping`.
2. **Phase 2**: scraper (Marx/Engels/Lenin only), `build_db.py`, verify `data/quotes.db` populated correctly.
3. **Phase 3**: `/quote` command — FTS5 literal search working end-to-end with embeds.
4. **Phase 4**: add `fastembed` semantic layer + hybrid ranking, autocomplete for `work`.
5. **Phase 5**: Dockerfile, README, hosting docs. (Future: expand author list.)

---
**Awaiting approval to proceed to Phase 1 execution.**
