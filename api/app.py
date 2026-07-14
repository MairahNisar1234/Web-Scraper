"""
Flask web API wrapping the WebScrapingAgent.

Works as:
- A standalone Flask app for local dev / Render (via gunicorn)
- A Vercel Python serverless function (see api/index.py, which imports `app`)

Endpoints:
    GET  /api/health              -> {"status": "ok"}
    POST /api/scrape              -> run a scrape, return JSON or a downloadable file

POST /api/scrape body (JSON):
    {
      "url": "https://example.com",   # required
      "format": "json",                # json | csv | report | docx | pdf (default: json)
      "pages": 1                       # optional, crawl up to N pages on same domain
    }
"""

import io
import logging
import tempfile
from pathlib import Path

from flask import Flask, request, jsonify, send_file, render_template_string

from webscraper.agent import WebScrapingAgent
from webscraper.exporters import (
    generate_report,
    save_report_docx,
    save_report_pdf,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("webscraper.api")

app = Flask(__name__)

MAX_PAGES = 5  # hard cap - keeps serverless invocations fast and bounded

INDEX_HTML = """
<!doctype html>
<html>
<head>
  <title>Web Scraping Agent</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 640px; margin: 60px auto; padding: 0 20px; }
    input, select, button { font-size: 16px; padding: 8px; margin: 6px 0; width: 100%; box-sizing: border-box; }
    button { background: #2563eb; color: white; border: none; border-radius: 6px; cursor: pointer; }
    label { font-weight: 600; margin-top: 12px; display: block; }
  </style>
</head>
<body>
  <h2>Web Scraping Agent</h2>
  <form action="/api/scrape" method="get">
    <label>URL to scrape</label>
    <input type="text" name="url" placeholder="https://example.com" required>
    <label>Output format</label>
    <select name="format">
      <option value="json">JSON</option>
      <option value="report">Markdown report</option>
      <option value="docx">Word (.docx)</option>
      <option value="pdf">PDF</option>
    </select>
    <button type="submit">Scrape</button>
  </form>
</body>
</html>
"""


@app.get("/")
def index():
    return render_template_string(INDEX_HTML)


@app.get("/api/health")
def health():
    return jsonify({"status": "ok"})


def _run_scrape(url: str, pages: int):
    agent = WebScrapingAgent()
    if pages > 1:
        return agent.crawl(url, max_pages=min(pages, MAX_PAGES))
    return [agent.fetch(url)]


@app.route("/api/scrape", methods=["GET", "POST"])
def scrape():
    if request.method == "POST" and request.is_json:
        body = request.get_json(silent=True) or {}
    else:
        body = request.args.to_dict()

    url = body.get("url")
    if not url:
        return jsonify({"error": "Missing required field: url"}), 400
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    fmt = body.get("format", "json")
    if fmt not in ("json", "csv", "report", "docx", "pdf"):
        return jsonify({"error": f"Invalid format: {fmt}"}), 400

    try:
        pages = int(body.get("pages", 1))
    except (TypeError, ValueError):
        pages = 1

    logger.info(f"Scraping {url} (format={fmt}, pages={pages})")
    results = _run_scrape(url, pages)

    if fmt == "json":
        return jsonify([r.to_dict() for r in results])

    if fmt == "csv":
        import csv as csv_mod

        buf = io.StringIO()
        writer = csv_mod.DictWriter(
            buf,
            fieldnames=[
                "url", "status", "status_code", "title", "meta_description",
                "headings", "links", "images", "paragraphs", "error",
            ],
        )
        writer.writeheader()
        for r in results:
            row = r.to_dict()
            for key in ("headings", "links", "images", "paragraphs"):
                row[key] = " | ".join(row[key]) if row[key] else ""
            writer.writerow(row)
        mem = io.BytesIO(buf.getvalue().encode("utf-8"))
        return send_file(
            mem, mimetype="text/csv", as_attachment=True, download_name="scrape_result.csv"
        )

    # For report/docx/pdf, only the first result is used (single-page report)
    result = results[0]

    if fmt == "report":
        content = generate_report(result)
        mem = io.BytesIO(content.encode("utf-8"))
        return send_file(
            mem, mimetype="text/markdown", as_attachment=True,
            download_name="scrape_report.md",
        )

    # docx / pdf need a real temp file since the export functions write to disk
    suffix = ".docx" if fmt == "docx" else ".pdf"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp_path = tmp.name

    try:
        if fmt == "docx":
            save_report_docx(result, tmp_path)
            mimetype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        else:
            save_report_pdf(result, tmp_path)
            mimetype = "application/pdf"

        # Read fully into memory before cleanup - avoids a race where a
        # production WSGI server streams the file lazily after we've
        # already deleted it from disk.
        with open(tmp_path, "rb") as f:
            data = f.read()
    finally:
        try:
            Path(tmp_path).unlink(missing_ok=True)
        except Exception:
            pass

    return send_file(
        io.BytesIO(data),
        mimetype=mimetype,
        as_attachment=True,
        download_name=f"scrape_report{suffix}",
    )


@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(500)
def server_error(e):
    logger.exception("Unhandled server error")
    return jsonify({"error": "Internal server error"}), 500


if __name__ == "__main__":
    import os

    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
