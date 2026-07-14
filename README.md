# Web Scraping Agent

A robust, production-ready web scraping agent. Fetches pages, extracts
structured content (title, headings, links, images, key paragraphs), and
exports it as JSON, CSV, Markdown, Word (.docx), or PDF.

Built to never crash: every network call and every parse step is wrapped
in error handling, so a bad URL, a timeout, or a malformed page gets logged
and reported instead of taking down the process.

## Project layout

```
webscraper_agent/
├── webscraper/
│   ├── __init__.py       # public API
│   ├── config.py         # environment-driven settings
│   ├── agent.py          # fetching + parsing (core logic)
│   ├── exporters.py       # JSON / CSV / Markdown / docx / PDF output
│   ├── cli.py             # command-line entry point
│   └── tests/
│       └── test_agent.py  # offline unit tests
├── api/
│   ├── app.py             # Flask web API (Render + local dev)
│   └── index.py           # Vercel serverless entry point
├── requirements.txt
├── pyproject.toml
├── Dockerfile             # for CLI/batch use
├── .dockerignore
├── .env.example
├── vercel.json             # Vercel deployment config
├── render.yaml              # Render deployment blueprint
├── Procfile                  # for Render/Heroku-style start command
└── README.md
```

## 1. Local install

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt
pip install -e .                # registers the `webscraper` command
```

## 2. Usage

```bash
webscraper https://example.com
webscraper https://example.com --pages 5 --output results --format both
webscraper https://example.com --output report --format docx
webscraper https://example.com --output report --format pdf
```

| Flag | Meaning | Default |
|------|---------|---------|
| `--pages` | Number of pages to crawl (same domain, breadth-first) | 1 |
| `--output` | Output filename, no extension | `scrape_results` |
| `--format` | `json` \| `csv` \| `both` \| `report` \| `docx` \| `pdf` | `json` |
| `--timeout` | Per-request timeout (seconds) | 10 |
| `--delay` | Delay between requests when crawling multiple pages | 1.0 |

Exit code is `1` if every page failed, `0` otherwise - useful in scripts and cron jobs.

## 3. Configuration

All defaults can be overridden via environment variables (or a `.env` file -
copy `.env.example` to `.env` and edit):

- `SCRAPER_TIMEOUT`, `SCRAPER_MAX_RETRIES`, `SCRAPER_DELAY`
- `SCRAPER_LOG_LEVEL` (`DEBUG`/`INFO`/`WARNING`/`ERROR`)
- `SCRAPER_LOG_FILE` (leave empty to log to console only)
- `SCRAPER_USER_AGENT`

## 4. Running the tests

```bash
pip install pytest
pytest webscraper/tests/ -v
```

Tests run fully offline - they exercise the parser against mock HTML and
confirm error paths never raise.

## 5. Docker deployment (batch / CLI use)

Build:
```bash
docker build -t webscraper-agent .
```

Run (writes output to a local folder via a mounted volume):
```bash
mkdir -p output
docker run --rm -v "$(pwd)/output:/app/output" webscraper-agent \
  https://example.com --output result --format pdf
```

Your file will appear at `./output/result.pdf` on the host.

Pass config via env vars:
```bash
docker run --rm -v "$(pwd)/output:/app/output" \
  -e SCRAPER_TIMEOUT=20 -e SCRAPER_LOG_LEVEL=DEBUG \
  webscraper-agent https://example.com --format docx
```

## 6. Web API (for Render or Vercel deployment)

There's also a small Flask API at `api/app.py` that wraps the same agent:

```
GET  /api/health              -> {"status": "ok"}
GET  /                        -> simple HTML form for manual testing
POST /api/scrape              -> body: {"url": "...", "format": "json|csv|report|docx|pdf", "pages": 1}
```

`format=json` returns JSON directly; every other format returns a file download.
Crawling is capped at 5 pages per request (`MAX_PAGES` in `api/app.py`) to keep
serverless invocations fast and bounded - raise it if you deploy somewhere
without a hard request timeout.

Test locally first:
```bash
pip install -r requirements.txt
python -m api.app          # serves on http://localhost:5000
```

### Deploying to Render

This repo includes a `render.yaml` blueprint and a `Procfile`.

1. Push this repo to GitHub.
2. In Render: **New > Blueprint**, point it at the repo - it will read `render.yaml`
   and set everything up automatically (build command, start command, env vars).
3. Or manually: **New > Web Service**, runtime "Python 3", build command
   `pip install -r requirements.txt`, start command
   `gunicorn api.app:app --bind 0.0.0.0:$PORT`.
4. Render's free tier spins down when idle - the first request after a period
   of inactivity will be slow (cold start) - fine for demos, upgrade the plan
   for consistent client-facing use.

### Deploying to Vercel

This repo includes `vercel.json` and `api/index.py` (the serverless entry point).

1. Push this repo to GitHub.
2. In Vercel: **Add New > Project**, import the repo - Vercel auto-detects the
   Python runtime from `vercel.json`.
3. Deploy. Your endpoints will be live at
   `https://<your-project>.vercel.app/api/scrape` etc.
4. Vercel serverless functions have a request time limit (30s is configured in
   `vercel.json`; the Hobby plan caps this lower than Pro) - keep `pages` small,
   and avoid scraping very large or slow sites through this route. For heavier
   crawling jobs, use the Docker CLI path (section 5) or Render instead, since
   both support long-running processes.
5. Vercel's filesystem is read-only except `/tmp` - the API already writes
   `docx`/`pdf` output to `/tmp` and streams it back in the response, so no
   extra config is needed.

## 7. Scheduling recurring scrapes (CLI, not the API)

**Cron (Linux/macOS), daily at 6am:**
```
0 6 * * * cd /path/to/webscraper_agent && venv/bin/webscraper https://example.com --output daily_$(date +\%F) --format pdf >> logs/cron.log 2>&1
```

**Docker + cron:** wrap the `docker run` command above in the same crontab line.

## 8. Notes on scraping responsibly

- Respect `robots.txt` and each site's terms of service.
- Add delays between requests when crawling multiple pages (`--delay`), and
  keep concurrency low to avoid overloading the target site.
- Some sites actively block automated clients (bot detection, CAPTCHAs, TLS
  fingerprinting) - this agent handles the failure gracefully but does not
  attempt to circumvent such protections.
