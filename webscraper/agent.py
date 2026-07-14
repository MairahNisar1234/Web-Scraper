"""
Core scraping logic: fetching, retrying, and parsing pages.
No CLI or export concerns live here - see cli.py and exporters.py.
"""

import logging
import time
from dataclasses import dataclass, field
from typing import List, Optional
from urllib.parse import urljoin, urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from bs4 import BeautifulSoup

from .config import settings

logger = logging.getLogger("webscraper")


@dataclass
class PageResult:
    url: str
    status: str  # "success" or "failed"
    status_code: Optional[int] = None
    title: Optional[str] = None
    meta_description: Optional[str] = None
    headings: List[str] = field(default_factory=list)
    links: List[str] = field(default_factory=list)
    images: List[str] = field(default_factory=list)
    paragraphs: List[str] = field(default_factory=list)
    error: Optional[str] = None

    def to_dict(self):
        return self.__dict__


class WebScrapingAgent:
    def __init__(
        self,
        timeout: int = None,
        max_retries: int = None,
        delay_between_requests: float = None,
        user_agent: str = None,
    ):
        self.timeout = timeout if timeout is not None else settings.request_timeout
        self.delay = (
            delay_between_requests
            if delay_between_requests is not None
            else settings.delay_between_requests
        )
        retries = max_retries if max_retries is not None else settings.max_retries
        self.visited = set()

        self.session = requests.Session()
        retry_strategy = Retry(
            total=retries,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)
        self.session.headers.update(
            {"User-Agent": user_agent or settings.user_agent}
        )

    # ------------------------------------------------------------------ #
    def fetch(self, url: str) -> PageResult:
        """Fetch a single URL safely. Never raises - always returns a PageResult."""
        try:
            logger.info(f"Fetching: {url}")
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
        except requests.exceptions.Timeout:
            msg = "Request timed out"
            logger.warning(f"{url} -> {msg}")
            return PageResult(url=url, status="failed", error=msg)
        except requests.exceptions.ConnectionError:
            msg = "Connection error (DNS failure, refused connection, etc.)"
            logger.warning(f"{url} -> {msg}")
            return PageResult(url=url, status="failed", error=msg)
        except requests.exceptions.HTTPError as e:
            msg = f"HTTP error: {e}"
            logger.warning(f"{url} -> {msg}")
            return PageResult(
                url=url,
                status="failed",
                status_code=getattr(e.response, "status_code", None),
                error=msg,
            )
        except requests.exceptions.RequestException as e:
            msg = f"Request failed: {e}"
            logger.warning(f"{url} -> {msg}")
            return PageResult(url=url, status="failed", error=msg)
        except Exception as e:  # final safety net - agent should never crash
            msg = f"Unexpected error: {e}"
            logger.error(f"{url} -> {msg}")
            return PageResult(url=url, status="failed", error=msg)

        return self._parse(url, response)

    # ------------------------------------------------------------------ #
    def _parse(self, url: str, response: requests.Response) -> PageResult:
        """Parse HTML content into a PageResult. Wrapped in try/except so a
        malformed page can never crash the agent."""
        try:
            content_type = response.headers.get("Content-Type", "")
            if "html" not in content_type.lower():
                return PageResult(
                    url=url,
                    status="failed",
                    status_code=response.status_code,
                    error=f"Non-HTML content type: {content_type or 'unknown'}",
                )

            soup = BeautifulSoup(response.text, "html.parser")

            title = soup.title.get_text(strip=True) if soup.title else None

            meta_desc = None
            meta_tag = soup.find("meta", attrs={"name": "description"})
            if meta_tag and meta_tag.get("content"):
                meta_desc = meta_tag["content"].strip()

            headings = [
                h.get_text(strip=True)
                for h in soup.find_all(["h1", "h2", "h3"])
                if h.get_text(strip=True)
            ][:25]

            links = sorted(
                {
                    urljoin(url, a["href"])
                    for a in soup.find_all("a", href=True)
                    if a["href"] and not a["href"].startswith("#")
                }
            )[:50]

            images = sorted(
                {urljoin(url, img["src"]) for img in soup.find_all("img", src=True)}
            )[:25]

            paragraphs = [
                p.get_text(strip=True)
                for p in soup.find_all("p")
                if len(p.get_text(strip=True)) > 40
            ][:10]

            return PageResult(
                url=url,
                status="success",
                status_code=response.status_code,
                title=title,
                meta_description=meta_desc,
                headings=headings,
                links=links,
                images=images,
                paragraphs=paragraphs,
            )
        except Exception as e:
            logger.error(f"Parsing failed for {url}: {e}")
            return PageResult(
                url=url,
                status="failed",
                status_code=response.status_code,
                error=f"Parsing error: {e}",
            )

    # ------------------------------------------------------------------ #
    def crawl(self, start_url: str, max_pages: int = 1) -> List[PageResult]:
        """Crawl starting at start_url, staying on the same domain,
        following links breadth-first until max_pages is reached."""
        domain = urlparse(start_url).netloc
        queue = [start_url]
        results = []

        while queue and len(results) < max_pages:
            url = queue.pop(0)
            if url in self.visited:
                continue
            self.visited.add(url)

            result = self.fetch(url)
            results.append(result)

            if result.status == "success":
                for link in result.links:
                    if (
                        urlparse(link).netloc == domain
                        and link not in self.visited
                        and len(queue) + len(results) < max_pages * 3
                    ):
                        queue.append(link)

            if queue and len(results) < max_pages:
                time.sleep(self.delay)

        return results
