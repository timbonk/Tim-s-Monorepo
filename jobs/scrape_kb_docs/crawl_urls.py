import argparse
import asyncio
import json
import logging
import re
import time
from typing import Optional

import aiohttp
import backoff
import jsonlines
from shared.utils.vault import get_secret
from tqdm.asyncio import tqdm

from ingest_kb_docs.kb_models import TextDocument

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RateLimiter:
    def __init__(self, rate_limit: int, time_window: float = 60.0):
        self.rate_limit = rate_limit
        self.time_window = time_window
        self.tokens = rate_limit
        self.last_update = time.monotonic()
        self.lock = asyncio.Lock()

    async def acquire(self):
        async with self.lock:
            now = time.monotonic()
            time_passed = now - self.last_update
            self.tokens = min(
                self.rate_limit,
                self.tokens + time_passed * (self.rate_limit / self.time_window),
            )
            self.last_update = now

            if self.tokens < 1:
                sleep_time = (1 - self.tokens) * (self.time_window / self.rate_limit)
                await asyncio.sleep(sleep_time)
                self.tokens = 0
                self.last_update = time.monotonic()
            else:
                self.tokens -= 1


def clean_content(content: str) -> str:
    """Clean up the markdown content by removing unwanted elements."""
    # Remove common UI elements and boilerplate
    patterns_to_remove = [
        r"### Whoops.*?Dismiss",
        r"We use cookies.*?Accept all",
        r"\[Skip to main content\].*?\n",
        r"Can't find what you're looking for\?.*?Contact us",
        r"## Was this article helpful\?.*?No",
        r"!\[supportAndMore\.png\].*?\n",
        r"Exploring crypto again\?.*?\n",
    ]

    cleaned = content
    for pattern in patterns_to_remove:
        cleaned = re.sub(pattern, "", cleaned, flags=re.DOTALL | re.MULTILINE)

    # Remove empty lines and normalize whitespace
    cleaned = "\n".join(line.strip() for line in cleaned.split("\n") if line.strip())

    # Remove duplicate newlines
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

    return cleaned.strip()


class FirecrawlScraper:
    def __init__(self, api_key: str, rate_limit: int = 100):
        self.api_key = api_key
        self.rate_limiter = RateLimiter(rate_limit)
        self.base_url = "https://api.firecrawl.dev/v1/scrape"
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }

    def _get_payload(self, url: str) -> dict:
        return {
            "url": url,
            "formats": ["markdown"],
            "onlyMainContent": True,
            "headers": {},
            "waitFor": 0,
            "mobile": False,
            "skipTlsVerification": False,
            "timeout": 30000,
            "removeBase64Images": True,
            "blockAds": True,
            "location": {"country": "US", "languages": ["en-US"]},
        }

    @backoff.on_exception(
        backoff.expo,
        (aiohttp.ClientError, asyncio.TimeoutError),
        max_tries=5,
        max_time=300,
    )
    async def scrape_url(
        self, session: aiohttp.ClientSession, url: str
    ) -> Optional[TextDocument]:
        await self.rate_limiter.acquire()

        try:
            async with session.post(
                self.base_url,
                json=self._get_payload(url),
                headers=self.headers,
                timeout=60,
            ) as response:
                response.raise_for_status()
                data = await response.json()

                if not data.get("success"):
                    logger.error(
                        f"Failed to scrape {url}: {data.get('warning', 'Unknown error')}"
                    )
                    return None

                content = data["data"].get("markdown", "")
                metadata = data["data"].get("metadata", {})

                # Clean the content before creating the document
                cleaned_content = clean_content(content)

                # Only create document if there's meaningful content
                if (
                    len(cleaned_content.strip()) > 50
                ):  # Minimum content length threshold
                    return TextDocument(
                        content=cleaned_content,
                        title=metadata.get("title") or "",
                        source=url,
                        tags=[],
                    )
                else:
                    logger.warning(f"Skipping {url} due to insufficient content length")
                    return None

        except Exception as e:
            logger.error(f"Error scraping {url}: {str(e)}")
            raise


async def main(input_file: str, output_file: str):
    """Main entry point for crawling URLs.

    Args:
        input_file: Path to the mapping.json file
        output_file: Path to save the scraped content
    """
    # Read mapping file
    with open(input_file, "r") as f:
        mapping_data = json.load(f)

    # Extract URLs from new format if present
    if (
        isinstance(mapping_data, list)
        and mapping_data
        and isinstance(mapping_data[0], dict)
        and "knowledge_base_id" in mapping_data[0]
    ):
        urls = []
        for kb_config in mapping_data:
            for url_config in kb_config.get("urls", []):
                if url_config.get("is_enabled", True):
                    urls.append(url_config["url"])
    else:
        urls = mapping_data.get("links", [])

    logger.info(f"Found {len(urls)} URLs to scrape")

    api_key = get_secret("FIRECRAWL_API_KEY")
    scraper = FirecrawlScraper(api_key)

    # Process in batches of 100
    batch_size = 100
    all_results = []

    for i in range(0, len(urls), batch_size):
        batch_urls = urls[i : i + batch_size]
        logger.info(
            f"Processing batch {i // batch_size + 1} of {(len(urls) + batch_size - 1) // batch_size} ({len(batch_urls)} URLs)"
        )

        async with aiohttp.ClientSession() as session:
            tasks = [scraper.scrape_url(session, url) for url in batch_urls]
            batch_results = []

            # Process URLs with progress bar
            for result in tqdm(
                asyncio.as_completed(tasks),
                total=len(tasks),
                desc=f"Batch {i // batch_size + 1}",
            ):
                try:
                    doc = await result
                    if doc:
                        batch_results.append(doc)
                except Exception as e:
                    logger.error(f"Task failed: {str(e)}")
                    continue

            all_results.extend(batch_results)

            # Save batch results immediately
            with jsonlines.open(output_file, mode="a" if i > 0 else "w") as writer:
                for doc in batch_results:
                    writer.write(doc.dict())

            logger.info(
                f"Batch {i // batch_size + 1} complete. Scraped {len(batch_results)} documents successfully"
            )

            # Add a longer delay between batches to avoid overwhelming the server
            if i + batch_size < len(urls):
                delay = 60  # Wait for 60 seconds between batches
                logger.info(f"Waiting {delay} seconds before next batch...")
                await asyncio.sleep(delay)

    logger.info(f"All batches complete. Total documents scraped: {len(all_results)}")
    logger.info(f"Results saved to {output_file}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Crawl URLs from a mapping file")
    parser.add_argument("input_file", help="Path to the mapping.json file")
    parser.add_argument("output_file", help="Path to save the scraped content")
    args = parser.parse_args()
    asyncio.run(main(args.input_file, args.output_file))
