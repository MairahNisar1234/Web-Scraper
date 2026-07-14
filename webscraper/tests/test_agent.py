"""
Tests that don't require network access - the parser is exercised directly
against mock responses, and error paths are checked for correct handling.
Run with: pytest
"""

import pytest

from webscraper.agent import WebScrapingAgent
from webscraper.exporters import generate_report


class FakeResponse:
    def __init__(self, text, status_code=200, content_type="text/html"):
        self.text = text
        self.status_code = status_code
        self.headers = {"Content-Type": content_type}


SAMPLE_HTML = """
<html>
<head><title>Test Page</title>
<meta name="description" content="A test page for the scraper agent">
</head>
<body>
<h1>Welcome</h1>
<h2>Section One</h2>
<p>This is a long enough paragraph to be captured by the scraper logic for testing.</p>
<a href="/about">About</a>
<a href="https://external.com/page">External</a>
<img src="/logo.png">
</body>
</html>
"""


@pytest.fixture
def agent():
    return WebScrapingAgent()


def test_parse_extracts_expected_fields(agent):
    result = agent._parse("https://example.com", FakeResponse(SAMPLE_HTML))
    assert result.status == "success"
    assert result.title == "Test Page"
    assert result.meta_description == "A test page for the scraper agent"
    assert result.headings == ["Welcome", "Section One"]
    assert "https://example.com/about" in result.links
    assert "https://external.com/page" in result.links
    assert result.images == ["https://example.com/logo.png"]
    assert len(result.paragraphs) == 1


def test_parse_rejects_non_html_content(agent):
    result = agent._parse(
        "https://example.com/file.pdf",
        FakeResponse("%PDF-1.4 ...", content_type="application/pdf"),
    )
    assert result.status == "failed"
    assert "Non-HTML" in result.error


def test_parse_handles_malformed_html_gracefully(agent):
    # Missing closing tags, stray characters - must never raise
    broken_html = "<html><head><title>Broken<body><h1>Oops</h2>"
    result = agent._parse("https://example.com", FakeResponse(broken_html))
    assert result.status == "success"  # BeautifulSoup is lenient by design


def test_fetch_handles_connection_error_without_raising(agent):
    # A bogus domain should be caught and reported, never raise out of fetch()
    result = agent.fetch("https://this-domain-should-not-exist-xyz123.invalid")
    assert result.status == "failed"
    assert result.error is not None


def test_generate_report_has_no_table_syntax(agent):
    result = agent._parse("https://example.com", FakeResponse(SAMPLE_HTML))
    report = generate_report(result)
    assert "|" not in report
    assert "# Test Page" in report
    assert "## Key Sections" in report


def test_generate_report_handles_failed_result():
    from webscraper.agent import PageResult

    failed = PageResult(url="https://example.com", status="failed", error="Timeout")
    report = generate_report(failed)
    assert "Scrape Failed" in report
    assert "Timeout" in report
