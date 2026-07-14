#!/usr/bin/env python3
"""
CLI entry point.

Usage:
    webscraper https://example.com
    webscraper https://example.com --pages 5 --output results --format both
    webscraper https://example.com --format docx
    webscraper https://example.com --format pdf
"""

import argparse
import logging
import sys

from .agent import WebScrapingAgent
from .config import settings
from .exporters import (
    save_json,
    save_csv,
    save_report,
    save_report_docx,
    save_report_pdf,
    print_summary,
)


def configure_logging():
    handlers = [logging.StreamHandler()]
    if settings.log_file:
        handlers.append(logging.FileHandler(settings.log_file))

    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=handlers,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="webscraper", description="Web Scraping Agent"
    )
    parser.add_argument("url", help="URL to scrape (must include http:// or https://)")
    parser.add_argument(
        "--pages", type=int, default=1, help="Number of pages to crawl (default: 1)"
    )
    parser.add_argument(
        "--output", default="scrape_results", help="Output file name (no extension)"
    )
    parser.add_argument(
        "--format",
        choices=["json", "csv", "both", "report", "docx", "pdf"],
        default="json",
        help="Output format (default: json). 'report' produces Markdown, "
        "'docx' a Word document, 'pdf' a PDF.",
    )
    parser.add_argument(
        "--timeout", type=int, default=settings.request_timeout,
        help="Request timeout in seconds",
    )
    parser.add_argument(
        "--delay", type=float, default=settings.delay_between_requests,
        help="Delay between requests in seconds",
    )
    return parser


def run(argv=None) -> int:
    configure_logging()
    parser = build_parser()
    args = parser.parse_args(argv)

    if not args.url.startswith(("http://", "https://")):
        args.url = "https://" + args.url

    agent = WebScrapingAgent(timeout=args.timeout, delay_between_requests=args.delay)

    try:
        if args.pages > 1:
            results = agent.crawl(args.url, max_pages=args.pages)
        else:
            results = [agent.fetch(args.url)]
    except KeyboardInterrupt:
        logging.getLogger("webscraper").info(
            "Interrupted by user - no results to save."
        )
        results = []

    print_summary(results)

    if results:
        if args.format in ("json", "both"):
            save_json(results, f"{args.output}.json")
        if args.format in ("csv", "both"):
            save_csv(results, f"{args.output}.csv")
        if args.format == "report":
            for i, r in enumerate(results):
                suffix = f"_{i + 1}" if len(results) > 1 else ""
                save_report(r, f"{args.output}{suffix}.md")
        if args.format == "docx":
            for i, r in enumerate(results):
                suffix = f"_{i + 1}" if len(results) > 1 else ""
                save_report_docx(r, f"{args.output}{suffix}.docx")
        if args.format == "pdf":
            for i, r in enumerate(results):
                suffix = f"_{i + 1}" if len(results) > 1 else ""
                save_report_pdf(r, f"{args.output}{suffix}.pdf")

    if results and all(r.status == "failed" for r in results):
        return 1
    return 0


def main():
    sys.exit(run())


if __name__ == "__main__":
    main()
