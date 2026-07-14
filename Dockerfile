# --- Web Scraping Agent - production image ---
FROM python:3.12-slim

# Prevents Python from buffering stdout/stderr - logs show up immediately
ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY webscraper/ ./webscraper/
COPY pyproject.toml .

RUN pip install --no-cache-dir -e . --no-deps

# Run as a non-root user
RUN useradd --create-home scraper
USER scraper

# Where output files land - mount a volume here to persist results
VOLUME ["/app/output"]
WORKDIR /app/output

ENTRYPOINT ["webscraper"]
CMD ["--help"]
