"""
Centralized, environment-driven configuration.

All settings can be overridden with environment variables (or a .env file,
loaded automatically if python-dotenv is installed), so the same Docker
image / package can be reconfigured per-deployment with no code changes.
"""

import os
from dataclasses import dataclass

try:
    from dotenv import load_dotenv

    load_dotenv()  # no-op if no .env file is present
except ImportError:
    pass


def _get_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


def _get_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class Settings:
    request_timeout: int = _get_int("SCRAPER_TIMEOUT", 10)
    max_retries: int = _get_int("SCRAPER_MAX_RETRIES", 3)
    delay_between_requests: float = _get_float("SCRAPER_DELAY", 1.0)
    max_pages_default: int = _get_int("SCRAPER_MAX_PAGES", 1)
    log_level: str = os.getenv("SCRAPER_LOG_LEVEL", "INFO")
    log_file: str = os.getenv("SCRAPER_LOG_FILE", "")  # empty = console only
    user_agent: str = os.getenv(
        "SCRAPER_USER_AGENT",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36",
    )


settings = Settings()
