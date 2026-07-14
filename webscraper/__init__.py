"""
webscraper - a small, robust, deployable web scraping agent.

Public API:
    from webscraper import WebScrapingAgent, PageResult
    from webscraper.exporters import save_json, save_csv, save_report, save_report_docx, save_report_pdf
"""

from .agent import WebScrapingAgent, PageResult
from .config import Settings

__version__ = "1.0.0"

__all__ = ["WebScrapingAgent", "PageResult", "Settings", "__version__"]
